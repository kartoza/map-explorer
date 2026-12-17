import boto3
import pytest
from django.core.exceptions import ImproperlyConfigured
from django.db import connection as db_connection
from django.urls import reverse
from moto import mock_aws

from connections.crypto import decrypt
from connections.models import S3Connection

SECRET = "super-secret-value"


def make_connection(**overrides):
    values = {
        "name": "Demo",
        "endpoint": "https://s3.amazonaws.com",
        "bucket": "demo",
        "access_key": "AKIAEXAMPLE",
        "secret_key": SECRET,
    }
    values.update(overrides)
    return S3Connection.objects.create(**values)


@pytest.fixture
def admin_client(client, django_user_model):
    user = django_user_model.objects.create_superuser("admin", "a@example.com", "pw")
    client.force_login(user)
    return client


def run_action(admin_client, conn):
    response = admin_client.post(
        reverse("admin:connections_s3connection_changelist"),
        {"action": "test_connection", "_selected_action": [str(conn.pk)]},
        follow=True,
    )
    return [str(m) for m in response.context["messages"]]


@pytest.mark.django_db
def test_secret_is_encrypted_at_rest():
    conn = make_connection()
    with db_connection.cursor() as cursor:
        cursor.execute(
            "SELECT access_key, secret_key FROM connections_s3connection WHERE name = %s",
            ["Demo"],
        )
        raw_access, raw_secret = cursor.fetchone()
    assert raw_secret != SECRET
    assert raw_access != "AKIAEXAMPLE"
    assert decrypt(raw_secret) == SECRET
    assert S3Connection.objects.get(pk=conn.pk).secret_key == SECRET


@pytest.mark.django_db
def test_missing_encryption_key_raises(settings):
    settings.MAP_EXPLORER_ENCRYPTION_KEY = ""
    with pytest.raises(ImproperlyConfigured, match="MAP_EXPLORER_ENCRYPTION_KEY"):
        make_connection()


@pytest.mark.django_db
def test_admin_edit_with_blank_secret_keeps_old_secret(admin_client):
    conn = make_connection()
    response = admin_client.post(
        reverse("admin:connections_s3connection_change", args=[conn.pk]),
        {
            "name": "Renamed",
            "endpoint": conn.endpoint,
            "region": "",
            "bucket": conn.bucket,
            "access_key": conn.access_key,
            "secret_key": "",
            "use_ssl": "on",
            "path_style": "on",
        },
    )
    assert response.status_code == 302
    conn.refresh_from_db()
    assert conn.name == "Renamed"
    assert conn.secret_key == SECRET


@pytest.mark.django_db
def test_admin_add_requires_secret(admin_client):
    response = admin_client.post(
        reverse("admin:connections_s3connection_add"),
        {
            "name": "X",
            "endpoint": "https://s3.example.com",
            "bucket": "b",
            "access_key": "k",
            "secret_key": "",
        },
    )
    assert response.status_code == 200
    assert S3Connection.objects.count() == 0


@pytest.mark.django_db
def test_test_connection_succeeds_against_moto(admin_client):
    with mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="demo")
        conn = make_connection(path_style=False)
        messages = run_action(admin_client, conn)
    assert messages == ["Demo: connection works."]


@pytest.mark.django_db
def test_test_connection_reports_missing_bucket(admin_client):
    with mock_aws():
        conn = make_connection(bucket="missing", path_style=False)
        messages = run_action(admin_client, conn)
    assert len(messages) == 1
    assert "failed" in messages[0]
    assert "NoSuchBucket" in messages[0]
    assert SECRET not in messages[0]


@pytest.mark.django_db
def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://minio:9000",
        "https://s3.amazonaws.com",
        "http://localhost:9010",
        "http://10.0.0.5:9000",
    ],
)
def test_endpoint_accepts_single_label_and_ip_hosts(endpoint):
    from connections.models import validate_endpoint

    validate_endpoint(endpoint)


@pytest.mark.parametrize("endpoint", ["minio:9000", "ftp://minio", "http://", "http://minio:port"])
def test_endpoint_rejects_non_http_urls(endpoint):
    from django.core.exceptions import ValidationError

    from connections.models import validate_endpoint

    with pytest.raises(ValidationError):
        validate_endpoint(endpoint)

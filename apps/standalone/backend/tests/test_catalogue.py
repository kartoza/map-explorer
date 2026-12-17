import json
import re

import boto3
import pytest
from django.core.cache import cache
from moto import mock_aws

from catalogue.views import UNSATISFIABLE, byte_range, cache_policy, is_thumbnail
from connections.models import S3Connection

CONTENT = bytes(range(256)) * 4  # 1024 bytes
UUID = "0123abcd-0123-4abc-8def-0123456789ab"


def make_connection(name="Public", bucket="pub", is_public=True):
    return S3Connection.objects.create(
        name=name,
        endpoint="https://s3.amazonaws.com",
        bucket=bucket,
        access_key="AKIAEXAMPLE",
        secret_key="secret",
        is_public=is_public,
    )


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


@pytest.fixture
def s3():
    with mock_aws():
        yield boto3.client("s3", region_name="us-east-1")


@pytest.fixture
def bucket(s3):
    s3.create_bucket(Bucket="pub")
    return s3


def put(s3, key, body=b"x", bucket="pub", content_type="application/octet-stream"):
    s3.put_object(Bucket=bucket, Key=key, Body=body, ContentType=content_type)


def put_json(s3, key, document, bucket="pub"):
    put(s3, key, json.dumps(document).encode(), bucket, "application/json")


def collection(
    title, data_href, *, pmtiles=None, thumbnail=None, source=None, updated="2026-01-01"
):
    """A collection.json shaped like the ones Portolan publishes."""
    assets = {"data": {"href": data_href, "type": "application/vnd.apache.parquet"}}
    links = []
    if pmtiles:
        links.append({"rel": "pmtiles", "href": pmtiles, "type": "application/vnd.pmtiles"})
        links[0]["file:size"] = 2048
    if thumbnail:
        assets["thumbnail"] = {"href": thumbnail, "type": "image/png"}
    if source:
        assets["source"] = {"href": source}
    return {
        "type": "Collection",
        "id": title.lower(),
        "title": title,
        "assets": assets,
        "links": links,
        "updated": updated,
    }


def child(href, title):
    return {"rel": "child", "href": href, "type": "application/json", "title": title}


@pytest.fixture
def catalog_bucket(bucket):
    """A root layer (roads) and a GeoPackage group (maps/castelo with two layers)."""
    put_json(
        bucket,
        "catalog.json",
        {
            "type": "Catalog",
            "links": [
                {"rel": "root", "href": "./catalog.json"},
                child("./roads/collection.json", "Roads"),
                child("./maps/castelo/catalog.json", "Castelo Branco"),
            ],
        },
    )
    put_json(
        bucket,
        "roads/collection.json",
        collection(
            "Roads", "./roads.parquet", pmtiles="./roads.pmtiles", thumbnail="./thumbnail.png"
        ),
    )
    put_json(
        bucket,
        "maps/castelo/catalog.json",
        {
            "type": "Catalog",
            "title": "Castelo Branco",
            "links": [
                {"rel": "root", "href": "../../catalog.json"},
                child("./highway/collection.json", "Highway"),
                child("./rivers/collection.json", "Rivers"),
            ],
        },
    )
    put_json(
        bucket,
        "maps/castelo/highway/collection.json",
        collection(
            "Highway",
            "./highway.parquet",
            pmtiles="./highway.pmtiles",
            thumbnail="./thumbnail.png",
            source="../source/Castelo.gpkg",
            updated="2026-03-01",
        ),
    )
    put_json(
        bucket,
        "maps/castelo/rivers/collection.json",
        collection("Rivers", "./rivers.parquet", pmtiles="./rivers.pmtiles", updated="2026-02-01"),
    )
    return bucket


# -- Range parsing -------------------------------------------------------------


@pytest.mark.parametrize(
    "header, expected",
    [
        ("", None),
        ("bytes=0-99", (0, 99)),
        ("bytes=1000-", (1000, 1023)),
        ("bytes=-24", (1000, 1023)),
        ("bytes=-5000", (0, 1023)),  # a suffix longer than the object is the whole of it
        ("bytes=1000-5000", (1000, 1023)),  # clipped to the object
        ("bytes=2000-", UNSATISFIABLE),
        ("bytes=1024-1030", UNSATISFIABLE),
        ("bytes=-0", UNSATISFIABLE),
        ("bytes=0-9,20-29", None),  # several ranges: the whole object
        ("bytes=9-2", None),
        ("items=0-9", None),
    ],
)
def test_byte_range(header, expected):
    assert byte_range(header, len(CONTENT)) == expected


def test_byte_range_of_an_empty_object_is_ignored():
    assert byte_range("bytes=0-9", 0) is None


@pytest.mark.parametrize(
    "key, policy",
    [
        ("roads/roads.pmtiles", "public, max-age=3600"),
        ("dem/elevation_3857.tif", "public, max-age=3600"),
        ("dem/elevation_3857.TIFF", "public, max-age=3600"),
        ("lidar/autzen.copc.laz", "public, max-age=3600"),
        ("roads/styles/default.json", "public, max-age=60"),
        ("styles/default.json", "public, max-age=60"),
        ("roads/thumbnail.png", "public, max-age=3600"),
        ("roads/rivers_thumbnail.webp", "public, max-age=3600"),
        ("dem/elevation.tif", None),
        ("dem/elevation_3857.tif.bak", None),
        ("roads/roads.parquet", None),
        ("roads/collection.json", None),
        ("catalog.json", None),
        ("roads/photo.png", None),
        ("stylesheet/default.json", None),
        ("a/sources/" + UUID + "/roads.pmtiles", None),
        ("../roads.pmtiles", None),
        ("", None),
    ],
)
def test_allow_list(key, policy):
    assert cache_policy(key) == policy


def test_only_thumbnails_are_thumbnails():
    assert is_thumbnail("a/b/thumbnail.png")
    assert not is_thumbnail("a/b/roads.pmtiles")
    assert not is_thumbnail("a/../thumbnail.png")


# -- Catalogue -----------------------------------------------------------------


@pytest.mark.django_db
def test_catalogue_follows_the_catalog(catalog_bucket, client):
    conn = make_connection()

    response = client.get("/api/catalogue")

    assert response.status_code == 200
    assert response["Cache-Control"] == "public, max-age=60"
    [section] = response.json()
    assert section["connectionId"] == str(conn.id)
    assert section["connectionName"] == "Public"
    assert section["bucket"] == "pub"
    assert section["fromCatalog"] is True
    roads, group = section["entries"]
    assert roads == {
        "kind": "layer",
        "name": "Roads",
        "key": "roads/roads.pmtiles",
        "format": "pmtiles",
        "folder": "roads",
        "thumbnailKey": "roads/thumbnail.png",
        "size": 2048,
        "updated": "2026-01-01",
    }
    assert group["kind"] == "group"
    assert group["id"] == f"{conn.id}:maps~castelo"
    assert group["name"] == "Castelo Branco"
    assert group["folder"] == "maps/castelo"
    assert group["sourceName"] == "Castelo.gpkg"
    assert group["sourceKey"] == "maps/castelo/source/Castelo.gpkg"
    assert group["itemCount"] == 2
    assert group["thumbnailKey"] == "maps/castelo/highway/thumbnail.png"
    assert group["updated"] == "2026-03-01"
    assert [layer["key"] for layer in group["layers"]] == [
        "maps/castelo/highway/highway.pmtiles",
        "maps/castelo/rivers/rivers.pmtiles",
    ]


@pytest.mark.django_db
def test_catalogue_without_a_catalog_scans_for_map_ready_files(bucket, client):
    make_connection()
    put(bucket, "parcels/parcels.pmtiles", b"p")
    put(bucket, "parcels/thumbnail.png", b"t")
    put(bucket, "dem/elevation_3857.tif", b"c")
    put(bucket, "dem/elevation.tif", b"original CRS")
    put(bucket, "lidar/autzen.copc.laz", b"l")
    put(bucket, f"parcels/sources/{UUID}/parcels.pmtiles", b"staged")
    put(bucket, "notes.txt", b"n")

    [section] = client.get("/api/catalogue").json()

    assert section["fromCatalog"] is False
    by_key = {entry["key"]: entry for entry in section["entries"]}
    assert set(by_key) == {
        "parcels/parcels.pmtiles",
        "dem/elevation_3857.tif",
        "lidar/autzen.copc.laz",
    }
    parcels = by_key["parcels/parcels.pmtiles"]
    assert parcels["kind"] == "layer"
    assert parcels["name"] == "parcels"
    assert parcels["format"] == "pmtiles"
    assert parcels["thumbnailKey"] == "parcels/thumbnail.png"
    assert parcels["size"] == 1
    assert by_key["dem/elevation_3857.tif"]["format"] == "cog"
    assert by_key["dem/elevation_3857.tif"]["thumbnailKey"] is None
    assert by_key["lidar/autzen.copc.laz"]["name"] == "autzen"
    assert by_key["lidar/autzen.copc.laz"]["format"] == "copc"


@pytest.mark.django_db
def test_catalogue_lists_a_point_cloud_from_the_catalog_as_copc(bucket, client):
    make_connection()
    put_json(
        bucket,
        "catalog.json",
        {"type": "Catalog", "links": [child("./autzen/collection.json", "Autzen")]},
    )
    document = collection("Autzen", "./autzen.copc.laz")
    document["assets"]["data"]["type"] = "application/vnd.laszip+copc"
    put_json(bucket, "autzen/collection.json", document)

    [section] = client.get("/api/catalogue").json()

    assert section["entries"][0]["format"] == "copc"
    assert section["entries"][0]["key"] == "autzen/autzen.copc.laz"


@pytest.mark.django_db
def test_private_connections_are_left_out(bucket, client):
    make_connection(name="Private", is_public=False)
    put(bucket, "roads/roads.pmtiles")

    assert client.get("/api/catalogue").json() == []
    assert client.get("/api/layers").json() == {"hasConnections": False, "entries": []}
    assert client.get("/api/collections").json() == []


@pytest.mark.django_db
def test_an_unreachable_connection_does_not_hide_the_others(bucket, client):
    make_connection(name="Gone", bucket="missing")
    make_connection(name="Here")
    put(bucket, "roads/roads.pmtiles")

    sections = client.get("/api/catalogue").json()

    assert [section["connectionName"] for section in sections] == ["Here"]


# -- Layer search --------------------------------------------------------------


@pytest.mark.django_db
def test_layers_lists_map_ready_files_of_public_connections(bucket, client):
    conn = make_connection()
    put(bucket, "roads/roads.pmtiles")
    put(bucket, "dem/elevation_3857.tiff")
    put(bucket, "dem/elevation.tiff")
    put(bucket, "lidar/autzen.copc.laz")
    put(bucket, f"roads/sources/{UUID}/roads.pmtiles")
    put(bucket, "roads/roads.parquet")

    response = client.get("/api/layers")

    assert response["Cache-Control"] == "public, max-age=60"
    body = response.json()
    assert body["hasConnections"] is True
    assert sorted(body["entries"], key=lambda e: e["key"]) == [
        {
            "connectionId": str(conn.id),
            "connectionName": "Public",
            "bucketName": "pub",
            "key": key,
            "format": fmt,
        }
        for key, fmt in [
            ("dem/elevation_3857.tiff", "cog"),
            ("lidar/autzen.copc.laz", "copc"),
            ("roads/roads.pmtiles", "pmtiles"),
        ]
    ]


@pytest.mark.django_db
def test_layers_pages_through_a_large_bucket(bucket, client):
    make_connection()
    for number in range(1005):
        put(bucket, f"l/{number:04d}.pmtiles")

    assert len(client.get("/api/layers").json()["entries"]) == 1005


@pytest.mark.django_db
def test_layers_reports_connections_even_when_empty(bucket, client):
    make_connection()

    assert client.get("/api/layers").json() == {"hasConnections": True, "entries": []}


# -- Collections ---------------------------------------------------------------


@pytest.mark.django_db
def test_collections_are_the_catalog_groups(catalog_bucket, client):
    conn = make_connection()

    response = client.get("/api/collections")

    assert response["Cache-Control"] == "public, max-age=60"
    assert response.json() == [
        {
            "id": f"{conn.id}:maps~castelo",
            "connectionId": str(conn.id),
            "bucket": "pub",
            "name": "Castelo Branco",
            "sourceName": "Castelo.gpkg",
            "itemCount": 2,
            "createdAt": "2026-03-01",
        }
    ]


@pytest.mark.django_db
def test_collection_detail_has_its_items(catalog_bucket, client):
    conn = make_connection()

    response = client.get(f"/api/collections/{conn.id}:maps~castelo")

    assert response.status_code == 200
    body = response.json()
    assert body["itemCount"] == 2
    assert body["items"] == [
        {
            "name": "Highway",
            "key": "maps/castelo/highway/highway.pmtiles",
            "format": "pmtiles",
        },
        {"name": "Rivers", "key": "maps/castelo/rivers/rivers.pmtiles", "format": "pmtiles"},
    ]


@pytest.mark.django_db
def test_unknown_private_and_malformed_collections_are_404(catalog_bucket, client):
    public = make_connection()
    private = make_connection(name="Private", is_public=False)

    for value in (
        f"{public.id}:nope",
        f"{private.id}:maps~castelo",
        "not-a-group",
        "not-a-uuid:maps~castelo",
        f"{UUID}:maps~castelo",
    ):
        assert client.get(f"/api/collections/{value}").status_code == 404, value


@pytest.mark.django_db
def test_bucket_without_a_catalog_has_no_collections(bucket, client):
    make_connection()
    put(bucket, "roads/roads.pmtiles")

    assert client.get("/api/collections").json() == []


# -- Proxy ---------------------------------------------------------------------


@pytest.fixture
def proxied(bucket):
    conn = make_connection()
    put(bucket, "roads/roads.pmtiles", CONTENT, content_type="application/vnd.pmtiles")
    return conn, f"/api/proxy/{conn.id}/roads/roads.pmtiles"


def body_of(response):
    return b"".join(response.streaming_content)


@pytest.mark.django_db
def test_proxy_sends_the_whole_object(proxied, client):
    _conn, url = proxied

    response = client.get(url)

    assert response.status_code == 200
    assert response["Content-Type"] == "application/vnd.pmtiles"
    assert response["Accept-Ranges"] == "bytes"
    assert response["Content-Length"] == str(len(CONTENT))
    assert response["Cache-Control"] == "public, max-age=3600"
    assert body_of(response) == CONTENT


@pytest.mark.django_db
def test_proxy_sends_the_requested_byte_range(proxied, client):
    _conn, url = proxied

    response = client.get(url, HTTP_RANGE="bytes=377-380")

    assert response.status_code == 206
    assert response["Content-Range"] == f"bytes 377-380/{len(CONTENT)}"
    assert response["Content-Length"] == "4"
    assert body_of(response) == CONTENT[377:381]


@pytest.mark.django_db
def test_proxy_honours_an_open_ended_range(proxied, client):
    _conn, url = proxied

    response = client.get(url, HTTP_RANGE="bytes=100-")

    assert response.status_code == 206
    assert response["Content-Range"] == f"bytes 100-1023/{len(CONTENT)}"
    assert body_of(response) == CONTENT[100:]


@pytest.mark.django_db
def test_proxy_honours_a_suffix_range(proxied, client):
    _conn, url = proxied

    response = client.get(url, HTTP_RANGE="bytes=-24")

    assert response.status_code == 206
    assert body_of(response) == CONTENT[-24:]


@pytest.mark.django_db
def test_proxy_rejects_an_unsatisfiable_range(proxied, client):
    _conn, url = proxied

    response = client.get(url, HTTP_RANGE="bytes=5000-")

    assert response.status_code == 416
    assert response["Content-Range"] == f"bytes */{len(CONTENT)}"


@pytest.mark.django_db
def test_proxy_ignores_several_ranges(proxied, client):
    _conn, url = proxied

    response = client.get(url, HTTP_RANGE="bytes=0-9,20-29")

    assert response.status_code == 200
    assert body_of(response) == CONTENT


@pytest.mark.django_db
def test_proxy_answers_head_without_a_body(proxied, client):
    _conn, url = proxied

    response = client.head(url)

    assert response.status_code == 200
    assert response["Content-Length"] == str(len(CONTENT))
    assert response["Accept-Ranges"] == "bytes"
    assert body_of(response) == b""


@pytest.mark.django_db
def test_proxy_serves_styles_with_a_short_cache(bucket, client):
    conn = make_connection()
    put(bucket, "roads/styles/default.json", b"{}", content_type="application/json")

    response = client.get(f"/api/proxy/{conn.id}/roads/styles/default.json")

    assert response.status_code == 200
    assert response["Cache-Control"] == "public, max-age=60"


@pytest.mark.django_db
def test_proxy_serves_thumbnails(bucket, client):
    conn = make_connection()
    put(bucket, "roads/thumbnail.png", b"png", content_type="image/png")

    response = client.get(f"/api/proxy/{conn.id}/roads/thumbnail.png")

    assert response.status_code == 200
    assert body_of(response) == b"png"


@pytest.mark.django_db
def test_proxy_404s_look_the_same(bucket, client):
    public = make_connection()
    private = make_connection(name="Private", bucket="priv", is_public=False)
    put(bucket, "roads/roads.pmtiles")
    put(bucket, "roads/roads.parquet")
    bucket.create_bucket(Bucket="priv")
    put(bucket, "roads/roads.pmtiles", bucket="priv")

    responses = [
        client.get(f"/api/proxy/{public.id}/roads/roads.parquet"),  # outside the allow-list
        client.get(f"/api/proxy/{public.id}/roads/missing.pmtiles"),  # allowed, but absent
        client.get(f"/api/proxy/{private.id}/roads/roads.pmtiles"),  # private connection
        client.get(f"/api/proxy/{UUID}/roads/roads.pmtiles"),  # unknown connection
        client.head(f"/api/proxy/{private.id}/roads/roads.pmtiles"),
    ]

    assert [r.status_code for r in responses] == [404] * 5
    assert len({r.content for r in responses[:4]}) == 1


@pytest.mark.django_db
def test_proxy_does_not_serve_staged_uploads(bucket, client):
    conn = make_connection()
    key = f"roads/sources/{UUID}/roads.pmtiles"
    put(bucket, key)

    assert client.get(f"/api/proxy/{conn.id}/{key}").status_code == 404


# -- Presigned URLs ------------------------------------------------------------


@pytest.mark.django_db
def test_presigned_url_for_a_thumbnail(bucket):
    from django.test import Client

    conn = make_connection()
    put(bucket, "roads/thumbnail.png", b"png")

    response = Client(enforce_csrf_checks=True).post(
        f"/api/presigned/{conn.id}/roads/thumbnail.png"
    )

    assert response.status_code == 200
    url = response.json()["url"]
    assert "roads/thumbnail.png" in url
    assert re.search(r"X-Amz-Expires=3600", url)
    assert "secret" not in url


@pytest.mark.django_db
def test_presigned_is_only_for_thumbnails_of_public_connections(bucket, client):
    public = make_connection()
    private = make_connection(name="Private", is_public=False)

    for conn_id, key in (
        (public.id, "roads/roads.pmtiles"),
        (public.id, "catalog.json"),
        (private.id, "roads/thumbnail.png"),
        (UUID, "roads/thumbnail.png"),
    ):
        assert client.post(f"/api/presigned/{conn_id}/{key}").status_code == 404, (conn_id, key)


@pytest.mark.django_db
def test_presigned_rejects_get(bucket, client):
    conn = make_connection()

    assert client.get(f"/api/presigned/{conn.id}/roads/thumbnail.png").status_code == 405


def test_health_is_unchanged(client, db):
    assert client.get("/health").json() == {"status": "ok"}

from pathlib import Path

import pytest
from django.core.management import call_command
from django.test import RequestFactory
from whitenoise.middleware import WhiteNoiseMiddleware


def test_frontend_dir_defaults_next_to_backend(settings):
    from map_explorer import settings as project_settings

    expected = Path(project_settings.BASE_DIR).parent / "frontend" / "dist"
    assert expected == project_settings.MAP_EXPLORER_FRONTEND_DIR


def test_root_serves_index_and_assets(settings, tmp_path):
    # WhiteNoise reads WHITENOISE_ROOT when the middleware is built, so build a
    # fresh one with the same two settings the project sets when the directory exists.
    (tmp_path / "index.html").write_text("<html>Map Explorer</html>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    settings.WHITENOISE_ROOT = tmp_path
    settings.WHITENOISE_INDEX_FILE = True
    middleware = WhiteNoiseMiddleware(lambda _request: pytest.fail("should not reach Django"))
    factory = RequestFactory()

    index = middleware(factory.get("/"))
    assert index.status_code == 200
    assert b"Map Explorer" in b"".join(index.streaming_content)
    assert middleware(factory.get("/assets/app.js")).status_code == 200


def test_unknown_paths_fall_through_to_django(settings, tmp_path):
    (tmp_path / "index.html").write_text("x")
    settings.WHITENOISE_ROOT = tmp_path
    settings.WHITENOISE_INDEX_FILE = True
    sentinel = object()
    middleware = WhiteNoiseMiddleware(lambda _request: sentinel)
    for path in ("/admin/login/", "/api/catalogue", "/health"):
        assert middleware(RequestFactory().get(path)) is sentinel


@pytest.mark.django_db
def test_ensure_superuser_is_idempotent(monkeypatch):
    from django.contrib.auth import get_user_model

    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "root")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "pw-for-tests-123")
    monkeypatch.setenv("DJANGO_SUPERUSER_EMAIL", "root@example.org")
    call_command("ensure_superuser")
    call_command("ensure_superuser")
    users = get_user_model().objects.filter(username="root")
    assert users.count() == 1
    assert users[0].is_superuser and users[0].check_password("pw-for-tests-123")


@pytest.mark.django_db
def test_ensure_superuser_skips_without_env(monkeypatch):
    from django.contrib.auth import get_user_model

    monkeypatch.delenv("DJANGO_SUPERUSER_USERNAME", raising=False)
    monkeypatch.delenv("DJANGO_SUPERUSER_PASSWORD", raising=False)
    call_command("ensure_superuser")
    assert not get_user_model().objects.exists()

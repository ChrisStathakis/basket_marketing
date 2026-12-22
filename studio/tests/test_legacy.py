from unittest.mock import patch

import pytest
from django.test import Client
from django.urls import reverse

from library.models import Team


@pytest.fixture
def legacy_team(db):
    return Team.objects.create(slug="test-team", name="Test Team", short="Test", source="teams")


def test_legacy_routes_load(db, client):
    with patch("library.publish.sociald_health", return_value={"ok": False}):
        for url in ["/legacy/", "/legacy/calendar/", "/legacy/credentials/", "/legacy/publish/"]:
            response = client.get(url)
            assert response.status_code == 200, url


def test_legacy_team_detail_loads(db, client, legacy_team):
    response = client.get(f"/legacy/teams/{legacy_team.slug}/")
    assert response.status_code == 200


def test_legacy_asset_url_is_preserved(client):
    from pathlib import Path
    from django.conf import settings
    asset = Path(settings.ASSETS_ROOT) / "teams" / "olympiacos-piraeus" / "posts" / "01_feed_4x5.png"
    if not asset.is_file():
        pytest.skip("Local legacy media assets are not shipped in the clean release package.")
    response = client.get("/assets/teams/olympiacos-piraeus/posts/01_feed_4x5.png")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("image/png")


def test_old_urls_redirect_to_legacy(client):
    for source, destination in [
        ("/publish/", "/legacy/publish/"),
        ("/credentials/", "/legacy/credentials/"),
        ("/health/sociald/", "/legacy/health/sociald/"),
    ]:
        response = client.get(source)
        assert response.status_code in (301, 302)
        assert response["Location"] == destination


def test_new_shell_and_asset_library_routes(client):
    for url in ["/", "/asset-library/", "/data", "/ideas", "/matchups", "/settings"]:
        response = client.get(url)
        assert response.status_code == 200, url
        assert b"studio/assets/app.js" in response.content


def test_health_endpoint(db, client):
    response = client.get("/health/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert "snapshot" in payload


def test_sync_post_requires_csrf():
    client = Client(enforce_csrf_checks=True)
    response = client.post("/studio-api/v1/sync/")
    assert response.status_code == 403

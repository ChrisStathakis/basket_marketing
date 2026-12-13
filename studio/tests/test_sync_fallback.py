from unittest.mock import patch

import pytest

from analytics.models import DataSnapshot, SyncRun
from analytics.services.catchstats import ApiError, sync_catchstats


@pytest.mark.django_db
def test_failed_sync_preserves_current_snapshot():
    current = DataSnapshot.objects.create(
        season_api_id=6, season_title="2026-2027", status="success", is_current=True,
        counts={"teams": 20}, quality={"issues": []},
    )
    with patch("analytics.services.catchstats._get_json", side_effect=ApiError("offline")):
        with pytest.raises(ApiError):
            sync_catchstats()
    current.refresh_from_db()
    assert current.is_current is True
    run = SyncRun.objects.latest("started_at")
    assert run.status == "failed"
    assert "offline" in run.message

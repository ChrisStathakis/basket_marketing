import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "archive" / "2026-12-13" / "MANIFEST.json"


def test_archive_manifest_is_verified():
    if not MANIFEST.exists():
        pytest.skip("Local preserved legacy archive is not shipped in the clean release package.")
    assert MANIFEST.exists(), "archive manifest missing"
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert payload["entries"]
    assert all(entry.get("verified") for entry in payload["entries"] if entry.get("status") != "missing")
    assert (ROOT / "studio").exists()
    assert (ROOT / "data" / "teams").exists()
    for name in ["catchandstats_promo", "catchandstats_tier_promo", "top8_2026_27", "posts", "reels", "carousel"]:
        assert not (ROOT / name).exists(), f"obsolete directory still active: {name}"
        assert (ROOT / "archive" / "2026-12-13" / "projects" / name).exists(), name

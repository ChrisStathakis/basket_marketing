"""Shared pytest isolation for Catch & Stats Studio.

All tests run against a temporary ``DATA_ROOT`` so pytest never writes into,
renders into or cleans up the real workspace ``data/`` tree (including
``data/exports``, ``data/audio`` and ``data/runtime``). Only small read-only
branding assets and the optional canonical registry source are copied into the
temporary root. Tests that explicitly audit pre-rendered workspace galleries
read those artifacts from the real workspace path in read-only mode and skip
when the artifacts are not present (for example in a clean release checkout).
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest


@pytest.fixture(scope="session", autouse=True)
def isolated_data_root(tmp_path_factory):
    from django.conf import settings

    original_data_root = Path(settings.DATA_ROOT)
    root = tmp_path_factory.mktemp("studio_test_data") / "data"
    root.mkdir(parents=True, exist_ok=True)

    # Small read-only inputs needed by renderers/catalog checks.
    branding = original_data_root / "assets" / "branding"
    if branding.is_dir():
        shutil.copytree(branding, root / "assets" / "branding", dirs_exist_ok=True)
    series_source = original_data_root / "social-series.html"
    if series_source.is_file():
        shutil.copy2(series_source, root / "social-series.html")

    # Keep ASSETS_ROOT/STUDIO_ASSETS_ROOT pointing at their configured values
    # (legacy asset routes and explicit /assets references remain read-only);
    # only runtime writes via DATA_ROOT are redirected.
    settings.DATA_ROOT = root
    try:
        yield root
    finally:
        settings.DATA_ROOT = original_data_root

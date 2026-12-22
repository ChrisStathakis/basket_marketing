"""Shared runtime dependency checks for the Windows launchers.

The Studio's video export and validation pipeline requires both ``ffmpeg`` and
``ffprobe`` on PATH (or explicit ``M9_FFMPEG``/``M9_FFPROBE`` overrides) and an
FFmpeg build that includes the ``libx264`` encoder. Checks are read-only and
never download or install anything.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path


class DependencyError(RuntimeError):
    pass


def _resolve_binary(env_name: str, default_name: str) -> str:
    override = os.environ.get(env_name, "").strip().strip('"')
    if override:
        candidate = Path(override)
        if candidate.is_file():
            return str(candidate)
        found = shutil.which(override)
        if found:
            return found
        raise DependencyError(
            f"{env_name} points to {override!r}, but no executable was found there. "
            f"Install FFmpeg and set {env_name} to a valid ffmpeg/ffprobe executable, or remove the override."
        )
    found = shutil.which(default_name)
    if not found:
        raise DependencyError(
            f"FFmpeg and ffprobe are required for MP4 export and media validation, but {default_name} was not found on PATH. "
            "Install FFmpeg (a full build that includes libx264) and make sure ffmpeg.exe and ffprobe.exe are on PATH, "
            f"or set M9_FFMPEG and M9_FFPROBE to their full paths, then rerun the launcher."
        )
    return found


def _run_version(binary: str, label: str) -> str:
    try:
        proc = subprocess.run(
            [binary, "-hide_banner", "-version"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
        )
    except Exception as exc:  # noqa: BLE001
        raise DependencyError(f"Could not run {label} ({binary}): {exc}. Reinstall FFmpeg and retry.") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()[-1:] or ["unknown error"]
        raise DependencyError(f"{label} failed to start ({binary}, exit {proc.returncode}): {detail[0]}. Reinstall FFmpeg and retry.")
    lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
    if not lines:
        raise DependencyError(f"{label} returned no version information ({binary}). Reinstall FFmpeg and retry.")
    # "ffmpeg version 9.0.2-full_build ..." -> "9.0.2-full_build"
    parts = lines[0].split()
    return parts[2] if len(parts) >= 3 and parts[1].lower() == "version" else lines[0]


def _has_libx264(ffmpeg: str) -> bool:
    try:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-encoders"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
        )
    except Exception as exc:  # noqa: BLE001
        raise DependencyError(f"Could not inspect FFmpeg encoders ({ffmpeg}): {exc}. Reinstall FFmpeg and retry.") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()[-1:] or ["unknown error"]
        raise DependencyError(f"FFmpeg encoder check failed ({ffmpeg}, exit {proc.returncode}): {detail[0]}.")
    return bool(re.search(r"\blibx264\b", proc.stdout or ""))


def check_ffmpeg() -> dict:
    """Validate ffmpeg/ffprobe availability and libx264 support."""
    ffmpeg = _resolve_binary("M9_FFMPEG", "ffmpeg")
    ffprobe = _resolve_binary("M9_FFPROBE", "ffprobe")
    ffmpeg_version = _run_version(ffmpeg, "FFmpeg")
    ffprobe_version = _run_version(ffprobe, "ffprobe")
    if not _has_libx264(ffmpeg):
        raise DependencyError(
            f"FFmpeg at {ffmpeg} does not report the libx264 encoder required for H.264 MP4 export. "
            "Install a full FFmpeg build with libx264 support and retry the launcher."
        )
    return {
        "ok": True,
        "ffmpeg": ffmpeg,
        "ffprobe": ffprobe,
        "ffmpeg_version": ffmpeg_version,
        "ffprobe_version": ffprobe_version,
        "libx264": True,
    }

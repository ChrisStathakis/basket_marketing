"""Generate/refresh the local built-in non-vocal demo loops and subtle sound effects."""
from __future__ import annotations

from django.core.management.base import BaseCommand

from analytics.services import m9_audio


class Command(BaseCommand):
    help = "Generate the local built-in original demo loops/SFX and register them in the Audio Library (no network)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Regenerate built-in WAV files even if present.")

    def handle(self, *args, **options):
        assets = m9_audio.ensure_builtin_audio_library(force=bool(options.get("force")))
        for a in assets:
            self.stdout.write(f"{a.id} {a.key} {a.category} {a.duration_seconds:.2f}s {a.storage_path}")
        self.stdout.write(f"Built-in audio library ready: {len(assets)} assets (original locally synthesized, non-vocal).")

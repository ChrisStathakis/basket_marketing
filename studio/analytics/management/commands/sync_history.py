"""Fetch and cache completed historical seasons for M4.1 calculations."""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from analytics.services.history import HistoryError, sync_history


class Command(BaseCommand):
    help = "Bounded read-only import of completed team/player seasons from the public Catch & Stats API."

    def add_arguments(self, parser):
        parser.add_argument(
            "--seasons",
            default="",
            help="Comma-separated Season.api_id values. Default: every non-active season.",
        )
        parser.add_argument("--refresh", action="store_true", help="Ignore the local raw cache and refetch.")
        parser.add_argument("--no-db", action="store_true", help="Fetch/cache only; do not write normalized rows.")
        parser.add_argument("--delay", type=float, default=0.25, help="Delay between requests in seconds.")
        parser.add_argument("--cached-only", action="store_true", help="Offline import from local raw cache only; never open a network session.")

    def handle(self, *args, **options):
        raw = (options.get("seasons") or "").strip()
        season_ids = None
        if raw:
            try:
                season_ids = [int(item.strip()) for item in raw.split(",") if item.strip()]
            except ValueError as exc:
                raise CommandError("--seasons must be a comma-separated list of integers.") from exc
        try:
            summary = sync_history(
                season_ids,
                refresh=bool(options.get("refresh")),
                write_db=not bool(options.get("no_db")),
                delay=max(0.0, float(options.get("delay") or 0)),
                cached_only=bool(options.get("cached_only")),
            )
        except HistoryError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False))
        if not summary.get("ok"):
            raise CommandError("Historical ingestion reported incomplete or invalid seasons; see issues.")

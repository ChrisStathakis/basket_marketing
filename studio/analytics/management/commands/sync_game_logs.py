"""Bounded cached active-season analytics and completed-game player logs."""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from analytics.models import Season
from analytics.services.player_logs import PlayerLogError, sync_game_logs


class Command(BaseCommand):
    help = "Bounded read-only cache/import of active-season player analytics and completed-game player logs."

    def add_arguments(self, parser):
        parser.add_argument("--season", type=int, default=0, help="Season.api_id; default: active season.")
        parser.add_argument("--refresh", action="store_true", help="Ignore the local raw cache and refetch.")
        parser.add_argument("--delay", type=float, default=0.1, help="Delay between requests in seconds.")
        parser.add_argument("--max-requests", type=int, default=220, help="Hard bound on external requests.")
        parser.add_argument("--limit", type=int, default=0, help="Only process the first N completed games.")
        parser.add_argument("--no-db", action="store_true", help="Fetch/cache only; do not write PlayerGameLog rows.")
        parser.add_argument("--cached-only", action="store_true", help="Offline import from local cache only; never open a network session.")

    def handle(self, *args, **options):
        season = None
        if options.get("season"):
            season = Season.objects.filter(api_id=options["season"]).first()
            if season is None:
                raise CommandError(f"Season api_id {options['season']} was not found.")
        try:
            summary = sync_game_logs(
                season,
                refresh=bool(options.get("refresh")),
                delay=max(0.0, float(options.get("delay") or 0)),
                max_requests=max(1, int(options.get("max_requests") or 220)),
                limit=max(0, int(options.get("limit") or 0)),
                write_db=not bool(options.get("no_db")),
                cached_only=bool(options.get("cached_only")),
                progress=lambda text: self.stderr.write(text),
            )
        except PlayerLogError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False))
        if not summary.get("ok"):
            raise CommandError("Player log ingestion reported incomplete data; see quality_issues/truncated.")

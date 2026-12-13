import json

from django.core.management.base import BaseCommand, CommandError

from analytics.services.catchstats import sync_catchstats


class Command(BaseCommand):
    help = "Fetch the active Catch & Stats season into a versioned local snapshot."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true", help="Emit machine-readable summary")

    def handle(self, *args, **options):
        try:
            snapshot = sync_catchstats()
        except Exception as exc:  # noqa: BLE001
            raise CommandError(str(exc)) from exc
        payload = {
            "snapshot_id": snapshot.id,
            "created_at": snapshot.created_at.isoformat(),
            "season": snapshot.season_title,
            "status": snapshot.status,
            "counts": snapshot.counts,
            "quality": snapshot.quality,
            "raw_dir": snapshot.raw_dir,
        }
        if options.get("json"):
            self.stdout.write(json.dumps(payload, indent=2))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"synced {snapshot.season_title}: {snapshot.counts} | {snapshot.status}"
            ))

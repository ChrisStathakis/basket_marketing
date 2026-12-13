from django.contrib import admin

from .models import (
    DataSnapshot, Game, Player, PlayerTeamSeason, Season, SyncRun,
    Team, TeamGame, TeamSeason,
)


@admin.register(DataSnapshot)
class DataSnapshotAdmin(admin.ModelAdmin):
    list_display = ("created_at", "season_title", "status", "is_current")
    list_filter = ("status", "is_current")


@admin.register(SyncRun)
class SyncRunAdmin(admin.ModelAdmin):
    list_display = ("started_at", "finished_at", "status")


admin.site.register(Season)
admin.site.register(Team)
admin.site.register(Player)
admin.site.register(TeamSeason)
admin.site.register(PlayerTeamSeason)
admin.site.register(Game)
admin.site.register(TeamGame)

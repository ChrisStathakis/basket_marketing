from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from django.views.static import serve

from analytics import api, m3_api, m4_api
from studio import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", api.health),
    path("studio-api/v1/health/", api.health),
    path("studio-api/v1/dashboard/", api.dashboard),
    path("studio-api/v1/sync/", api.sync_now),
    path("studio-api/v1/sync/status/", api.sync_status),
    path("studio-api/v1/seasons/", api.seasons),
    path("studio-api/v1/teams/", api.teams),
    path("studio-api/v1/players/", api.players),
    path("studio-api/v1/games/", api.games),
    path("studio-api/v1/assets/", api.assets),
    path("studio-api/v1/settings/", api.app_settings),
    path("studio-api/v1/prototypes/", api.prototypes),
    path("studio-api/v1/matchups/selection/", api.fixture_selection),
    path("studio-api/v1/m3/templates/", m3_api.templates),
    path("studio-api/v1/m3/options/", m3_api.options),
    path("studio-api/v1/m3/projects/", m3_api.projects),
    path("studio-api/v1/m3/projects/<int:project_id>/", m3_api.project_detail),
    path("studio-api/v1/m3/projects/<int:project_id>/save/", m3_api.project_save),
    path("studio-api/v1/m3/projects/<int:project_id>/preview/", m3_api.project_preview),
    path("studio-api/v1/m3/projects/<int:project_id>/export/", m3_api.project_export),
    path("studio-api/v1/m3/exports/", m3_api.exports),
    path("studio-api/v1/m4/ideas/", m4_api.ideas),
    path("studio-api/v1/m4/ideas/<int:permanent_id>/", m4_api.idea_detail),
    path("studio-api/v1/m4/ideas/<int:permanent_id>/preview/", m4_api.idea_preview),
    path("studio-api/v1/m4/ideas/<int:permanent_id>/favorite/", m4_api.idea_favorite),
    path("studio-api/v1/m4/ideas/<int:permanent_id>/duplicate/", m4_api.idea_duplicate),
    path("studio-api/v1/m4/ideas/<int:permanent_id>/create/", m4_api.idea_create),
    path("studio-api/v1/m4/ideas/<int:permanent_id>/open/", m4_api.idea_open),
    path("studio-api/v1/m4/discovery/", m4_api.discovery),
    path("studio-api/v1/m4/discovery/<int:permanent_id>/save/", m4_api.discovery_save),
    path("studio-api/v1/m4/discovery/<int:permanent_id>/dismiss/", m4_api.discovery_dismiss),
    path("studio-api/v1/m4/matrix/", m4_api.matrix),
    path("studio-api/", include("rest_framework.urls")),
    path("studio/render/<int:project_id>/", m3_api.render_page),

    # Legacy Studio remains fully separate and intact.
    path("legacy/", include("library.urls")),
    path("publish/", RedirectView.as_view(url="/legacy/publish/", permanent=False)),
    path("publish/youtube/authorize/", views.legacy_youtube_authorize),
    path("publish/youtube/callback/", views.legacy_youtube_callback),
    path("credentials/", RedirectView.as_view(url="/legacy/credentials/", permanent=False)),
    path("teams/<slug:slug>/", views.legacy_team_redirect),
    path("calendar/", RedirectView.as_view(url="/calendar", permanent=False)),
    path("health/sociald/", RedirectView.as_view(url="/legacy/health/sociald/", permanent=False)),

    # Existing static media paths must never be shadowed by the SPA.
    path("assets/<path:path>", serve, {"document_root": settings.ASSETS_ROOT}),
    path("studio-assets/<path:path>", serve, {"document_root": settings.STUDIO_ASSETS_ROOT}),
    path("studio-exports/m3/<path:path>", serve, {"document_root": settings.DATA_ROOT / "exports" / "m3"}),
    path("studio-exports/<path:path>", serve, {"document_root": settings.DATA_ROOT / "exports" / "prototypes"}),

    re_path(
        r"^(?!legacy/|admin/|assets/|studio-assets/|studio-exports/|static/|studio-api/|health/).*$",
        views.spa,
        name="studio_spa",
    ),
]

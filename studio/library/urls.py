from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("calendar/", views.calendar, name="calendar"),
    path("teams/<slug:slug>/", views.team_detail, name="team"),
    path("publish/", views.publish_status, name="publish"),
    path("credentials/", views.credentials_page, name="credentials"),
    path("publish/youtube/authorize/", views.youtube_authorize, name="youtube_authorize"),
    path("publish/youtube/callback/", views.youtube_callback, name="youtube_callback"),
    path("publish/run/", views.publish_now, name="publish_now"),
    path("publish/browser/", views.publish_browser, name="publish_browser"),
    path("health/sociald/", views.sociald_health_view, name="sociald_health"),
]

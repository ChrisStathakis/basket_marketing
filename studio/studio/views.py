from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def spa(request):
    return render(request, "studio/index.html")


def legacy_team_redirect(request, slug):
    return redirect("team", slug=slug)


def legacy_youtube_authorize(request):
    return redirect("youtube_authorize")


def legacy_youtube_callback(request):
    return redirect("youtube_callback")

from django.contrib import admin
from django import forms

from .models import Asset, Credentials, PublishAttempt, Team, TextDoc


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ["name", "source", "record", "ptf", "allowed", "updated_at"]
    list_filter = ["source"]
    search_fields = ["name", "slug"]


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ["team", "kind", "label", "status", "scheduled_for", "platforms", "posted"]
    list_filter = ["kind", "status", "posted", "team"]
    search_fields = ["label", "note"]
    date_hierarchy = "scheduled_for"


@admin.register(TextDoc)
class TextDocAdmin(admin.ModelAdmin):
    list_display = ["team", "doc", "updated_at"]
    list_filter = ["doc"]


SECRET_FIELDS = ["yt_client_secret", "yt_refresh_token", "meta_access_token",
                 "meta_app_secret", "tt_client_secret", "tt_access_token"]


class CredentialsForm(forms.ModelForm):
    class Meta:
        model = Credentials
        fields = "__all__"
        widgets = {f: forms.PasswordInput(render_value=True) for f in SECRET_FIELDS}


@admin.register(Credentials)
class CredentialsAdmin(admin.ModelAdmin):
    form = CredentialsForm
    list_display = ["platform", "label", "is_active", "updated_at"]

    @admin.display(boolean=True, description="Active")
    def is_active(self, obj):
        return obj.is_active

    fieldsets = [
        (None, {"fields": ["platform", "label"]}),
        ("YouTube — Google Cloud OAuth", {"fields": ["yt_client_id", "yt_client_secret", "yt_refresh_token", "yt_channel_id"]}),
        ("Meta — Graph API (FB + IG)", {"fields": ["meta_access_token", "meta_page_id", "meta_ig_id", "meta_public_base_url", "meta_app_id", "meta_app_secret"]}),
        ("TikTok — Content Posting API", {"fields": ["tt_client_key", "tt_client_secret", "tt_access_token", "tt_open_id"]}),
    ]


@admin.register(PublishAttempt)
class PublishAttemptAdmin(admin.ModelAdmin):
    list_display = ["asset", "platform", "status", "created_at"]
    list_filter = ["platform", "status"]

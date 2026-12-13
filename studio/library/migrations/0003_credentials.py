from django.db import migrations, models


def migrate_social(apps, schema_editor):
    SocialAccount = apps.get_model("library", "SocialAccount")
    Credentials = apps.get_model("library", "Credentials")
    for s in SocialAccount.objects.all():
        c = (s.creds or {})
        row, _ = Credentials.objects.get_or_create(platform=s.platform, defaults={"label": s.label or ""})
        if s.platform == "youtube":
            web = c.get("client_config", {}).get("web", {}) or c.get("client_config", {}).get("installed", {})
            row.yt_client_id = web.get("client_id", "")
            row.yt_client_secret = web.get("client_secret", "")
            tok = c.get("token", {})
            row.yt_refresh_token = tok.get("refresh_token", "")
        elif s.platform == "meta":
            row.meta_access_token = c.get("access_token", "")
            row.meta_page_id = c.get("page_id", "")
            row.meta_ig_id = c.get("ig_id", "")
            row.meta_public_base_url = c.get("public_base_url", "")
        elif s.platform == "tiktok":
            row.tt_client_key = c.get("client_key", "")
            row.tt_access_token = c.get("access_token", "")
            row.tt_open_id = c.get("open_id", "")
        row.save()


class Migration(migrations.Migration):
    dependencies = [("library", "0002_socialaccount_publishattempt")]

    operations = [
        migrations.CreateModel(
            name="Credentials",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("platform", models.CharField(choices=[("youtube", "YouTube"), ("meta", "Meta (FB+IG)"), ("tiktok", "TikTok")], max_length=10, unique=True)),
                ("label", models.CharField(blank=True, max_length=120)),
                ("yt_client_id", models.CharField(blank=True, max_length=200)),
                ("yt_client_secret", models.CharField(blank=True, max_length=200)),
                ("yt_refresh_token", models.CharField(blank=True, max_length=500)),
                ("yt_channel_id", models.CharField(blank=True, max_length=100)),
                ("meta_access_token", models.CharField(blank=True, max_length=500)),
                ("meta_page_id", models.CharField(blank=True, max_length=100)),
                ("meta_ig_id", models.CharField(blank=True, max_length=100)),
                ("meta_public_base_url", models.CharField(blank=True, max_length=300)),
                ("meta_app_id", models.CharField(blank=True, max_length=100)),
                ("meta_app_secret", models.CharField(blank=True, max_length=200)),
                ("tt_client_key", models.CharField(blank=True, max_length=200)),
                ("tt_client_secret", models.CharField(blank=True, max_length=200)),
                ("tt_access_token", models.CharField(blank=True, max_length=500)),
                ("tt_open_id", models.CharField(blank=True, max_length=100)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"verbose_name_plural": "Credentials"},
        ),
        migrations.RunPython(migrate_social, migrations.RunPython.noop),
        migrations.DeleteModel(name="SocialAccount"),
    ]

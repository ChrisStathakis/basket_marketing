from django.db import models


class Team(models.Model):
    SOURCE_CHOICES = [("teams", "teams"), ("R14", "R14")]
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    short = models.CharField(max_length=60, blank=True)
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="teams")
    url = models.URLField(max_length=300, blank=True)
    record = models.CharField(max_length=40, blank=True)
    players = models.CharField(max_length=10, blank=True)
    ptf = models.CharField(max_length=5, blank=True)
    allowed = models.CharField(max_length=5, blank=True)
    differential = models.CharField(max_length=10, blank=True)
    ortg = models.CharField(max_length=10, blank=True)
    drtg = models.CharField(max_length=10, blank=True)
    pace = models.CharField(max_length=10, blank=True)
    top = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Asset(models.Model):
    KIND_CHOICES = [("post", "post"), ("reel", "reel"), ("screen", "screen"), ("other", "other")]
    STATUS_CHOICES = [("draft", "draft"), ("ready", "ready"), ("needs_fix", "needs fix")]
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="assets")
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default="post")
    label = models.CharField(max_length=120)
    relpath = models.CharField(max_length=300, unique=True)
    width = models.IntegerField(null=True, blank=True)
    height = models.IntegerField(null=True, blank=True)
    size = models.BigIntegerField(null=True, blank=True)
    duration = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="draft")
    note = models.TextField(blank=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    platforms = models.CharField(max_length=100, blank=True, help_text="comma: instagram,facebook,youtube,tiktok")
    posted = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["kind", "label"]

    def __str__(self):
        return f"{self.team.short or self.team.slug} / {self.label}"

    @property
    def url(self):
        return "/assets/" + self.relpath.replace("\\", "/")

    @property
    def platform_list(self):
        return [p for p in (self.platforms or "").split(",") if p]


class TextDoc(models.Model):
    DOC_CHOICES = [("text", "text.txt"), ("captions", "captions.md"), ("tags", "tags.txt")]
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="docs")
    doc = models.CharField(max_length=10, choices=DOC_CHOICES)
    body = models.TextField(blank=True)
    path = models.CharField(max_length=400, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("team", "doc")]
        ordering = ["doc"]

    def __str__(self):
        return f"{self.team.short or self.team.slug} / {self.doc}"


class Credentials(models.Model):
    """One row per platform, explicit fields (no JSON blobs). Local DB, plain text."""
    PLATFORMS = [("youtube", "YouTube"), ("meta", "Meta (FB+IG)"), ("tiktok", "TikTok")]
    platform = models.CharField(max_length=10, choices=PLATFORMS, unique=True)
    label = models.CharField(max_length=120, blank=True)
    # YouTube (Google Cloud OAuth client)
    yt_client_id = models.CharField(max_length=200, blank=True)
    yt_client_secret = models.CharField(max_length=200, blank=True)
    yt_refresh_token = models.CharField(max_length=500, blank=True)
    yt_channel_id = models.CharField(max_length=100, blank=True)
    # Meta (Graph API)
    meta_access_token = models.CharField(max_length=500, blank=True)
    meta_page_id = models.CharField(max_length=100, blank=True)
    meta_ig_id = models.CharField(max_length=100, blank=True)
    meta_public_base_url = models.CharField(max_length=300, blank=True)
    meta_app_id = models.CharField(max_length=100, blank=True)
    meta_app_secret = models.CharField(max_length=200, blank=True)
    # TikTok (Content Posting API)
    tt_client_key = models.CharField(max_length=200, blank=True)
    tt_client_secret = models.CharField(max_length=200, blank=True)
    tt_access_token = models.CharField(max_length=500, blank=True)
    tt_open_id = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Credentials"

    def __str__(self):
        return f"{self.platform} ({'active' if self.is_active else 'off'})"

    @property
    def is_active(self):
        if self.platform == "youtube":
            return bool(self.yt_refresh_token)
        if self.platform == "meta":
            return bool(self.meta_access_token and self.meta_page_id)
        if self.platform == "tiktok":
            return bool(self.tt_client_key and self.tt_access_token)
        return False

    @property
    def active(self):  # template/admin friendly alias
        return self.is_active


class PublishAttempt(models.Model):
    STATUS = [("success", "success"), ("failed", "failed")]
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="publish_logs")
    platform = models.CharField(max_length=10)
    status = models.CharField(max_length=10, choices=STATUS)
    remote_url = models.URLField(max_length=500, blank=True)
    message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.asset} -> {self.platform}: {self.status}"

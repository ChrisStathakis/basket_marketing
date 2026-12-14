from django.db import models
from django.utils import timezone


class Project(models.Model):
    """Snapshot-bound single-graphic project for the M3 template workflows."""

    SERIES = [("wednesday", "Wednesday"), ("sunday", "Sunday")]
    name = models.CharField(max_length=240)
    template_key = models.CharField(max_length=60)
    series = models.CharField(max_length=20, choices=SERIES)
    snapshot = models.ForeignKey("analytics.DataSnapshot", null=True, blank=True, on_delete=models.SET_NULL)
    data_bundle = models.JSONField(default=dict, blank=True)
    config = models.JSONField(default=dict, blank=True)
    evidence = models.JSONField(default=dict, blank=True)
    headline = models.TextField(blank=True)
    subtitle = models.TextField(blank=True)
    captions = models.JSONField(default=dict, blank=True)
    claims_stale = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.name


class ContentIdea(models.Model):
    """Canonical M4 idea registry plus user-created custom duplicates."""

    SERIES = [("wednesday", "Wednesday"), ("sunday", "Sunday")]
    permanent_id = models.IntegerField(unique=True)
    title = models.CharField(max_length=240)
    series = models.CharField(max_length=20, choices=SERIES)
    is_custom = models.BooleanField(default=False)
    base_idea = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="custom_duplicates"
    )
    metric = models.CharField(max_length=240, blank=True)
    description = models.TextField(blank=True)
    chart_type = models.CharField(max_length=40, blank=True)
    entity_type = models.CharField(max_length=20, blank=True)
    calculation_key = models.CharField(max_length=80, blank=True)
    required_data = models.JSONField(default=list, blank=True)
    filters = models.JSONField(default=list, blank=True)
    data_status = models.CharField(max_length=30, blank=True)
    status_note = models.TextField(blank=True)
    blocked_reason = models.TextField(blank=True)
    visual_clarity = models.IntegerField(default=80)
    temporal_scope = models.CharField(max_length=20, default="current")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["permanent_id"]

    def save(self, *args, **kwargs):
        self.updated_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.permanent_id:02d} {self.title}"


class IdeaFavorite(models.Model):
    idea = models.OneToOneField(ContentIdea, on_delete=models.CASCADE, related_name="favorite")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Favorite {self.idea_id}"


class IdeaActivity(models.Model):
    KINDS = [
        ("view", "View"),
        ("preview", "Preview"),
        ("open", "Open"),
        ("favorite", "Favorite"),
        ("unfavorite", "Unfavorite"),
        ("saved_candidate", "Saved candidate"),
        ("dismiss", "Dismiss"),
        ("create", "Create project"),
        ("export", "Export"),
        ("duplicate", "Duplicate"),
    ]
    idea = models.ForeignKey(ContentIdea, on_delete=models.CASCADE, related_name="activities")
    kind = models.CharField(max_length=30, choices=KINDS)
    snapshot_id = models.IntegerField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["idea", "kind", "created_at"]),
        ]

    def __str__(self):
        return f"{self.idea_id} {self.kind} {self.created_at:%Y-%m-%d %H:%M}"

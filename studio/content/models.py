from django.db import models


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
    """Placeholder registry populated in M3/M4; intentionally empty for M1/M2."""
    permanent_id = models.IntegerField(unique=True)
    title = models.CharField(max_length=240)
    series = models.CharField(max_length=20, choices=[("wednesday", "Wednesday"), ("sunday", "Sunday")])
    is_custom = models.BooleanField(default=False)

    class Meta:
        ordering = ["permanent_id"]

    def __str__(self):
        return f"{self.permanent_id:02d} {self.title}"

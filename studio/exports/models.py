from django.db import models


class ProjectExport(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    project = models.ForeignKey("content.Project", on_delete=models.CASCADE, related_name="exports")
    path = models.CharField(max_length=500)
    width = models.IntegerField(default=1080)
    height = models.IntegerField(default=1350)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.project_id} {self.created_at:%Y-%m-%d %H:%M}"


class ExportVersion(models.Model):
    """M6 export package: one format, ordered slides, public text files, data/provenance files, ZIP."""

    FORMATS = [("native", "Native 1080x1350"), ("square", "Square 1080x1080"), ("story", "Story 1080x1920")]
    STATUSES = [("running", "Running"), ("completed", "Completed"), ("failed", "Failed")]

    project = models.ForeignKey("content.Project", on_delete=models.CASCADE, related_name="export_versions")
    sequence_id = models.CharField(max_length=140, unique=True)
    format = models.CharField(max_length=20, choices=FORMATS, default="native")
    status = models.CharField(max_length=20, choices=STATUSES, default="running")
    progress = models.IntegerField(default=0)
    error = models.TextField(blank=True)
    out_dir = models.CharField(max_length=500, blank=True)
    zip_path = models.CharField(max_length=500, blank=True)
    width = models.IntegerField(default=1080)
    height = models.IntegerField(default=1340)
    slide_count = models.IntegerField(default=1)
    manifest = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["project", "created_at"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"{self.sequence_id} {self.status}"


class PrototypeExport(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    slug = models.SlugField(max_length=120)
    series = models.CharField(max_length=20)
    path = models.CharField(max_length=500)
    width = models.IntegerField(default=1080)
    height = models.IntegerField(default=1350)
    snapshot = models.ForeignKey("analytics.DataSnapshot", null=True, blank=True, on_delete=models.SET_NULL)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["created_at", "slug"]

    def __str__(self):
        return self.slug

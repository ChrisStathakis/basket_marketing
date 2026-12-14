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

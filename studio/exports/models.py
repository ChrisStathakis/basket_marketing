from django.db import models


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

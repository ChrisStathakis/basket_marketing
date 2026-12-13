from django.db import models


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

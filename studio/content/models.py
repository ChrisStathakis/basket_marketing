from django.db import models
from django.utils import timezone


class Project(models.Model):
    """Snapshot-bound single-graphic or carousel project."""

    SERIES = [("wednesday", "Wednesday"), ("sunday", "Sunday")]
    KINDS = [("single", "Single image"), ("carousel", "Carousel")]
    STATUSES = [
        ("draft", "Draft"),
        ("in_review", "In Review"),
        ("ready", "Ready"),
        ("exported", "Exported"),
        ("published", "Published"),
        ("archived", "Archived"),
    ]
    ACTIVE_STATUSES = ("draft", "in_review", "ready", "exported", "published")
    name = models.CharField(max_length=240)
    template_key = models.CharField(max_length=60)
    series = models.CharField(max_length=20, choices=SERIES)
    kind = models.CharField(max_length=20, choices=KINDS, default="single")
    snapshot = models.ForeignKey("analytics.DataSnapshot", null=True, blank=True, on_delete=models.SET_NULL)
    data_bundle = models.JSONField(default=dict, blank=True)
    config = models.JSONField(default=dict, blank=True)
    design = models.JSONField(default=dict, blank=True)
    slides = models.JSONField(default=list, blank=True)
    evidence = models.JSONField(default=dict, blank=True)
    headline = models.TextField(blank=True)
    subtitle = models.TextField(blank=True)
    captions = models.JSONField(default=dict, blank=True)
    claims_stale = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUSES, default="draft", db_index=True)
    planned_date = models.DateField(null=True, blank=True, db_index=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    previous_status = models.CharField(max_length=20, blank=True)
    headline_alternatives = models.JSONField(default=list, blank=True)
    copy_data = models.JSONField(default=dict, blank=True)
    dismissed_warnings = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_carousel(self) -> bool:
        return self.kind == "carousel"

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


class GenerationJob(models.Model):
    """M7 on-demand generation job: progress, failure, cancellation and idempotency.

    The idempotency key is unique so double-clicks and retries resolve to the same
    job/project instead of creating duplicate drafts.
    """

    SERIES = [("wednesday", "Wednesday"), ("sunday", "Sunday")]
    STATUSES = [
        ("queued", "Queued"),
        ("running", "Running"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]
    idempotency_key = models.CharField(max_length=140, unique=True)
    series = models.CharField(max_length=20, choices=SERIES)
    status = models.CharField(max_length=20, choices=STATUSES, default="queued", db_index=True)
    stage = models.CharField(max_length=160, blank=True)
    progress = models.IntegerField(default=0)
    request_payload = models.JSONField(default=dict, blank=True)
    result = models.JSONField(default=dict, blank=True)
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.SET_NULL, related_name="generation_jobs")
    error = models.TextField(blank=True)
    cancel_requested = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["series", "status", "created_at"]),
        ]

    def __str__(self):
        return f"{self.id} {self.series} {self.status}"


class GenerationPackage(models.Model):
    """M9.8 connected multi-format generation package.

    One package groups the connected outputs produced by an M7 generation job
    for a single pinned snapshot lineage: post/carousel projects + M6 export
    versions, editable M9.4 Reel composition + real MP4 render, story graphic,
    captions and thumbnail. Nothing is published or scheduled.
    """

    STATUSES = [
        ("building", "Building"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]
    job = models.OneToOneField(GenerationJob, null=True, blank=True, on_delete=models.SET_NULL, related_name="m98_package")
    name = models.CharField(max_length=240)
    series = models.CharField(max_length=20, db_index=True)
    format_key = models.CharField(max_length=40, default="all")
    status = models.CharField(max_length=20, choices=STATUSES, default="building", db_index=True)
    snapshot = models.ForeignKey("analytics.DataSnapshot", null=True, blank=True, on_delete=models.SET_NULL)
    lineage = models.JSONField(default=dict, blank=True)
    artifacts = models.JSONField(default=dict, blank=True)
    captions = models.JSONField(default=dict, blank=True)
    summary = models.JSONField(default=dict, blank=True)
    source_request = models.JSONField(default=dict, blank=True)
    warnings = models.JSONField(default=list, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["series", "format_key", "created_at"])]

    def __str__(self):
        return f"{self.id} {self.series} {self.format_key} {self.status}"


class VideoComposition(models.Model):
    """M9.4 editable video composition pinned to one validated snapshot.

    ``dataset`` is a compact, template-specific frozen evidence payload (not a
    pointer to live data). ``scenes`` holds the editable timeline. Manual text
    fields are tracked per scene so explicit data refreshes can preserve edits
    while flagging stale claims.
    """

    SERIES = [("wednesday", "Wednesday"), ("sunday", "Sunday")]
    name = models.CharField(max_length=240)
    template_key = models.CharField(max_length=10, db_index=True)
    series = models.CharField(max_length=20, choices=SERIES)
    source_project = models.ForeignKey("content.Project", null=True, blank=True, on_delete=models.SET_NULL, related_name="derived_video_compositions")
    source_revision = models.ForeignKey("content.ProjectRevision", null=True, blank=True, on_delete=models.SET_NULL, related_name="derived_video_compositions")
    source_meta = models.JSONField(default=dict, blank=True)
    conversion_key = models.CharField(max_length=80, unique=True, null=True, blank=True)
    snapshot = models.ForeignKey("analytics.DataSnapshot", null=True, blank=True, on_delete=models.SET_NULL, related_name="video_compositions")
    snapshot_meta = models.JSONField(default=dict, blank=True)
    dataset = models.JSONField(default=dict, blank=True)
    scenes = models.JSONField(default=list, blank=True)
    editor_settings = models.JSONField(default=dict, blank=True)
    claims_stale = models.BooleanField(default=False)
    stale_warnings = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return self.name


class VideoCompositionRevision(models.Model):
    KINDS = [
        ("create", "Created"),
        ("save", "Manual save"),
        ("autosave", "Autosave"),
        ("rename", "Renamed"),
        ("duplicate", "Duplicated"),
        ("restore", "Restored"),
        ("pre-refresh", "Pre-refresh snapshot"),
        ("data-refresh", "Data refresh"),
        ("lock", "Lock change"),
    ]
    composition = models.ForeignKey(VideoComposition, on_delete=models.CASCADE, related_name="revisions")
    kind = models.CharField(max_length=24, choices=KINDS, default="save")
    payload = models.JSONField(default=dict, blank=True)
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["composition", "created_at"])]

    def __str__(self):
        return f"Video {self.composition_id} {self.kind} {self.created_at:%Y-%m-%d %H:%M}"


class VideoRenderVersion(models.Model):
    STATUSES = [
        ("queued", "Queued"),
        ("preparing", "Preparing"),
        ("rendering", "Rendering"),
        ("encoding", "Encoding"),
        ("validating", "Validating"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]
    ACTIVE_STATUSES = ("preparing", "rendering", "encoding", "validating")
    composition = models.ForeignKey(VideoComposition, on_delete=models.CASCADE, related_name="renders")
    sequence_id = models.CharField(max_length=80, unique=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="queued", db_index=True)
    progress = models.IntegerField(default=0)
    stage = models.CharField(max_length=180, blank=True)
    error = models.TextField(blank=True)
    revision_id = models.IntegerField(null=True, blank=True)
    output_dir = models.CharField(max_length=500, blank=True)
    mp4_path = models.CharField(max_length=500, blank=True)
    mp4_url = models.CharField(max_length=500, blank=True)
    profile = models.CharField(max_length=40, default="vertical_1080x1920_30")
    width = models.IntegerField(default=1080)
    height = models.IntegerField(default=1920)
    fps = models.IntegerField(default=30)
    crf = models.IntegerField(default=19)
    priority = models.IntegerField(default=0)
    attempt = models.IntegerField(default=1)
    retry_of = models.IntegerField(null=True, blank=True)
    cancel_requested = models.BooleanField(default=False)
    worker_id = models.CharField(max_length=80, blank=True, default="")
    started_at = models.DateTimeField(null=True, blank=True)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["composition", "status", "created_at"]),
            models.Index(fields=["status", "priority", "created_at"]),
        ]

    def __str__(self):
        return f"{self.sequence_id} {self.status}"


class AudioAsset(models.Model):
    """M9.7 local Audio Library asset (builtin generated demo/sfx or user-imported audio).

    Originals chosen by the user are copied into local storage under immutable
    generated filenames; ``storage_path`` is always relative to DATA_ROOT/audio
    and is never exposed to public content or client APIs.
    """

    CATEGORIES = [
        ("music", "Music"),
        ("sfx", "Sound effect"),
        ("narration", "Narration"),
        ("other", "Other audio"),
    ]
    SOURCE_KINDS = [
        ("builtin", "Locally generated demo/SFX"),
        ("upload", "User-imported local audio"),
    ]
    key = models.CharField(max_length=80, unique=True, null=True, blank=True)
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=20, choices=CATEGORIES, default="music", db_index=True)
    source_kind = models.CharField(max_length=20, choices=SOURCE_KINDS, default="upload", db_index=True)
    original_filename = models.CharField(max_length=255, blank=True)
    storage_path = models.CharField(max_length=500)
    mime_type = models.CharField(max_length=100, blank=True)
    format_name = models.CharField(max_length=100, blank=True)
    codec = models.CharField(max_length=40, blank=True)
    duration_seconds = models.FloatField(default=0)
    sample_rate = models.IntegerField(default=0)
    channels = models.IntegerField(default=0)
    bit_rate = models.IntegerField(default=0)
    size_bytes = models.IntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True)
    credit = models.CharField(max_length=240, blank=True)
    license = models.CharField(max_length=240, blank=True)
    source_url = models.CharField(max_length=300, blank=True)
    notes = models.TextField(blank=True)
    provenance_label = models.CharField(max_length=240, blank=True)
    is_builtin = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["is_builtin", "category", "name", "id"]
        indexes = [models.Index(fields=["category", "source_kind"])]

    def __str__(self):
        return f"{self.id} {self.name} ({self.source_kind})"


class ProjectRevision(models.Model):
    """Recoverable save/autosave/restore snapshot for a project.

    The payload is the editable project state without rendered HTML. Revisions
    created around Update Project Data may also carry the previous frozen data
    bundle so a restore is exact.
    """

    KINDS = [
        ("save", "Manual save"),
        ("autosave", "Autosave"),
        ("restore", "Restore"),
        ("update-data", "Data update"),
        ("pre-update", "Pre-update snapshot"),
        ("status", "Status change"),
        ("schedule", "Schedule change"),
        ("archive", "Archive change"),
        ("copy", "Copy change"),
    ]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="revisions")
    kind = models.CharField(max_length=20, choices=KINDS, default="save")
    payload = models.JSONField(default=dict, blank=True)
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["project", "created_at"]),
        ]

    def __str__(self):
        return f"Project {self.project_id} {self.kind} {self.created_at:%Y-%m-%d %H:%M}"

from django.db import models


class DataSnapshot(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    source = models.CharField(max_length=40, default="catchandstats-api")
    season_api_id = models.IntegerField(null=True, blank=True)
    season_title = models.CharField(max_length=40, blank=True)
    status = models.CharField(max_length=20, default="success")
    raw_dir = models.CharField(max_length=500, blank=True)
    counts = models.JSONField(default=dict, blank=True)
    quality = models.JSONField(default=dict, blank=True)
    is_current = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.season_title}"


class Season(models.Model):
    api_id = models.IntegerField(unique=True)
    title = models.CharField(max_length=40)
    code = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=False)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-title"]

    def __str__(self):
        return self.title


class Team(models.Model):
    api_id = models.IntegerField(unique=True)
    code = models.CharField(max_length=20, blank=True)
    tv_code = models.CharField(max_length=20, blank=True)
    name = models.CharField(max_length=200)
    alias = models.CharField(max_length=200, blank=True)
    slug = models.SlugField(max_length=200, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def mark(self):
        return (self.tv_code or self.code or self.name[:3]).upper()


class Player(models.Model):
    api_id = models.IntegerField(unique=True)
    name = models.CharField(max_length=200)
    display_name = models.CharField(max_length=200, blank=True)
    position = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.display_name or self.name


class TeamSeason(models.Model):
    api_id = models.IntegerField(unique=True)
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="team_seasons")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="team_seasons")
    title = models.CharField(max_length=200, blank=True)
    stats = models.JSONField(default=dict, blank=True)
    games_played = models.IntegerField(null=True, blank=True)
    wins = models.IntegerField(null=True, blank=True)
    losses = models.IntegerField(null=True, blank=True)
    pace = models.FloatField(null=True, blank=True)
    ppp = models.FloatField(null=True, blank=True)
    allowed_ppp = models.FloatField(null=True, blank=True)
    ppp_diff = models.FloatField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("team", "season")]
        ordering = ["team__name"]

    def __str__(self):
        return f"{self.team} {self.season}"


class PlayerTeamSeason(models.Model):
    api_id = models.IntegerField(unique=True)
    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="team_seasons")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="player_seasons")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="player_seasons")
    title = models.CharField(max_length=300, blank=True)
    position = models.CharField(max_length=40, blank=True)
    stats = models.JSONField(default=dict, blank=True)
    qualified_min_games = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("player", "team", "season")]
        ordering = ["player__name"]

    def __str__(self):
        return f"{self.player} {self.team} {self.season}"


class Game(models.Model):
    api_id = models.IntegerField(unique=True)
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="games")
    round_title = models.CharField(max_length=20, blank=True)
    game_code = models.CharField(max_length=30, blank=True)
    identifier = models.CharField(max_length=120, blank=True)
    date_played = models.DateField(null=True, blank=True)
    is_played = models.BooleanField(default=False)
    title = models.CharField(max_length=300, blank=True)
    home_team = models.ForeignKey(Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="home_games")
    away_team = models.ForeignKey(Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="away_games")
    home_score = models.IntegerField(null=True, blank=True)
    away_score = models.IntegerField(null=True, blank=True)
    extra_periods = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date_played", "api_id"]

    def __str__(self):
        return self.title or f"Game {self.api_id}"


class TeamGame(models.Model):
    api_id = models.IntegerField(unique=True)
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="team_games")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="team_games")
    is_home = models.BooleanField(default=False)
    points = models.IntegerField(null=True, blank=True)
    allowed_points = models.IntegerField(null=True, blank=True)
    partials = models.JSONField(default=list, blank=True)
    extra_periods = models.IntegerField(default=0)
    stats = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("game", "team")]
        ordering = ["game__date_played", "team__name"]

    def __str__(self):
        return f"{self.team} @ {self.game_id}"


class PlayerGameLog(models.Model):
    """One exact player-game box score row from the public read-only API.

    Only completed current-season games are ingested by the bounded cached
    ``sync_game_logs`` command. Frozen project bundles never change when this
    layer refreshes.
    """

    api_id = models.IntegerField(unique=True)
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="player_game_logs")
    game_team = models.ForeignKey(TeamGame, null=True, blank=True, on_delete=models.SET_NULL, related_name="player_game_logs")
    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="game_logs")
    player_season = models.ForeignKey(PlayerTeamSeason, on_delete=models.CASCADE, related_name="game_logs")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="player_game_logs")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="player_game_logs")
    date_played = models.DateField(null=True, blank=True)
    stats = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["game__date_played", "game_id", "api_id"]
        indexes = [
            models.Index(fields=["season", "date_played"]),
            models.Index(fields=["player_season", "game"]),
        ]

    def __str__(self):
        return f"{self.player} · {self.game}"


class SyncRun(models.Model):
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, default="running")
    message = models.TextField(blank=True)
    snapshot = models.ForeignKey(DataSnapshot, null=True, blank=True, on_delete=models.SET_NULL)
    counts = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.started_at:%Y-%m-%d %H:%M} {self.status}"

import uuid

from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models

# Adresse Ethereum : "0x" + 40 caractères hexadécimaux
eth_address_validator = RegexValidator(
    regex=r"^0x[a-fA-F0-9]{40}$",
    message="Adresse wallet invalide (format attendu : 0x + 40 caractères hexadécimaux).",
)

MAX_VOTES_PER_PROPOSAL = 10   # plafond du quadratic voting (coût max = 100 crédits)


# ===============================================================
# 1. UTILISATEUR : 4 rôles
# ===============================================================
class StakeholderUser(AbstractUser):
    class Role(models.TextChoices):
        CITIZEN = "CITIZEN", "Citoyen / Habitant de la commune"
        MUNICIPAL_AUDITOR = "MUNICIPAL_AUDITOR", "Auditeur municipal"
        NATIONAL_ADMIN = "NATIONAL_ADMIN", "Admin ministère / gouvernorat"
        AGENT_SERVICE = "AGENT_SERVICE", "Compte de service Agent IA / MCP"

    role = models.CharField(max_length=24, choices=Role.choices, default=Role.CITIZEN)
    governorate = models.CharField(max_length=64, db_index=True, default="Kasserine")
    wallet_address = models.CharField(
        max_length=42, blank=True, null=True, validators=[eth_address_validator])
    preferred_dialect = models.CharField(max_length=16, default="ar-TN")
    voice_credits = models.PositiveIntegerField(
        default=100, help_text="Crédits de vote quadratique disponibles")

    def __str__(self):
        return f"{self.username} ({self.role})"


# ===============================================================
# 2. COMMUNE (équivalent de CooperativeUnit)
# ===============================================================
class Municipality(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    governorate = models.CharField(max_length=64, db_index=True)
    annual_budget_tnd = models.DecimalField(max_digits=14, decimal_places=2)
    contract_address = models.CharField(
        max_length=42, blank=True, validators=[eth_address_validator])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "municipalities"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(annual_budget_tnd__gt=0),
                name="municipality_budget_positive"),
        ]

    def __str__(self):
        return f"{self.name} ({self.governorate})"


# ===============================================================
# 3. PROPOSITION CITOYENNE
# ===============================================================
class Proposal(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Soumise"
        CLUSTERED = "CLUSTERED", "Regroupée (dédupliquée)"
        VOTING = "VOTING", "En vote"
        FUNDED = "FUNDED", "Financée"
        REJECTED = "REJECTED", "Rejetée"

    class Category(models.TextChoices):
        ROAD = "ROAD", "Route"
        SCHOOL = "SCHOOL", "École"
        LIGHTING = "LIGHTING", "Éclairage public"
        WASTE = "WASTE", "Collecte des déchets"
        OTHER = "OTHER", "Autre"

    municipality = models.ForeignKey(
        Municipality, on_delete=models.CASCADE, related_name="proposals")
    # PROTECT : on garde la trace d'une proposition même si on veut supprimer l'utilisateur
    author = models.ForeignKey(
        StakeholderUser, on_delete=models.PROTECT, related_name="proposals")
    text_original = models.TextField()
    language = models.CharField(max_length=8, default="ar-TN")
    category = models.CharField(
        max_length=16, choices=Category.choices, default=Category.OTHER)
    estimated_cost_tnd = models.DecimalField(
        max_digits=12, decimal_places=2, default=0)
    cluster_id = models.CharField(max_length=36, blank=True, db_index=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["municipality", "status", "-created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(estimated_cost_tnd__gte=0),
                name="proposal_cost_non_negative"),
        ]

    def __str__(self):
        return f"Proposal #{self.pk} [{self.status}]"


# ===============================================================
# 4. VOTE (quadratic voting : coût = votes_count ** 2)
# ===============================================================
class Vote(models.Model):
    voter = models.ForeignKey(
        StakeholderUser, on_delete=models.PROTECT, related_name="votes")
    proposal = models.ForeignKey(
        Proposal, on_delete=models.CASCADE, related_name="votes")
    votes_count = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def credit_cost(self) -> int:
        return self.votes_count ** 2

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["voter", "proposal"], name="one_vote_row_per_voter_proposal"),
            models.CheckConstraint(
                condition=models.Q(votes_count__gte=1)
                & models.Q(votes_count__lte=MAX_VOTES_PER_PROPOSAL),
                name="vote_between_1_and_10"),
        ]

    def __str__(self):
        return f"{self.voter_id} -> {self.proposal_id} x{self.votes_count}"


# ===============================================================
# 5. CHANTIER (équivalent de ResourceNodePlot)
# ===============================================================
class PublicWorksProject(models.Model):
    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planifié"
        IN_PROGRESS = "IN_PROGRESS", "En cours"
        STALLED = "STALLED", "Bloqué"
        COMPLETED = "COMPLETED", "Terminé"

    municipality = models.ForeignKey(
        Municipality, on_delete=models.CASCADE, related_name="projects")
    proposal = models.OneToOneField(
        Proposal, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="project")
    project_code = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=160)
    total_budget_tnd = models.DecimalField(max_digits=12, decimal_places=2)
    latitude = models.FloatField()
    longitude = models.FloatField()
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PLANNED)
    contractor_name = models.CharField(max_length=120, blank=True)

    class Meta:
        indexes = [models.Index(fields=["municipality", "status"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(total_budget_tnd__gt=0),
                name="project_budget_positive"),
            models.CheckConstraint(
                condition=models.Q(latitude__range=(-90, 90))
                & models.Q(longitude__range=(-180, 180)),
                name="project_gps_valid"),
        ]

    def __str__(self):
        return f"{self.project_code} - {self.title}"


# ===============================================================
# 6. TRANCHE BUDGÉTAIRE (déblocage par jalons)
# ===============================================================
class BudgetTranche(models.Model):
    project = models.ForeignKey(
        PublicWorksProject, on_delete=models.CASCADE, related_name="tranches")
    order = models.PositiveSmallIntegerField()
    amount_tnd = models.DecimalField(max_digits=12, decimal_places=2)
    required_progress_pct = models.FloatField()
    is_released = models.BooleanField(default=False)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "order"], name="unique_tranche_order"),
            models.CheckConstraint(
                condition=models.Q(amount_tnd__gt=0),
                name="tranche_amount_positive"),
            models.CheckConstraint(
                condition=models.Q(required_progress_pct__range=(0, 100)),
                name="tranche_progress_0_100"),
        ]

    def __str__(self):
        return f"{self.project_id} tranche {self.order}"


# ===============================================================
# 7. TÉLÉMÉTRIE (équivalent de TelemetryReading)
# ===============================================================
class ProgressReading(models.Model):
    class MetricType(models.TextChoices):
        PROGRESS = "PROGRESS", "Avancement du chantier (%)"
        SPEND = "SPEND", "Dépense cumulée (TND)"
        VOTE_VELOCITY = "VOTE_VEL", "Votes par heure (détection sybil)"

    class Protocol(models.TextChoices):
        GRPC = "gRPC", "gRPC"
        REST = "REST", "REST"
        GRAPHQL = "GraphQL", "GraphQL"

    project = models.ForeignKey(
        PublicWorksProject, on_delete=models.CASCADE, related_name="readings")
    timestamp = models.DateTimeField(db_index=True)
    metric_type = models.CharField(max_length=16, choices=MetricType.choices)
    value = models.FloatField()
    photo_hash = models.CharField(max_length=64, blank=True)   # SHA-256 de la photo
    ingestion_protocol = models.CharField(
        max_length=16, choices=Protocol.choices, default=Protocol.GRPC)

    class Meta:
        indexes = [models.Index(fields=["project", "metric_type", "-timestamp"])]

    def __str__(self):
        return f"{self.project_id} {self.metric_type}={self.value}"


# ===============================================================
# 8. ANOMALIE (équivalent de AnomalyAndForecastEvent)
# ===============================================================
class AnomalyEvent(models.Model):
    class Severity(models.TextChoices):
        LOW = "LOW", "Faible"
        MEDIUM = "MEDIUM", "Moyenne"
        CRITICAL = "CRITICAL", "Critique (retard / vote sybil)"

    class AnomalyType(models.TextChoices):
        PROGRESS_LAG = "PROGRESS_LAG", "Retard d'avancement vs tranche payée"
        SYBIL_VOTES = "SYBIL_VOTES", "Schéma de votes sybil"
        SPEND_OVERRUN = "SPEND_OVERRUN", "Dépassement de budget"

    project = models.ForeignKey(
        PublicWorksProject, on_delete=models.CASCADE, related_name="anomalies")
    detected_at = models.DateTimeField(auto_now_add=True)
    anomaly_type = models.CharField(max_length=64, choices=AnomalyType.choices)
    severity = models.CharField(max_length=16, choices=Severity.choices)
    isolation_forest_score = models.FloatField()
    forecasted_delay_days = models.FloatField(default=0.0)

    class Meta:
        indexes = [models.Index(fields=["project", "-detected_at"])]

    def __str__(self):
        return f"{self.anomaly_type} [{self.severity}]"


# ===============================================================
# 9. EXÉCUTION DE L'AGENT IA (identique au template du prof)
# ===============================================================
class AgentLoopExecution(models.Model):
    thread_id = models.CharField(max_length=64, db_index=True)
    trigger_source = models.CharField(max_length=64)   # Darja_Voice, gRPC_Anomaly, Scheduled_Audit
    darja_transcript = models.TextField(blank=True)
    parsed_intent_json = models.JSONField(default=dict)
    mcp_tools_invoked = models.JSONField(default=list)
    skills_executed = models.JSONField(default=list)
    final_recommendation = models.TextField()
    confidence_score = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(confidence_score__range=(0, 1)),
                name="agent_confidence_0_1"),
        ]

    def __str__(self):
        return f"Agent {self.thread_id}"


# ===============================================================
# 10. REÇU BLOCKCHAIN / ZK (identique au template du prof)
# ===============================================================
class OnChainZKReceipt(models.Model):
    agent_execution = models.OneToOneField(
        AgentLoopExecution, on_delete=models.CASCADE, related_name="zk_receipt")
    zk_commitment_hash = models.CharField(max_length=66, unique=True)
    public_inputs_json = models.JSONField(default=dict)
    tx_hash = models.CharField(max_length=66, unique=True)
    block_number = models.PositiveIntegerField()
    network_name = models.CharField(max_length=32, default="Foundry-Anvil-Local")
    is_verified_on_chain = models.BooleanField(default=True)

    def __str__(self):
        return f"Receipt {self.tx_hash[:10]}..."
# Create your models here.

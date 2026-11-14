from django.contrib.auth.models import AbstractUser
from django.db import models


class StakeholderUser(AbstractUser):
    class Role(models.TextChoices):
        CITIZEN = "CITIZEN", "Citoyen / Habitant de la commune"
        MUNICIPAL_AUDITOR = "MUNICIPAL_AUDITOR", "Auditeur municipal"
        NATIONAL_ADMIN = "NATIONAL_ADMIN", "Admin ministère / gouvernorat"
        AGENT_SERVICE = "AGENT_SERVICE", "Compte de service Agent IA / MCP"

    role = models.CharField(max_length=24, choices=Role.choices, default=Role.CITIZEN)
    governorate = models.CharField(max_length=64, db_index=True, default="Kasserine")
    wallet_address = models.CharField(max_length=42, blank=True, null=True)
    preferred_dialect = models.CharField(max_length=16, default="ar-TN")

# Create your models here.

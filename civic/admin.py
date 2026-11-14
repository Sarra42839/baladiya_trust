from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    StakeholderUser, Municipality, Proposal, Vote, PublicWorksProject,
    BudgetTranche, ProgressReading, AnomalyEvent, AgentLoopExecution,
    OnChainZKReceipt,
)


@admin.register(StakeholderUser)
class StakeholderUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Baladiya-Trust", {"fields": (
            "role", "governorate", "wallet_address",
            "preferred_dialect", "voice_credits")}),
    )
    list_display = ("username", "role", "governorate", "is_active")
    list_filter = ("role", "governorate")


@admin.register(Municipality)
class MunicipalityAdmin(admin.ModelAdmin):
    list_display = ("name", "governorate", "annual_budget_tnd")
    list_filter = ("governorate",)


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = ("id", "municipality", "category", "status", "created_at")
    list_filter = ("status", "category", "municipality")


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("voter", "proposal", "votes_count", "created_at")


@admin.register(PublicWorksProject)
class PublicWorksProjectAdmin(admin.ModelAdmin):
    list_display = ("project_code", "title", "municipality", "status")
    list_filter = ("status", "municipality")


@admin.register(BudgetTranche)
class BudgetTrancheAdmin(admin.ModelAdmin):
    list_display = ("project", "order", "amount_tnd",
                    "required_progress_pct", "is_released")


@admin.register(ProgressReading)
class ProgressReadingAdmin(admin.ModelAdmin):
    list_display = ("project", "metric_type", "value", "timestamp")
    list_filter = ("metric_type",)


@admin.register(AnomalyEvent)
class AnomalyEventAdmin(admin.ModelAdmin):
    list_display = ("project", "anomaly_type", "severity", "detected_at")
    list_filter = ("severity",)


@admin.register(AgentLoopExecution)
class AgentLoopExecutionAdmin(admin.ModelAdmin):
    list_display = ("thread_id", "trigger_source",
                    "confidence_score", "created_at")


@admin.register(OnChainZKReceipt)
class OnChainZKReceiptAdmin(admin.ModelAdmin):
    list_display = ("tx_hash", "network_name",
                    "block_number", "is_verified_on_chain")
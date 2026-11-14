from decimal import Decimal

from django.db.models import Sum
from rest_framework import serializers

from .models import (
    MAX_VOTES_PER_PROPOSAL, AgentLoopExecution, AnomalyEvent, BudgetTranche,
    Municipality, OnChainZKReceipt, ProgressReading, Proposal,
    PublicWorksProject, Vote,
)

MIN_MONEY = Decimal("0.01")


class MunicipalitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Municipality
        fields = "__all__"
        extra_kwargs = {"annual_budget_tnd": {"min_value": MIN_MONEY}}


class ProposalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Proposal
        fields = "__all__"
        read_only_fields = ["author", "status", "cluster_id",
                            "estimated_cost_tnd", "created_at"]

    def validate_text_original(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("Proposition trop courte (10 caractères minimum).")
        return value


class VoteSerializer(serializers.ModelSerializer):
    credit_cost = serializers.IntegerField(read_only=True)

    class Meta:
        model = Vote
        fields = ["id", "proposal", "votes_count", "credit_cost", "created_at"]
        read_only_fields = ["id", "proposal", "created_at"]

    def validate_votes_count(self, value):
        if not 1 <= value <= MAX_VOTES_PER_PROPOSAL:
            raise serializers.ValidationError(
                f"Entre 1 et {MAX_VOTES_PER_PROPOSAL} votes par proposition.")
        return value


class PublicWorksProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = PublicWorksProject
        fields = "__all__"
        extra_kwargs = {
            "total_budget_tnd": {"min_value": MIN_MONEY},
            "latitude": {"min_value": -90, "max_value": 90},
            "longitude": {"min_value": -180, "max_value": 180},
        }


class BudgetTrancheSerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetTranche
        fields = "__all__"
        extra_kwargs = {
            "amount_tnd": {"min_value": MIN_MONEY},
            "required_progress_pct": {"min_value": 0, "max_value": 100},
        }

    def validate(self, attrs):
        """La somme des tranches ne peut pas dépasser le budget du projet."""
        project = attrs.get("project") or self.instance.project
        amount = attrs.get("amount_tnd", getattr(self.instance, "amount_tnd", Decimal("0")))
        others = (project.tranches
                  .exclude(pk=self.instance.pk if self.instance else None)
                  .aggregate(s=Sum("amount_tnd"))["s"] or Decimal("0"))
        if others + amount > project.total_budget_tnd:
            raise serializers.ValidationError(
                "La somme des tranches dépasse le budget total du projet.")
        return attrs


class ProgressReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgressReading
        fields = "__all__"


class AnomalyEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnomalyEvent
        fields = "__all__"


class OnChainZKReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = OnChainZKReceipt
        fields = "__all__"


class DarjaIntentSerializer(serializers.Serializer):
    text = serializers.CharField(min_length=3, max_length=2000)
    language = serializers.CharField(max_length=8, default="ar-TN")
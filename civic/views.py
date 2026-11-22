import uuid

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AgentLoopExecution, AnomalyEvent, BudgetTranche, Municipality,
    OnChainZKReceipt, ProgressReading, Proposal, PublicWorksProject, Vote,
)
from .permissions import (
    IsAgentOrAdmin, IsCitizen, IsNationalAdmin, IsStaffRole, ReadOnlyOrStaff,
)
from .serializers import (
    AnomalyEventSerializer, BudgetTrancheSerializer, DarjaIntentSerializer,
    MunicipalitySerializer, OnChainZKReceiptSerializer, ProgressReadingSerializer,
    ProposalSerializer, PublicWorksProjectSerializer, VoteSerializer,
)

User = get_user_model()


class MunicipalityViewSet(viewsets.ModelViewSet):
    queryset = Municipality.objects.order_by("name")
    serializer_class = MunicipalitySerializer
    filterset_fields = ["governorate"]
    search_fields = ["name"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsNationalAdmin()]


class ProposalViewSet(viewsets.ModelViewSet):
    queryset = Proposal.objects.select_related("municipality", "author").order_by("-created_at")
    serializer_class = ProposalSerializer
    filterset_fields = ["municipality", "status", "category"]
    search_fields = ["text_original"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "create"):
            return [IsAuthenticated()]
        if self.action == "vote":
            return [IsCitizen()]
        return [IsStaffRole()]          # modifier / supprimer : staff seulement

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=True, methods=["post"])
    def vote(self, request, pk=None):
        """Quadratic voting : n votes coûtent n² crédits, plafonnés par voice_credits."""
        proposal = self.get_object()
        if proposal.status in (Proposal.Status.FUNDED, Proposal.Status.REJECTED):
            return Response({"detail": "Cette proposition n'accepte plus de votes."},
                            status=status.HTTP_400_BAD_REQUEST)

        ser = VoteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        n = ser.validated_data["votes_count"]

        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            spent = sum(v.votes_count ** 2
                        for v in Vote.objects.filter(voter=user).exclude(proposal=proposal))
            if spent + n ** 2 > user.voice_credits:
                return Response(
                    {"detail": f"Crédits insuffisants : {spent} déjà dépensés + {n ** 2} "
                               f"demandés > {user.voice_credits} disponibles."},
                    status=status.HTTP_400_BAD_REQUEST)
            vote, created = Vote.objects.update_or_create(
                voter=user, proposal=proposal, defaults={"votes_count": n})

        return Response(VoteSerializer(vote).data,
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class PublicWorksProjectViewSet(viewsets.ModelViewSet):
    queryset = PublicWorksProject.objects.select_related("municipality").order_by("project_code")
    serializer_class = PublicWorksProjectSerializer
    filterset_fields = ["municipality", "status"]
    search_fields = ["project_code", "title"]
    permission_classes = [ReadOnlyOrStaff]


class BudgetTrancheViewSet(viewsets.ModelViewSet):
    queryset = BudgetTranche.objects.order_by("project", "order")
    serializer_class = BudgetTrancheSerializer
    filterset_fields = ["project", "is_released"]
    permission_classes = [ReadOnlyOrStaff]


class ProgressReadingViewSet(viewsets.ModelViewSet):
    queryset = ProgressReading.objects.order_by("-timestamp")
    serializer_class = ProgressReadingSerializer
    filterset_fields = ["project", "metric_type"]
    ordering_fields = ["timestamp", "value"]
    permission_classes = [ReadOnlyOrStaff]
    def perform_create(self, serializer):
        serializer.save(ingestion_protocol=ProgressReading.Protocol.REST)


class AnomalyEventViewSet(viewsets.ModelViewSet):
    queryset = AnomalyEvent.objects.order_by("-detected_at")
    serializer_class = AnomalyEventSerializer
    filterset_fields = ["project", "severity", "anomaly_type"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAgentOrAdmin()]


class ZKReceiptViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    """Lecture pour tout connecté ; création réservée à l'agent et à l'admin."""
    queryset = OnChainZKReceipt.objects.order_by("-id")
    serializer_class = OnChainZKReceiptSerializer
    filterset_fields = ["network_name", "is_verified_on_chain"]

    def get_permissions(self):
        if self.action == "create":
            return [IsAgentOrAdmin()]
        return [IsAuthenticated()]


class DarjaIntentView(APIView):
    """POST /api/v1/darja-intent/ : point d'entrée de l'agent (branché en Week 3)."""

    def post(self, request):
        ser = DarjaIntentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        execution = AgentLoopExecution.objects.create(
            thread_id=f"baladiya-{uuid.uuid4().hex[:12]}",
            trigger_source="Darja_Text",
            darja_transcript=ser.validated_data["text"],
            parsed_intent_json={"language": ser.validated_data["language"]},
            final_recommendation="PENDING",
            confidence_score=0.0,
        )
        return Response({"thread_id": execution.thread_id, "status": "QUEUED"},
                        status=status.HTTP_202_ACCEPTED)

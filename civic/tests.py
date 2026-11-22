from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken
from .models import AgentLoopExecution, ProgressReading
from .models import BudgetTranche, Municipality, Proposal, PublicWorksProject
from .models import StakeholderUser as User

PWD = "Passw0rd!!2026"


def make_user(username, role=User.Role.CITIZEN, **kw):
    return User.objects.create_user(username=username, password=PWD, role=role, **kw)


def make_municipality():
    return Municipality.objects.create(
        name="Kasserine Nord", governorate="Kasserine", annual_budget_tnd=Decimal("2500000"))


def make_project(muni, code="RD-001"):
    return PublicWorksProject.objects.create(
        municipality=muni, project_code=code, title="Route",
        total_budget_tnd=Decimal("180000"), latitude=35.17, longitude=8.83)


class ModelConstraintTests(TestCase):
    """Les contraintes sont garanties par la base de données, pas seulement par l'API."""

    def test_budget_zero_is_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Municipality.objects.create(
                    name="X", governorate="Kasserine", annual_budget_tnd=Decimal("0"))

    def test_invalid_wallet_is_rejected(self):
        user = User(username="w", wallet_address="abc")
        with self.assertRaises(ValidationError) as ctx:
            user.full_clean(exclude=["password"])
        self.assertIn("wallet_address", ctx.exception.message_dict)

    def test_valid_wallet_is_accepted(self):
        user = User(username="w", wallet_address="0x70997970C51812dc3A010C7d01b50e0d17dc79C8")
        user.full_clean(exclude=["password"])      # ne doit lever aucune exception

    def test_duplicate_tranche_order_is_rejected(self):
        project = make_project(make_municipality())
        BudgetTranche.objects.create(project=project, order=1,
                                     amount_tnd=Decimal("1000"), required_progress_pct=40)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                BudgetTranche.objects.create(project=project, order=1,
                                             amount_tnd=Decimal("1000"), required_progress_pct=50)

    def test_tranche_progress_above_100_is_rejected(self):
        project = make_project(make_municipality())
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                BudgetTranche.objects.create(project=project, order=1,
                                             amount_tnd=Decimal("1000"), required_progress_pct=150)


class AuthAndPermissionTests(APITestCase):
    def test_register_login_and_token_claims(self):
        r = self.client.post("/api/auth/register/", {
            "username": "ali", "password": PWD, "governorate": "Gafsa"}, format="json")
        self.assertEqual(r.status_code, 201)
        r = self.client.post("/api/auth/login/", {"username": "ali", "password": PWD}, format="json")
        self.assertEqual(r.status_code, 200)
        token = AccessToken(r.data["access"])
        self.assertEqual(token["role"], "CITIZEN")
        self.assertEqual(token["governorate"], "Gafsa")
        self.assertIn("wallet_address", token.payload)

    def test_register_cannot_choose_role(self):
        self.client.post("/api/auth/register/", {
            "username": "evil", "password": PWD, "role": "NATIONAL_ADMIN"}, format="json")
        self.assertEqual(User.objects.get(username="evil").role, "CITIZEN")

    def test_no_token_gives_401(self):
        self.assertEqual(self.client.get("/api/v1/municipalities/").status_code, 401)

    def test_citizen_cannot_create_municipality(self):
        self.client.force_authenticate(make_user("c"))
        r = self.client.post("/api/v1/municipalities/", {
            "name": "T", "governorate": "Gafsa", "annual_budget_tnd": "1000"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_admin_can_create_municipality(self):
        self.client.force_authenticate(make_user("a", User.Role.NATIONAL_ADMIN))
        r = self.client.post("/api/v1/municipalities/", {
            "name": "T", "governorate": "Gafsa", "annual_budget_tnd": "1000"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_budget_zero_gives_400_not_500(self):
        self.client.force_authenticate(make_user("a", User.Role.NATIONAL_ADMIN))
        r = self.client.post("/api/v1/municipalities/", {
            "name": "T", "governorate": "Gafsa", "annual_budget_tnd": "0"}, format="json")
        self.assertEqual(r.status_code, 400)


class QuadraticVotingTests(APITestCase):
    def setUp(self):
        self.muni = make_municipality()
        self.voter = make_user("voter")          # 100 crédits par défaut
        self.p1 = Proposal.objects.create(
            municipality=self.muni, author=self.voter, text_original="Réparer la route principale")
        self.p2 = Proposal.objects.create(
            municipality=self.muni, author=self.voter, text_original="Installer un éclairage public")
        self.client.force_authenticate(self.voter)

    def test_vote_cost_is_quadratic(self):
        r = self.client.post(f"/api/v1/proposals/{self.p1.pk}/vote/", {"votes_count": 3}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["credit_cost"], 9)

    def test_credit_budget_is_enforced(self):
        r1 = self.client.post(f"/api/v1/proposals/{self.p1.pk}/vote/", {"votes_count": 10}, format="json")
        self.assertEqual(r1.status_code, 201)          # coûte 100 crédits
        r2 = self.client.post(f"/api/v1/proposals/{self.p2.pk}/vote/", {"votes_count": 1}, format="json")
        self.assertEqual(r2.status_code, 400)          # plus de crédits

    def test_votes_above_max_are_rejected(self):
        r = self.client.post(f"/api/v1/proposals/{self.p1.pk}/vote/", {"votes_count": 11}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_auditor_cannot_vote(self):
        self.client.force_authenticate(make_user("aud", User.Role.MUNICIPAL_AUDITOR))
        r = self.client.post(f"/api/v1/proposals/{self.p1.pk}/vote/", {"votes_count": 1}, format="json")
        self.assertEqual(r.status_code, 403)
class RestIngestionTests(APITestCase):
    def test_rest_reading_is_labelled_rest(self):
        project = make_project(make_municipality())
        self.client.force_authenticate(make_user("aud", User.Role.MUNICIPAL_AUDITOR))
        r = self.client.post("/api/v1/telemetry/", {
            "project": project.pk, "timestamp": "2026-11-01T10:00:00Z",
            "metric_type": "PROGRESS", "value": 12.5}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(ProgressReading.objects.get().ingestion_protocol, "REST")


class ZKReceiptApiTests(APITestCase):
    def setUp(self):
        execution = AgentLoopExecution.objects.create(
            thread_id="t-1", trigger_source="gRPC_Anomaly",
            final_recommendation="ok", confidence_score=0.9)
        self.payload = {
            "agent_execution": execution.pk,
            "zk_commitment_hash": "0x" + "a" * 64,
            "tx_hash": "0x" + "b" * 64,
            "block_number": 5,
        }

    def test_citizen_cannot_post_receipt(self):
        self.client.force_authenticate(make_user("c"))
        r = self.client.post("/api/v1/zk-receipts/", self.payload, format="json")
        self.assertEqual(r.status_code, 403)

    def test_agent_can_post_receipt(self):
        self.client.force_authenticate(make_user("ag", User.Role.AGENT_SERVICE))
        r = self.client.post("/api/v1/zk-receipts/", self.payload, format="json")
        self.assertEqual(r.status_code, 201)
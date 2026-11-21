from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from civic.models import (
    AgentLoopExecution, AnomalyEvent, BudgetTranche, Municipality,
    OnChainZKReceipt, Proposal, PublicWorksProject,
)

User = get_user_model()
DEMO_PASSWORD = "Demo#Baladiya2026"   # mot de passe de démonstration 

# Adresses de test fournies par défaut par Foundry Anvil
USERS = [
    ("demo_citizen", User.Role.CITIZEN, "0x70997970C51812dc3A010C7d01b50e0d17dc79C8"),
    ("demo_auditor", User.Role.MUNICIPAL_AUDITOR, "0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC"),
    ("demo_admin", User.Role.NATIONAL_ADMIN, "0x90F79bf6EB2c4f870365E785982E1f101E93b906"),
    ("demo_agent", User.Role.AGENT_SERVICE, "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"),
]

# (commune, gouvernorat, budget, [(code, titre, budget, lat, lon, [(ordre, montant, % requis)])])
DATA = [
    ("Kasserine Nord", "Kasserine", "2500000", [
        ("RD-001", "Réfection route école", "180000", 35.17, 8.83,
         [(1, "72000", 40), (2, "108000", 100)]),
        ("SCH-002", "Rénovation école primaire", "320000", 35.20, 8.80,
         [(1, "128000", 40), (2, "192000", 100)]),
    ]),
    ("Sidi Bouzid Centre", "Sidi Bouzid", "1800000", [
        ("LGT-003", "Éclairage public avenue centrale", "95000", 35.04, 9.49,
         [(1, "38000", 40), (2, "57000", 100)]),
    ]),
]


class Command(BaseCommand):
    help = "Crée les comptes et données de démonstration (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        users = {}
        for username, role, wallet in USERS:
            u, _ = User.objects.get_or_create(username=username)
            u.role, u.wallet_address = role, wallet
            u.is_staff = u.is_superuser = (role == User.Role.NATIONAL_ADMIN)
            u.set_password(DEMO_PASSWORD)
            u.save()
            users[role] = u

        for name, gov, budget, projects in DATA:
            muni, _ = Municipality.objects.get_or_create(
                name=name,
                defaults={"governorate": gov, "annual_budget_tnd": Decimal(budget)})
            for code, title, pbudget, lat, lon, tranches in projects:
                project, _ = PublicWorksProject.objects.update_or_create(
                    project_code=code,
                    defaults={
                        "municipality": muni,
                        "title": title,
                        "total_budget_tnd": Decimal(pbudget),
                        "latitude": lat,
                        "longitude": lon,
                        "status": PublicWorksProject.Status.IN_PROGRESS,
                    })
                for order, amount, pct in tranches:
                    BudgetTranche.objects.update_or_create(
                        project=project, order=order,
                        defaults={"amount_tnd": Decimal(amount),
                                  "required_progress_pct": pct})
            if not Proposal.objects.filter(municipality=muni).exists():
                Proposal.objects.create(
                    municipality=muni,
                    author=users[User.Role.CITIZEN],
                    text_original="Il faut réparer la route principale devant l'école.",
                    category=Proposal.Category.ROAD,
                    status=Proposal.Status.VOTING)

        # Traces d'agent de démonstration 
        rd = PublicWorksProject.objects.get(project_code="RD-001")
        if not AnomalyEvent.objects.filter(project=rd).exists():
            AnomalyEvent.objects.create(
                project=rd, anomaly_type="PROGRESS_LAG", severity="CRITICAL",
                isolation_forest_score=-0.42, forecasted_delay_days=12)
            AnomalyEvent.objects.create(
                project=rd, anomaly_type="SPEND_OVERRUN", severity="MEDIUM",
                isolation_forest_score=-0.18, forecasted_delay_days=3)
        execution, _ = AgentLoopExecution.objects.get_or_create(
            thread_id="demo-rd001-001",
            defaults={
                "project": rd,
                "trigger_source": "gRPC_Anomaly",
                "final_recommendation": "Retenir la tranche 2 jusqu'à 40 % d'avancement.",
                "confidence_score": 0.87,
                "skills_executed": ["TelemetryAnomalySkill", "ZKContractSettlementSkill"],
                "mcp_tools_invoked": ["get_budget_envelope"],
            })
        OnChainZKReceipt.objects.get_or_create(
            agent_execution=execution,
            defaults={
                "zk_commitment_hash": "0x" + "a" * 64,
                "tx_hash": "0x" + "b" * 64,
                "block_number": 1,
                "network_name": "Demo-Seed-NotOnChain",
                "is_verified_on_chain": False,
            })

        self.stdout.write(self.style.SUCCESS(
            f"Démo prête. Comptes : demo_citizen / demo_auditor / demo_admin / "
            f"demo_agent  (mot de passe : {DEMO_PASSWORD})"))
        
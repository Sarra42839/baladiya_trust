from asgiref.sync import sync_to_async
from strawberry.dataloader import DataLoader

from .models import (
    AgentLoopExecution, AnomalyEvent, BudgetTranche,
    OnChainZKReceipt, PublicWorksProject,
)


async def load_projects_by_municipality(municipality_ids):
    def query():
        buckets = {mid: [] for mid in municipality_ids}
        for p in PublicWorksProject.objects.filter(
                municipality_id__in=municipality_ids).order_by("project_code"):
            buckets[p.municipality_id].append(p)
        return [buckets[mid] for mid in municipality_ids]      # même ordre que les clés
    return await sync_to_async(query)()


async def load_anomalies_by_project(project_ids):
    def query():
        buckets = {pid: [] for pid in project_ids}
        for a in AnomalyEvent.objects.filter(
                project_id__in=project_ids).order_by("-detected_at"):
            if len(buckets[a.project_id]) < 10:                 # les 10 dernières
                buckets[a.project_id].append(a)
        return [buckets[pid] for pid in project_ids]
    return await sync_to_async(query)()


async def load_tranches_by_project(project_ids):
    def query():
        buckets = {pid: [] for pid in project_ids}
        for t in BudgetTranche.objects.filter(
                project_id__in=project_ids).order_by("order"):
            buckets[t.project_id].append(t)
        return [buckets[pid] for pid in project_ids]
    return await sync_to_async(query)()


async def load_executions_by_project(project_ids):
    def query():
        buckets = {pid: [] for pid in project_ids}
        for e in AgentLoopExecution.objects.filter(
                project_id__in=project_ids).order_by("-created_at"):
            if len(buckets[e.project_id]) < 10:                 # les 10 dernières
                buckets[e.project_id].append(e)
        return [buckets[pid] for pid in project_ids]
    return await sync_to_async(query)()


async def load_receipt_by_execution(execution_ids):
    def query():
        by_exec = {r.agent_execution_id: r for r in
                   OnChainZKReceipt.objects.filter(agent_execution_id__in=execution_ids)}
        return [by_exec.get(eid) for eid in execution_ids]      # None si pas de reçu
    return await sync_to_async(query)()


def make_loaders():
    """Nouveaux loaders à chaque requête HTTP : pas de cache partagé entre utilisateurs."""
    return {
        "projects": DataLoader(load_fn=load_projects_by_municipality),
        "anomalies": DataLoader(load_fn=load_anomalies_by_project),
        "tranches": DataLoader(load_fn=load_tranches_by_project),
        "executions": DataLoader(load_fn=load_executions_by_project),
        "receipts": DataLoader(load_fn=load_receipt_by_execution),
    }
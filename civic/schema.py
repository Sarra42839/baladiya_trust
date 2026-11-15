import uuid
from decimal import Decimal
from typing import List, Optional

import strawberry
from asgiref.sync import sync_to_async
from strawberry.types import Info

from . import models


def require_auth(info: Info):
    if not info.context.get("claims"):
        raise PermissionError("Authentification requise : header Authorization: Bearer <JWT>.")


@strawberry.type
class AnomalyType:
    id: int
    anomaly_type: str
    severity: str
    isolation_forest_score: float
    forecasted_delay_days: float


@strawberry.type
class TrancheType:
    id: int
    order: int
    amount_tnd: Decimal
    required_progress_pct: float
    is_released: bool


@strawberry.type
class ProjectType:
    id: int
    project_code: str
    title: str
    status: str
    total_budget_tnd: Decimal
    latitude: float
    longitude: float

    @strawberry.field
    async def anomalies(self, info: Info) -> List[AnomalyType]:
        return await info.context["loaders"]["anomalies"].load(self.id)

    @strawberry.field
    async def tranches(self, info: Info) -> List[TrancheType]:
        return await info.context["loaders"]["tranches"].load(self.id)


@strawberry.type
class MunicipalityType:
    id: uuid.UUID
    name: str
    governorate: str
    annual_budget_tnd: Decimal

    @strawberry.field
    async def projects(self, info: Info) -> List[ProjectType]:
        return await info.context["loaders"]["projects"].load(self.id)


@strawberry.type
class ZKReceiptType:
    id: int
    tx_hash: str
    zk_commitment_hash: str
    block_number: int
    network_name: str
    is_verified_on_chain: bool


@strawberry.type
class Query:
    @strawberry.field
    async def municipalities(
        self, info: Info, governorate: Optional[str] = None
    ) -> List[MunicipalityType]:
        require_auth(info)
        qs = models.Municipality.objects.order_by("name")
        if governorate:
            qs = qs.filter(governorate=governorate)
        return await sync_to_async(list)(qs)

    @strawberry.field
    async def projects(
        self, info: Info, status: Optional[str] = None
    ) -> List[ProjectType]:
        require_auth(info)
        qs = models.PublicWorksProject.objects.order_by("project_code")
        if status:
            qs = qs.filter(status=status)
        return await sync_to_async(list)(qs)

    @strawberry.field
    async def zk_receipts(self, info: Info) -> List[ZKReceiptType]:
        require_auth(info)
        return await sync_to_async(list)(
            models.OnChainZKReceipt.objects.order_by("-id")[:50])


schema = strawberry.Schema(query=Query)
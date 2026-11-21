import json

from django.test import TestCase
from rest_framework_simplejwt.tokens import AccessToken

from .models import AgentLoopExecution, AnomalyEvent, OnChainZKReceipt
from .tests import make_municipality, make_project, make_user

QUERY = """
{ municipalities { name projects { projectCode
    anomalies { severity }
    tranches { order }
    agentExecutions { threadId zkReceipt { blockNumber } } } } }
"""


class GraphQLTests(TestCase):
    def setUp(self):
        self.project = make_project(make_municipality())
        AnomalyEvent.objects.create(
            project=self.project, anomaly_type="PROGRESS_LAG", severity="CRITICAL",
            isolation_forest_score=-0.4)
        execution = AgentLoopExecution.objects.create(
            project=self.project, thread_id="t-1", trigger_source="gRPC_Anomaly",
            final_recommendation="ok", confidence_score=0.9)
        OnChainZKReceipt.objects.create(
            agent_execution=execution, zk_commitment_hash="0x" + "a" * 64,
            tx_hash="0x" + "b" * 64, block_number=7)
        self.user = make_user("gql")

    async def post(self, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return await self.async_client.post(
            "/graphql/", data=json.dumps({"query": QUERY}),
            content_type="application/json", headers=headers)

    async def test_requires_authentication(self):
        r = await self.post()
        self.assertIn("errors", r.json())

    async def test_nested_query_reaches_the_receipt(self):
        token = str(AccessToken.for_user(self.user))
        r = await self.post(token)
        project = r.json()["data"]["municipalities"][0]["projects"][0]
        self.assertEqual(project["projectCode"], "RD-001")
        self.assertEqual(project["anomalies"][0]["severity"], "CRITICAL")
        execution = project["agentExecutions"][0]
        self.assertEqual(execution["zkReceipt"]["blockNumber"], 7)
import hashlib
import hmac
import os
import sys
from concurrent import futures
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))     # pour importer config et civic
sys.path.insert(0, str(HERE))            # pour importer les stubs générés
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

import grpc
from django.db import close_old_connections
from django.utils.dateparse import parse_datetime

import tunisovereign_pb2 as pb
import tunisovereign_pb2_grpc as pb_grpc
from civic.models import ProgressReading, PublicWorksProject

SECRET = os.environ["GRPC_HMAC_SECRET"].encode()
VALID_METRICS = set(ProgressReading.MetricType.values)
BATCH_SIZE = 100


def valid_signature(p) -> bool:
    msg = f"{p.project_code}|{p.metric_type}|{p.value}|{p.iso_timestamp}".encode()
    expected = hmac.new(SECRET, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, p.signature_hmac)


class TelemetryService(pb_grpc.TelemetryIngestServiceServicer):
    def StreamTelemetry(self, request_iterator, context):
        projects, batch, accepted = {}, [], 0
        try:
            for p in request_iterator:
                if not valid_signature(p) or p.metric_type not in VALID_METRICS:
                    continue                               # paquet falsifié ou invalide : ignoré
                if p.project_code not in projects:
                    projects[p.project_code] = PublicWorksProject.objects.filter(
                        project_code=p.project_code).first()
                project = projects[p.project_code]
                ts = parse_datetime(p.iso_timestamp)
                if project is None or ts is None:
                    continue
                batch.append(ProgressReading(
                    project=project, metric_type=p.metric_type, value=p.value,
                    timestamp=ts, ingestion_protocol=ProgressReading.Protocol.GRPC))
                accepted += 1
                if len(batch) >= BATCH_SIZE:
                    ProgressReading.objects.bulk_create(batch)
                    batch.clear()
            if batch:
                ProgressReading.objects.bulk_create(batch)
        finally:
            close_old_connections()
        # Week 2 : le collègue ML appellera ici IsolationForest et renverra
        # anomaly_triggered / agent_thread_id.
        return pb.IngestAck(accepted_count=accepted, anomaly_triggered=False, agent_thread_id="")

    def TriggerUrgentAudit(self, request, context):
        # Week 3 : sera relié à l'agent LangGraph
        return pb.AuditResponse(status="QUEUED", tx_hash="")


def serve(port: int = 50051):
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    pb_grpc.add_TelemetryIngestServiceServicer_to_server(TelemetryService(), server)
    server.add_insecure_port(f"[::]:{port}")
    server.start()
    print(f"gRPC server listening on :{port}")
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
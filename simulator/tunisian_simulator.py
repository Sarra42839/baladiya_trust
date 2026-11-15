import argparse
import hashlib
import hmac
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "grpc_service"))
load_dotenv(ROOT / ".env")

import grpc
import tunisovereign_pb2 as pb  # type: ignore
import tunisovereign_pb2_grpc as pb_grpc  # type: ignore

START = datetime(2026, 11, 1, tzinfo=timezone.utc)
STALL_HOURS = (120, 240)       # le 1er projet n'avance plus
SYBIL_HOURS = (300, 306)       # le dernier projet reçoit une rafale de faux votes


def sign(secret, code, metric, value, iso):
    return hmac.new(secret, f"{code}|{metric}|{value}|{iso}".encode(), hashlib.sha256).hexdigest()


def generate(codes, hours, seed, inject):
    rng = random.Random(seed)                     # même graine = mêmes données
    progress = {c: 0.0 for c in codes}
    for h in range(hours):
        ts = START + timedelta(hours=h)
        working = 7 <= ts.hour <= 17 and ts.weekday() != 6     # pas de travail le dimanche
        for code in codes:
            gain = rng.uniform(0.05, 0.15) if working else 0.0
            if inject and code == codes[0] and STALL_HOURS[0] <= h <= STALL_HOURS[1]:
                gain = 0.0                                       # ANOMALIE : chantier à l'arrêt
            progress[code] = min(100.0, progress[code] + gain)
            yield code, "PROGRESS", round(min(100.0, max(0.0, progress[code] + rng.gauss(0, 0.05))), 3), ts

            votes = max(0.0, rng.gauss(4 if 18 <= ts.hour <= 22 else 1, 1))
            if inject and code == codes[-1] and SYBIL_HOURS[0] <= h <= SYBIL_HOURS[1]:
                votes += 80                                      # ANOMALIE : faux comptes
            yield code, "VOTE_VEL", round(votes, 2), ts


def write_ground_truth(codes, hours, inject, path):
    truth = []
    if inject:
        if hours > STALL_HOURS[0]:
            truth.append({"project_code": codes[0], "metric_type": "PROGRESS",
                          "anomaly_type": "PROGRESS_LAG",
                          "start": (START + timedelta(hours=STALL_HOURS[0])).isoformat(),
                          "end": (START + timedelta(hours=min(hours, STALL_HOURS[1]))).isoformat()})
        if hours > SYBIL_HOURS[0]:
            truth.append({"project_code": codes[-1], "metric_type": "VOTE_VEL",
                          "anomaly_type": "SYBIL_VOTES",
                          "start": (START + timedelta(hours=SYBIL_HOURS[0])).isoformat(),
                          "end": (START + timedelta(hours=min(hours, SYBIL_HOURS[1]))).isoformat()})
    Path(path).write_text(json.dumps(truth, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--projects", nargs="+", required=True)
    ap.add_argument("--hours", type=int, default=336)          # 14 jours
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--inject", action="store_true")
    ap.add_argument("--host", default="localhost:50051")
    args = ap.parse_args()

    secret = os.environ.get("GRPC_HMAC_SECRET", "").encode()
    if not secret:
        raise SystemExit("GRPC_HMAC_SECRET manquant dans .env")

    def packets():
        for code, metric, value, ts in generate(args.projects, args.hours, args.seed, args.inject):
            iso = ts.isoformat()
            yield pb.TelemetryPacket(project_code=code, metric_type=metric, value=value,
                                     iso_timestamp=iso,
                                     signature_hmac=sign(secret, code, metric, value, iso))

    write_ground_truth(args.projects, args.hours, args.inject,
                       Path(__file__).parent / "ground_truth.json")
    with grpc.insecure_channel(args.host) as channel:
        ack = pb_grpc.TelemetryIngestServiceStub(channel).StreamTelemetry(packets())
    print(f"accepted={ack.accepted_count} anomaly_triggered={ack.anomaly_triggered}")


if __name__ == "__main__":
    main()
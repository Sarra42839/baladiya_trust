import argparse
import hashlib
import hmac
import json
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "grpc_service"))
load_dotenv(ROOT / ".env")

import grpc
import tunisovereign_pb2 as pb  # type: ignore
import tunisovereign_pb2_grpc as pb_grpc  # type: ignore

DEFAULT_START = "2026-11-01"
STALL_HOURS = (120, 240)       # le 1er projet n'avance plus
SYBIL_HOURS = (300, 306)       # le dernier projet reçoit une rafale de faux votes

# Saisons : mois -> (libellé, dernière heure de travail, rendement du chantier, facteur de vote)
# Novembre et les autres mois : comportement de base (rendement 1.0, 7 h à 17 h).
SEASONS = {
    1: ("hiver pluvieux", 17, 0.70, 1.0),
    2: ("hiver pluvieux", 17, 0.70, 1.0),
    6: ("été chaud", 17, 0.90, 1.3),
    7: ("séance unique (canicule)", 12, 0.90, 1.3),
    8: ("séance unique (canicule)", 12, 0.90, 1.3),
    12: ("hiver pluvieux", 17, 0.70, 1.0),
}
DEFAULT_SEASON = ("saison tempérée", 17, 1.0, 1.0)


def season(ts):
    return SEASONS.get(ts.month, DEFAULT_SEASON)


def is_working(ts):
    _, last_hour, _, _ = season(ts)
    return 7 <= ts.hour <= last_hour and ts.weekday() != 6      # pas de travail le dimanche


def sign(secret, code, metric, value, iso):
    return hmac.new(secret, f"{code}|{metric}|{value}|{iso}".encode(), hashlib.sha256).hexdigest()


def generate(codes, hours, seed, inject, start):
    rng = random.Random(seed)                     # même graine = mêmes données
    progress = {c: 0.0 for c in codes}
    for h in range(hours):
        ts = start + timedelta(hours=h)
        _, _, productivity, vote_boost = season(ts)
        working = is_working(ts)
        for code in codes:
            gain = rng.uniform(0.05, 0.15) * productivity if working else 0.0
            if inject and code == codes[0] and STALL_HOURS[0] <= h <= STALL_HOURS[1]:
                gain = 0.0                                       # ANOMALIE : chantier à l'arrêt
            progress[code] = min(100.0, progress[code] + gain)
            yield code, "PROGRESS", round(min(100.0, max(0.0, progress[code] + rng.gauss(0, 0.05))), 3), ts

            base = 4 if 18 <= ts.hour <= 22 else 1
            votes = max(0.0, rng.gauss(base * vote_boost, 1))
            if inject and code == codes[-1] and SYBIL_HOURS[0] <= h <= SYBIL_HOURS[1]:
                votes += 80                                      # ANOMALIE : faux comptes
            yield code, "VOTE_VEL", round(votes, 2), ts


def write_ground_truth(codes, hours, inject, start, path):
    truth = []
    if inject:
        if hours > STALL_HOURS[0]:
            truth.append({"project_code": codes[0], "metric_type": "PROGRESS",
                          "anomaly_type": "PROGRESS_LAG",
                          "start": (start + timedelta(hours=STALL_HOURS[0])).isoformat(),
                          "end": (start + timedelta(hours=min(hours, STALL_HOURS[1]))).isoformat()})
        if hours > SYBIL_HOURS[0]:
            truth.append({"project_code": codes[-1], "metric_type": "VOTE_VEL",
                          "anomaly_type": "SYBIL_VOTES",
                          "start": (start + timedelta(hours=SYBIL_HOURS[0])).isoformat(),
                          "end": (start + timedelta(hours=min(hours, SYBIL_HOURS[1]))).isoformat()})
    Path(path).write_text(json.dumps(truth, indent=2), encoding="utf-8")


def dry_run(args, hours, start):
    """Affiche l'avancement moyen par heure UTC, sans envoyer de données (démo des saisons)."""
    code = args.projects[0]
    increments, previous = defaultdict(list), None
    for _, metric, value, ts in generate([code], hours, args.seed, False, start):
        if metric != "PROGRESS":
            continue
        if previous is not None:
            increments[ts.hour].append(value - previous)
        previous = value
    label = season(start)[0]
    print(f"Simulation à blanc : {code}, début {start.date()} ({label}), {hours} h")
    for hour in range(24):
        values = increments.get(hour, [])
        mean = sum(values) / len(values) if values else 0.0
        print(f"  {hour:02d}h UTC  avancement moyen {mean:+.3f} %")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--projects", nargs="+", required=True)
    ap.add_argument("--hours", type=int, default=336)          # 14 jours
    ap.add_argument("--days", type=int, default=None, help="remplace --hours (jours x 24)")
    ap.add_argument("--start", default=DEFAULT_START, help="date de début AAAA-MM-JJ")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--inject", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="affiche un résumé sans envoyer")
    ap.add_argument("--host", default="localhost:50051")
    args = ap.parse_args()

    start = datetime.strptime(args.start, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    hours = args.days * 24 if args.days else args.hours
    if hours < 1:
        raise SystemExit("La durée doit être d'au moins 1 heure.")

    if args.dry_run:
        dry_run(args, hours, start)
        return

    secret = os.environ.get("GRPC_HMAC_SECRET", "").encode()
    if not secret:
        raise SystemExit("GRPC_HMAC_SECRET manquant dans .env")

    def packets():
        for code, metric, value, ts in generate(args.projects, hours, args.seed, args.inject, start):
            iso = ts.isoformat()
            yield pb.TelemetryPacket(project_code=code, metric_type=metric, value=value,
                                     iso_timestamp=iso,
                                     signature_hmac=sign(secret, code, metric, value, iso))

    write_ground_truth(args.projects, hours, args.inject, start,
                       Path(__file__).parent / "ground_truth.json")
    with grpc.insecure_channel(args.host) as channel:
        ack = pb_grpc.TelemetryIngestServiceStub(channel).StreamTelemetry(packets())
    print(f"accepted={ack.accepted_count} anomaly_triggered={ack.anomaly_triggered}")


if __name__ == "__main__":
    main()
"""Local blind comparisons. No API, external uploads or raw scripts in metrics."""

import argparse
import hashlib
import json
import random
from pathlib import Path
from statistics import median


def prepare(cases, folder, seed):
    ids = [c["story"] for c in cases]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Usá un registro por historia independiente.")
    folder.mkdir(exist_ok=False, parents=True)
    rng = random.Random(seed)
    key = {}
    for reader in ("uno", "dos"):
        deck = []
        for case in cases:
            sid = case["story"]
            order = ["control", "candidate"]
            rng.shuffle(order)
            key.setdefault(sid, {})[reader] = order
            deck.append(
                {
                    "story": sid,
                    "brief": case["brief"],
                    "original": case["original"],
                    "A": case[order[0]]["text"],
                    "B": case[order[1]]["text"],
                    "vote": "",
                    "reason": "",
                }
            )
        rng.shuffle(deck)
        (folder / (reader + ".json")).write_text(json.dumps(deck, ensure_ascii=False, indent=2))
    frozen = json.dumps(cases, sort_keys=True).encode()
    (folder / "private.json").write_text(
        json.dumps(
            {"cases": cases, "seed": seed, "order": key, "sha256": hashlib.sha256(frozen).hexdigest()},
            ensure_ascii=False,
            indent=2,
        )
    )


def report(folder):
    private = json.loads((folder / "private.json").read_text())
    cases = private["cases"]
    if hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest() != private["sha256"]:
        raise ValueError("Cambió el material congelado")
    votes = {c["story"]: [] for c in cases}
    for reader in ("uno", "dos"):
        deck = json.loads((folder / (reader + ".json")).read_text())
        if sorted(r["story"] for r in deck) != sorted(votes):
            raise ValueError("Faltan historias o hay duplicados.")
        for row in deck:
            sid = row["story"]
            order = private["order"][sid][reader]
            case = next(c for c in cases if c["story"] == sid)
            if (
                [row["A"], row["B"]] != [case[x]["text"] for x in order]
                or row["original"] != case["original"]
                or row["brief"] != case["brief"]
            ):
                raise ValueError("Las páginas se modificaron.")
            vote = row["vote"]
            if vote not in ("A", "B", "original", "empate", "ninguna") or not row["reason"].strip():
                raise ValueError("Falta voto o motivo")
            votes[sid].append(order["AB".index(vote)] if vote in ("A", "B") else vote)
    wins = sum(v == ["candidate", "candidate"] for v in votes.values())
    summary = {
        "stories": len(cases),
        "wins": wins,
        "disagreements": sum(v[0] != v[1] for v in votes.values()),
    }
    for variant in ("control", "candidate"):
        rows = [c[variant] for c in cases]
        cost = sum(r["usd"] for r in rows)
        accepted = sum(bool(r["approved"]) for r in rows)
        times = [r["minutes"] for r in rows if r["approved"]]
        summary[variant] = {
            "cost": cost,
            "cost_per_approved": cost / accepted if accepted else None,
            "approved": accepted,
            "median_minutes": median(times) if times else None,
            "critical": sum(bool(r["critical"]) for r in rows),
        }
    a, b = summary["control"], summary["candidate"]
    summary["pilot_pass"] = bool(
        len(cases) >= 24
        and wins / len(cases) >= 0.6
        and not b["critical"]
        and b["approved"] >= a["approved"]
        and a["approved"]
        and b["median_minutes"] <= a["median_minutes"]
    )
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--prepare", type=Path)
    cli.add_argument("--seed", type=int, default=39)
    args = cli.parse_args()
    if args.prepare:
        prepare(json.loads(args.prepare.read_text()), args.folder, args.seed)
    else:
        print(json.dumps(report(args.folder), indent=2))

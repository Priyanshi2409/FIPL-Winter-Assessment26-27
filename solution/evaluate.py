"""Metrics exactly as defined in validation/VALIDATION.md, plus a per-ticket error report."""
import json
import math
from pathlib import Path

from . import config, pipeline

REPORT_FILE = "eval_report.md"


def f1(pred: list[bool], gold: list[bool]) -> float:
    tp = sum(p and g for p, g in zip(pred, gold))
    fp = sum(p and not g for p, g in zip(pred, gold))
    fn = sum(g and not p for p, g in zip(pred, gold))
    if tp + fp == 0:
        return 1.0 if tp + fn == 0 else 0.0
    if 2 * tp + fp + fn == 0:
        return 1.0
    return 2 * tp / (2 * tp + fp + fn)


def compute(preds: list[dict], items: list[dict]) -> dict:
    golds = [it["gold"] for it in items]
    n = len(golds)
    solv = sum(p["solvable_by_ai"]["value"] == g["solvable_by_ai"] for p, g in zip(preds, golds)) / n
    clar = f1([not p["clarity"]["is_clear"] for p in preds], [not g["is_clear"] for g in golds])
    tech = f1([p["requires_technical_team"] for p in preds], [g["requires_technical_team"] for g in golds])
    with_src = [(p, g) for p, g in zip(preds, golds) if g.get("relevant_source_ids")]
    hit = (sum(any(c["id"] in g["relevant_source_ids"] for c in p["citations"]) for p, g in with_src) / len(with_src)
           if with_src else 0.0)
    cost = sum(p["telemetry"]["cost_usd"] for p in preds) / n
    return {"solvability_accuracy": round(solv, 4), "clarity_f1": round(clar, 4),
            "technical_routing_f1": round(tech, 4), "citation_hit_rate": round(hit, 4),
            "avg_cost_usd_per_ticket": round(cost, 4)}


def run(gold_path: str):
    items = json.loads(Path(gold_path).read_text(encoding="utf-8"))
    preds = [pipeline.analyse(it["input"]) for it in items]
    metrics = {"schema_version": "1.0", "candidate_name": config.CANDIDATE_NAME,
               "dataset": Path(gold_path).name, "n_tickets": len(items), "metrics": compute(preds, items)}
    write_report(preds, items, metrics)
    return metrics, preds


def write_report(preds, items, metrics):
    lat = sorted(p["telemetry"]["latency_ms"] for p in preds)
    p95 = lat[max(0, math.ceil(0.95 * len(lat)) - 1)]
    under = sum(x <= 15000 for x in lat) / len(lat)
    mod_acc = sum(p["classification"]["module"] == it["gold"]["module"] for p, it in zip(preds, items)) / len(items)
    lines = ["# Evaluation report (auto-generated)", "",
             f"Model: {preds[0]['telemetry']['model']}", "",
             "| metric | value |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in metrics["metrics"].items()]
    lines += [f"| module_accuracy (extra) | {mod_acc:.4f} |", f"| latency p95 ms | {p95:.0f} |",
              f"| share of tickets under 15 s | {under:.2%} |",
              f"| total input tokens | {sum(p['telemetry']['input_tokens'] for p in preds)} |",
              f"| total output tokens | {sum(p['telemetry']['output_tokens'] for p in preds)} |", "",
              "## Tickets with at least one mistake", ""]
    for p, it in zip(preds, items):
        g = it["gold"]
        errs = []
        if p["solvable_by_ai"]["value"] != g["solvable_by_ai"]:
            errs.append(f"solvable pred={p['solvable_by_ai']['value']} gold={g['solvable_by_ai']}")
        if p["clarity"]["is_clear"] != g["is_clear"]:
            errs.append(f"is_clear pred={p['clarity']['is_clear']} gold={g['is_clear']}")
        if p["requires_technical_team"] != g["requires_technical_team"]:
            errs.append(f"technical pred={p['requires_technical_team']} gold={g['requires_technical_team']}")
        if p["classification"]["module"] != g["module"]:
            errs.append(f"module pred={p['classification']['module']} gold={g['module']}")
        cited = [c["id"] for c in p["citations"]]
        if g["relevant_source_ids"] and not set(cited) & set(g["relevant_source_ids"]):
            errs.append(f"citations pred={cited} gold={g['relevant_source_ids']}")
        if errs:
            lines.append(f"- **{p['ticket_id']}** ({it['input']['subject']}): " + "; ".join(errs))
    Path(REPORT_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")

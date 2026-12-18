"""Command line: python -m solution {index|predict|evaluate|view} ..."""
import argparse
import json
import sys
from pathlib import Path

from . import access, config, evaluate as ev, pipeline
from .retrieval import build_index


def cmd_index(args):
    out = build_index(args.tickets)
    print(f"Index written to {out}")


def read_jsonl(path):
    items = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                items.append({"ticket_id": f"BAD-LINE-{n}", "_bad": True})
    return items


def cmd_predict(args):
    tickets = read_jsonl(args.input)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        for i, t in enumerate(tickets, 1):
            pred = (pipeline.failed_prediction(t, "invalid JSON line") if t.get("_bad") else pipeline.analyse(t))
            f.write(json.dumps(pred, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{i}/{len(tickets)}] {pred['ticket_id']} -> {pred['visibility']} "
                  f"({pred['telemetry']['latency_ms']:.0f} ms)", file=sys.stderr)
    print(f"Wrote {len(tickets)} predictions to {args.output}")


def cmd_evaluate(args):
    metrics, preds = ev.run(args.gold)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    pred_out = Path(args.predictions_out)
    pred_out.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in preds), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    print(f"Per-ticket predictions saved to {pred_out}; error report in {ev.REPORT_FILE}", file=sys.stderr)


def cmd_view(args):
    preds = {}
    for line in Path(args.predictions).read_text(encoding="utf-8").splitlines():
        if line.strip():
            p = json.loads(line)
            preds[p["ticket_id"]] = p
    if args.ticket_id not in preds:
        print(json.dumps({"error": f"ticket {args.ticket_id} not found"}))
        sys.exit(1)
    print(json.dumps(access.render_view(preds[args.ticket_id], args.role, args.user, args.assigned_to),
                     indent=2, ensure_ascii=False))


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m solution", description="AI support ticket assistant")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("index", help="build the search index")
    s.add_argument("--tickets", default=str(config.DATA_DIR / "tickets" / "past_tickets.json"))
    s.set_defaults(fn=cmd_index)

    s = sub.add_parser("predict", help="analyse a JSONL file of tickets")
    s.add_argument("--input", required=True)
    s.add_argument("--output", required=True)
    s.set_defaults(fn=cmd_predict)

    s = sub.add_parser("evaluate", help="compute the 5 metrics on a gold file")
    s.add_argument("--gold", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--predictions-out", default="eval_predictions.jsonl")
    s.set_defaults(fn=cmd_evaluate)

    s = sub.add_parser("view", help="show one ticket as a viewer would see it")
    s.add_argument("--predictions", required=True)
    s.add_argument("--ticket-id", required=True)
    s.add_argument("--role", required=True, choices=sorted(access.ROLES))
    s.add_argument("--user")
    s.add_argument("--assigned-to")
    s.set_defaults(fn=cmd_view)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()

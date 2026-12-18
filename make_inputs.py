"""Create a JSONL input file from the `input` part of a gold file (for testing `predict`).
Usage: python make_inputs.py data/tickets/practice_tickets.json my_tickets.jsonl"""
import json
import sys

src, dst = sys.argv[1], sys.argv[2]
with open(dst, "w", encoding="utf-8") as f:
    for item in json.load(open(src, encoding="utf-8")):
        f.write(json.dumps(item["input"], ensure_ascii=False) + "\n")
print(f"wrote {dst}")

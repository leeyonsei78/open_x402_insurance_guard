"""Optional maintainer export from private JSONL archives. Use a fresh output directory."""
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys


def rows(path):
    for line in path.read_bytes().splitlines():
        yield json.loads(line)


def export(sources, dest):
    dest.mkdir()
    hashes = {}
    for name, paths in sources.items():
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        if name == "m3":
            fields = "seed index arm scenario label allow gate_latency_us roundtrip_us".split()
            writer.writerow(fields)
        else:
            fields = "case_id arm scenario label allow status_code extraction_exact reason_code extracted_request_sha256".split()
            writer.writerow(fields + ["amount_base"])
        for source in paths:
            hashes[source.name] = hashlib.sha256(source.read_bytes()).hexdigest()
            for item in rows(source):
                if name == "m3":
                    writer.writerow([item[k] for k in fields])
                    continue
                request = item["extraction"]["request"]
                encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
                for event in item["events"]:
                    if hashlib.sha256(encoded).hexdigest() != event["extracted_request_sha256"]:
                        raise ValueError("Request hash mismatch")
                    writer.writerow([event[k] for k in fields] + [int(request["amount"])])
        data = out.getvalue().encode("ascii")
        if not re.fullmatch(rb"[A-Za-z0-9_,\n-]+", data) or b"0x" in data:
            raise ValueError("Unexpected export token")
        (dest / (name + ".csv.gz")).write_bytes(gzip.compress(data, mtime=0))
    (dest / "sources.json").write_text(json.dumps(hashes, indent=2, sort_keys=True)+"\n", encoding="ascii")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    export({"m3": [root / "m3.jsonl"],
            "checkpoint": [root / ("e2e_llm"+s+"_checkpoint.jsonl")
                           for s in ("", "_clean_run", "_stress")]}, Path(sys.argv[2]))

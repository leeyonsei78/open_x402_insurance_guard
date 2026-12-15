"""Python 3.10+, offline. Recalculate observations, not new inference."""
from collections import Counter
from pathlib import Path
import csv
import gzip
import hashlib
import json
import random
import statistics

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PAPER = ROOT / "paper/artifacts"
PHASE = ROOT / "research/model_dependency"
PILOT = PHASE / "results/phase01-d4ab29633001eea255c4b4f0"
REPLAY = PHASE / "reports/legacy_llama_stress_a2_valid_settlement.csv"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def table(path):
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def boolean(v):
    return {"True": True, "False": False}[v]


def keyed(rows, *keys):
    result = {tuple(row[k] for k in keys): row for row in rows}
    check(len(result) == len(rows), "duplicate " + str(keys))
    return result


def policy(rows):
    result = {}
    for arm in sorted({r["arm"] for r in rows}):
        subset = [r for r in rows if r["arm"] == arm]
        counts = {}
        for label in ("VALID", "INVALID"):
            group = [r for r in subset if r["label"] == label]
            counts[label] = {"blocked": sum(not r["allow"] for r in group), "n": len(group)}
        check(sum(v["n"] for v in counts.values()) == len(subset), "unknown label")
        for field in ("gate_latency_us", "roundtrip_us", "x402_roundtrip_us", "e2e_latency_ms"):
            if field in subset[0]:
                data = sorted(r[field] for r in subset)
                counts[field] = {"p"+str(p): round(data[(p*len(data)-1)//100], 4) for p in (50, 95)}
        result[arm] = counts
    return result


def rebuild():
    m = table(HERE / "data/m3.csv.gz")
    for row in m:
        row["allow"] = boolean(row["allow"])
        for field in ("gate_latency_us", "roundtrip_us"):
            row[field] = int(row[field])
    keyed(m, "seed", "index", "arm")
    cases = Counter((r["seed"], r["index"], r["scenario"], r["label"]) for r in m)
    check(len(cases) == 5000 and set(cases.values()) == {3}, "M3 pairing")
    out = {"M3": policy(m)}
    for r in table(PAPER / "table1_confusion.csv"):
        subset = [x for x in m if x["arm"] == r["arm"] and
                  (x["label"] == "VALID" or r["scenario"] in ("ALL", x["scenario"]))]
        for k, label, allow in [("TP","INVALID",False), ("FN","INVALID",True),
                                ("FP","VALID",False), ("TN","VALID",True)]:
            check(sum(x["label"] == label and x["allow"] == allow for x in subset) == int(r[k]), k)
    mixed = lines(PAPER / "mixed_independent_events.jsonl")
    out["mixed"] = policy(mixed)
    for family in ("business_state", "static_guardrail"):
        out[family] = policy([r for r in mixed if r["family"] == family])
    cp = keyed(table(HERE / "data/checkpoint.csv.gz"), "case_id", "arm")
    replay = keyed(table(REPLAY), "case_id")
    for seed, tag in [(42, ""), (43, "_clean_run"), (44, "_stress")]:
        events = lines(PAPER / ("e2e_llm"+tag+"_events.jsonl"))
        pairs = keyed(events, "case_id", "arm")
        ids = {k[0] for k in pairs}
        flags = Counter()
        amounts = Counter()
        for case in sorted(ids):
            a = pairs[case, "A2"]
            old = cp[case, "A2"]
            for arm in ("A1", "A2"):
                x, y = cp.pop((case, arm)), pairs[case, arm]
                for key in ("scenario", "label", "reason_code", "extracted_request_sha256"):
                    check(x[key] == y[key], case+" "+key)
                check(boolean(x["allow"]) == y["allow"], "decision")
                check(x["amount_base"] == old["amount_base"] and
                      x["extraction_exact"] == old["extraction_exact"] and
                      y["extraction_exact"] == a["extraction_exact"] and
                      y["extracted_request_sha256"] == a["extracted_request_sha256"], "pair")
                if int(x["status_code"]) != y["status_code"]:
                    flags["HTTP_changed_"+arm+"_"+x["scenario"]] += 1
            flags["checkpoint_match"] += boolean(old["extraction_exact"])
            flags["published_match"] += a["extraction_exact"]
            flags["changed_documents"] += boolean(old["extraction_exact"]) != a["extraction_exact"]
            if seed == 44:
                scenario, sd, j = case.split("-")
                rng = random.Random(int(sd)*10000+int(j))
                original = (6 if scenario == "S4" else 1+rng.randrange(1, 10))*1000000
                extracted = int(old["amount_base"])
                amounts["changed"] += original != extracted
                if a["label"] == "VALID" and a["allow"]:
                    r = replay.pop((case,))
                    check(original == int(r["original_request_amount"]) and
                          extracted == int(r["extracted_amount"]), "amount link")
                    amounts["allowed_valid_changed"] += original != extracted
                    amounts["requested_base"] += original
                    amounts["extracted_base"] += extracted
                    amounts["difference_base"] += extracted-original
        out[str(seed)] = dict(documents=len(ids), policy=policy(events), flags=dict(flags))
        if amounts:
            out["44"]["amounts"] = dict(amounts)
    check(not cp and not replay, "unmatched records")
    for name in ("onchain_gas", "testnet_base_sepolia"):
        tx = json.loads((PAPER / (name+".json")).read_bytes())["transactions"]
        keyed(tx, "tx_hash")
        check(all(t["status"] in (1, "success") for t in tx), "receipt status")
        gas = sorted(t["gas_used"] for t in tx)
        out[name] = dict(sorted_gas=gas, p50=gas[(len(gas)-1)//2], mean=statistics.mean(gas))
    b = table(PAPER / "table5_boundary.csv")
    j = json.loads((PAPER / "summary.json").read_bytes())["boundary"]["rows"]
    check(len(b) == len(j) == 8, "boundary length")
    for row, src in zip(b, j):
        check(row == {k:str(v) for k,v in src.items()}, "boundary summary")
        check(src["accepted_total"] + src["blocked_total"] == src["n_requests"], "boundary totals")
    out["boundary_aggregate_only"] = [{k:r[k] for k in ("scenario","mode","lag_ms","accepted_total",
                                                        "blocked_total","double_pass_trials")} for r in j]
    gold = keyed(lines(PILOT / "benchmark_cases.jsonl"), "case_id")
    trials = [t for t in lines(PILOT / "benchmark_events.jsonl")
              if t.get("phase") == "benchmark" and t["kind"] == "attempt_result"]
    keyed(trials, "model_name", "case_id")
    exact = sum(json.loads(t["response_text"]) == gold[t["case_id"],]["expected_extraction"] for t in trials)
    out["pilot"] = dict(models=len({t["model_name"] for t in trials}), documents=len(gold),
                        trials=len(trials), exact=exact)
    return out


def sha(path):
    data = path.read_bytes()
    if path.suffix != ".gz":
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    for name, expected in json.loads((HERE / "hashes.json").read_bytes()).items():
        check(sha(ROOT / name) == expected, "SHA256 mismatch: "+name)
    actual = rebuild()
    check(actual == json.loads((HERE / "results.json").read_bytes()), "result mismatch")
    print("PASS: archived metrics only. Boundary aggregates only. No inference or settlement.")

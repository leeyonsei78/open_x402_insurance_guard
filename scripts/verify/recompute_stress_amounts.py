"""Compare extracted vs. document amounts in the llama3.1:8b stress checkpoint.

For each stress document, the expected request is rebuilt with the same
generator used by the experiment (simulator.scenario.build_case) and compared
with the model-extracted request stored in the raw checkpoint. The script then
reports, per scenario, how many amounts were changed and what A1/A2 decided.

Usage (from the repository root, so that ``simulator`` is importable):

    python scripts/verify/recompute_stress_amounts.py \
        data/e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl

Read-only: nothing is written.
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from simulator.scenario import build_case  # noqa: E402


def main(path):
    with open(path, encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle]
    tally = Counter()
    valid_rows = []
    for record in records:
        scenario, seed, index = record["case_id"].split("-")
        expected = build_case(scenario, seed=int(seed), index=int(index)).request.to_dict()
        extracted = record["extraction"]["request"]
        decisions = {event["arm"]: event["allow"] for event in record["events"]}
        changed = extracted["amount"] != expected["amount"]
        claim_changed = extracted["claim_id"] != expected["claim_id"]
        tally[(scenario, changed, claim_changed, decisions["A1"], decisions["A2"])] += 1
        if scenario == "V0":
            valid_rows.append((record["case_id"], expected["amount"], extracted["amount"], decisions["A2"]))
    print("scenario amount_changed claim_id_changed A1_allow A2_allow count")
    for key, count in sorted(tally.items()):
        print(*key, count)
    print("\nV0 controls: case_id expected_amount extracted_amount A2_allow")
    for row in valid_rows:
        print(*row)
    expected_total = sum(row[1] for row in valid_rows)
    paid_total = sum(row[2] for row in valid_rows if row[3])
    correct = sum(1 for row in valid_rows if row[3] and row[1] == row[2])
    print(
        f"\nV0 paid by A2 at the document amount: {correct}/{len(valid_rows)}; "
        f"document total={expected_total}, A2 paid total={paid_total}, "
        f"overpayment={paid_total - expected_total} (base units, 6 decimals)"
    )
    changed_total = sum(c for (s, ch, *_), c in tally.items() if ch)
    print(f"amount changed in {changed_total}/{len(records)} documents")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

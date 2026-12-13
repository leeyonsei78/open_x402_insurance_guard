"""Offline evidence checks. Python 3.10+, standard library only. Never calls a model."""
from pathlib import Path
import hashlib, csv, json

ROOT = Path(__file__).resolve().parents[2]
def read(name):
    data = (ROOT / 'paper' / 'artifacts' / name).read_bytes().replace(b'\r\n', b'\n')
    print(hashlib.sha256(data).hexdigest(), name)
    return data.decode('utf-8-sig')

def check(ok, label):
    if not ok:
        raise ValueError(label)

rows = [json.loads(x) for x in read('e2e_llm_stress_events.jsonl').splitlines() if x.strip()]
pairs = {(r['arm'], r['case_id']): r for r in rows}
ids = {r['case_id'] for r in rows}
check(len(rows) == len(pairs) == 100 and len(ids) == 50, 'duplicates/count')
for key in ids:
    a, b = (pairs[arm, key] for arm in ('A1', 'A2'))
    for field in ('label', 'extracted_request_sha256', 'extraction_exact'):
        check(a[field] == b[field], (key, field))
a2 = [v for v in rows if v['arm'] == 'A2']
valid = [v for v in a2 if v['label'] == 'VALID']
check(len(valid) == 10 and all(v['allow'] is True and v['extraction_exact'] is False for v in valid), 'valid')
check(sum(v['label']=='INVALID' and v['allow'] is False for v in a2)==40, 'invalid')
check(sum(v['extraction_exact'] is False for v in a2)==44, 'mismatch')
m = json.loads(read('e2e_llm_stress_manifest.json'))['extraction_mutation_counts']
check(m['amount']==44 and sum(m.values())==44, 'mutation summary')
print('A2 allowed non-exact VALID IDs:', sorted(v['case_id'] for v in valid))
clean = list(csv.DictReader(read('e2e_llm_clean_run_metrics.csv').splitlines()))
c, = [r for r in clean if r['arm']=='A2' and r['scope']=='ALL']
check(int(c['n'])==220 and float(c['extraction_exact_rate'])==1, 'clean summary')
p = json.loads(read('mixed_independent_summary.json'))['pooled']
for arm, expected in [('A0',0), ('A1',0), ('A2',5000)]:
    t = p[arm]
    check((t['ALL']['valid_n'], t['ALL']['invalid_n'])==(1000,8000), arm)
    check(t['BUSINESS_INVALID']['TP']==expected, arm+' business')
    check(t['STATIC_INVALID']['TP']==(0 if arm=='A0' else 3000), arm+' static')
print('PASS: stress event pairs and summary consistency only. No settlement, direction or Phase 1 verification.')

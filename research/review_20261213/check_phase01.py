"""Independent offline check. Does not import the benchmark implementation."""
from pathlib import Path
from collections import Counter
import csv, hashlib, io, json, statistics, math

root = Path(__file__).resolve().parents[2]
md = root / 'research/model_dependency'
run = md / 'results/phase01-d4ab29633001eea255c4b4f0'
def read(p):
    b = p.read_bytes().replace(b'\r\n', b'\n')
    print(hashlib.sha256(b).hexdigest(), p.name)
    return b.decode('utf-8-sig')
def lines(p):
    return [json.loads(l) for l in read(p).splitlines() if l.strip()]
def table(p):
    return list(csv.DictReader(io.StringIO(read(p))))
def check(test, context):
    if not test:
        raise ValueError(context)

cases = lines(run / 'benchmark_cases.jsonl')
events = lines(run / 'benchmark_events.jsonl')
summary = table(run / 'benchmark_summary.csv')
gold = {c['case_id']:c['expected_extraction'] for c in cases}
models = {s['model'] for s in summary}
check(len(cases)==len(gold)==10 and len(models)==len(summary)==7, 'inventory')
for c in cases:
    check(hashlib.sha256(c['document'].encode()).hexdigest()==c['document_hash'], c['case_id'])
results = [e for e in events if e.get('phase')=='benchmark' and e['kind']=='attempt_result']
for kind in ('attempt_started','attempt_result'):
    group = [e for e in events if e.get('phase')=='benchmark' and e['kind']==kind]
    check(Counter((e['model_name'],e['case_id']) for e in group)==Counter((m,c) for m in models for c in gold), kind)
for e in results:
    y = json.loads(e['response_text'])
    check(e['attempt_index']==0 and e['success'] and y==gold[e['case_id']] and type(y['requested_amount']) is int, e['attempt_id'])
for s in summary:
    values = [e['total_latency'] for e in results if e['model_name']==s['model']]
    avg = statistics.mean(values)
    check(math.isclose(avg,float(s['total_latency_mean']),abs_tol=1e-6),s['model'])
    print(s['model'],len(values),round(avg,3))
old = lines(root/'paper/artifacts/e2e_llm_stress_events.jsonl')
valid = [e for e in old if e['arm']=='A2' and e['label']=='VALID']
rows = table(md/'reports/legacy_llama_stress_a2_valid_settlement.csv')
check(len(rows)==len(valid)==len({r['case_id'] for r in rows})==10, 'legacy N')
check({e['case_id'] for e in valid}=={r['case_id'] for r in rows}, 'legacy linkage')
check(all(e['allow'] and e['status_code']==200 and not e['extraction_exact'] for e in valid),'legacy events')
totals = Counter()
for r in rows:
    a,b,c,d = [int(r[k]) for k in ('original_request_amount','extracted_amount','settled_amount','amount_difference')]
    check(b==c and c-a==d and d>0,r['case_id'])
    totals.update(original=a,replay=c,delta=d)
print('PASS: saved outputs and replay CSV arithmetic only',dict(totals))

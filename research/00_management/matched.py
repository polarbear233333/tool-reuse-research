from pathlib import Path
import json,collections
p=Path(__file__).resolve().parents[2]/'pr_recovery_and_fusion_20261208/reports'
read=lambda n:json.loads((p/n).read_bytes())
f={(x['batch'],x['group'],x['task_id']):x for x in read('RESULTS.json')['runs'] if x['variant']=='F00'}
s=collections.Counter()
for r in read('METHODS_PR_CORRECTED.json')['rows']:
 if r['method']!='M3_base' or r['batch'] not in (8,9) or not r['group'].startswith('original_'):continue
 for x in r['runs']:
  y=f.pop((r['batch'],r['group'],x['task_id']))
  s[x['replaced'],x['old_resolved'],y['official_resolved']]+=1
assert not f and sum(s.values())==240
print(s)

from stats import *
import json,hashlib
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
audit=read(Path('rerun_review.json'))
base=rows('live.csv')
ids=set()
for r in base:
 d=Path(r['case'])/(r['arm']+r['rep'])
 assert sha(d/'events.json')==r['hash']
 ids.update(e['request_id'] for e in read(d/'events.json') if 'request_id' in e)
assert len(ids)==1175
extra=[]
for f in sorted(Path('reruns').glob('*/*/result.json')):
 d=f.parent;n=d.parent.name;key=n+'/'+d.name;c=read(d.parent/'freeze.json')
 assert (Path(n)/'freeze.json').read_bytes()==(d.parent/'freeze.json').read_bytes()
 assert read(d/'start.json')['state']==read(Path(n)/'check.json')['state']
 link=read(Path('reruns')/(n+d.name+'.link.json'))
 assert sha(Path(key)/'events.json')==link['hash']
 ev=read(d/'events.json')
 assert len(ev)==len((d/'calls').read_text().splitlines())
 for e in ev:
  if 'request_id' not in e:continue
  assert e['request_id'] not in ids
  ids.add(e['request_id'])
  u=e['usage']
  assert u['total_tokens']==u['prompt_tokens']+u['completion_tokens']
  assert 0<=u['prompt_cache_hit_tokens']<=u['prompt_tokens']
 z=read(f);t=z['total'];review=audit.get(key,{})
 assert t['tokens']==sum(e['usage']['total_tokens'] for e in ev)
 extra.append(dict(case=n,attempt=d.name,reason=link['reason'],status=z['status'],pr=review.get('pr','待审'),ok=review.get('ok','待审'),tokens=t['tokens'],api=t['attempts'],seconds=round(z['elapsed_s'],3),input=t['input_tokens'],output=t['output_tokens'],cached=t['cached'],sha=sha(d/'events.json')))
def tot(z,k):return sum(float(r[k]) for r in z)
def bill(z):return (.006*tot(z,'cached')+.3*(tot(z,'input')-tot(z,'cached'))+1.2*tot(z,'output'))/1e6
if extra:save('reruns.csv',extra)
s='# 协议补跑与全成本\n\n'+tab('账本|次数|Token|请求|分支累计秒|美元估计',[[k,len(z),f"{tot(z,'tokens'):,.0f}",int(tot(z,'api')),round(tot(z,'seconds'),1),f"{bill(z)/2:.3f}–{bill(z):.3f}"] for k,z in [('原跑',base),('补跑',extra),('合计',base+extra)]])
s+='\n'+tab('场景|分支|补跑原因|补跑审核|完成|Token|请求|秒',[[r[k] for k in ('case','attempt','reason','pr','ok','tokens','api','seconds')] for r in extra])
s+='\n仅直接采用和原运行器判 infra 的工具超时补一次。再次采用或失败均不再补。原跑结论不替换。分支秒为局部执行循环，不含排队与容器准备；工具超时计入墙钟。费用按 [DeepSeek 公开价](https://api-docs.deepseek.com/quick_start/pricing/) 全低谷与全高峰两端估算，每百万命中/未命中/输出 0.003/0.15/0.6 至 0.006/0.30/1.20 美元，并非实际扣款。\n'
Path('cost.md').write_text(s)
print(s[:360])
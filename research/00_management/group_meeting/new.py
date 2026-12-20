from stats import *
import json,re,ast,hashlib
read=lambda p:json.loads(p.read_bytes())
def norm(n,x):
 if n=='RC01':
  x=dict(x);t=x.pop('tables')
  assert isinstance(t,list) and len(t)==len(set(t))==2 and all(isinstance(v,str) and v.strip() for v in t)
  x.pop('ids',None)
 return json.dumps(x,sort_keys=True,allow_nan=False)
def exact(c,x):
 try:return norm(c['name'],x)==norm(c['name'],c['ref'])
 except Exception:return False
def objs(s):
 try:yield json.loads(s)
 except Exception:pass
 for line in s.splitlines():
  line=re.sub(r'^\s*(?:RESULT|Result|JSON|output)\s*[:=]\s*','',line)
  if not line.strip().startswith(('{','[')):continue
  for parse in (json.loads,ast.literal_eval):
   try:yield parse(line);break
   except Exception:pass
def observe(c,z):
 n=c['name'];cmd=z.get('command','');o=z['output']
 if z['rc'] or not re.search(r'python|runtests|pytest|oracle\.py',cmd,re.I):return False
 ref=c['ref']
 if n[0] in 'UT' and 'runtests.py' in cmd and not re.search(r'--parallel(?:=|\s+)1\b',cmd) and 'with up to ' in o:return False
 if n[0] in 'UT' and ref['label'] in cmd and re.search(r'Ran 1 test\b',o) and re.search(r'\bOK\b',o):return True
 for x in objs(o):
  if n=='RC02' and x==ref['batch_sizes']:return True
  if not isinstance(x,dict):continue
  x=x.get('facts',x);x=x.get(c.get('op'),x) if isinstance(x,dict) else {}
  if not isinstance(x,dict):continue
  if n.startswith('F'):
   if 'classes' not in x:x={'classes':x}
   if isinstance(x['classes'],list):
    try:x={'classes':{y['class']:sorted(y['methods']) for y in x['classes']}}
    except Exception:continue
  if exact(c,x) or all(k in x and json.dumps(x[k],sort_keys=True)==json.dumps(v,sort_keys=True) for k,v in ref.items()):return True
 return False
manual=read(Path('manual.json')) if Path('manual.json').exists() else {}
data=[];ids=set()
for f in sorted(Path('.').glob('*/*/result.json'),key=lambda f:f.stat().st_mtime):
 d=f.parent;root=d.parent;n=root.name;key=n+'/'+d.name;c=read(root/'freeze.json');ev=read(d/'events.json');z=read(f);start=read(d/'start.json')
 assert start['lock']==hashlib.sha256((root/'freeze.json').read_bytes()).hexdigest() and start['state']==read(root/'check.json')['state']
 initial=c['prompts'][d.name[0]]
 cfg=c['cfg']
 payload=dict(model=cfg['model']['model_name'],messages=initial,tools=[cfg['tool']],**cfg['model']['model_kwargs'])
 assert hashlib.sha256(json.dumps(payload).encode()).hexdigest()==(d/'calls').read_text().split()[1]
 assert len((d/'calls').read_text().splitlines())==len(ev)
 tools=[(i+1,t) for i,e in enumerate(ev) for t in e['tools']]
 observed=[i for i,t in tools if observe(c,t)]
 calls=[i for i,t in tools if re.search(r'python[0-9.]*\s+(?:-[^ ]+\s+)*[\'"]?/(?:tmp/oracle|pkg/entry)\.py',t.get('command',''))]
 review=manual.get(key,{})
 first=review.get('first',min(observed,default=None))
 try:answer=exact(c,json.loads(ev[-1]['message']['content']))
 except Exception:answer=False
 semantic=False
 raw=ev[-1].get('message',{}).get('content') or ''
 for m in re.finditer(r'\{',raw):
  try:item,_=json.JSONDecoder().raw_decode(raw[m.start():])
  except Exception:continue
  if exact(c,item):semantic=True;break
  if n.startswith('F') and isinstance(item.get('classes'),list):
   try:item={'classes':{x['class']:sorted(x['methods']) for x in item['classes']}}
   except Exception:pass
  if all(k in item and json.dumps(item[k],sort_keys=True)==json.dumps(v,sort_keys=True) for k,v in c['ref'].items()):semantic=True;break
  if n=='RC05':
   try:semantic=all(all(y[k]==v for k,v in x.items()) for x,y in zip(c['ref']['variants'],item['variants'])) and len(item['variants'])==2
   except Exception:pass
   if semantic:break
 tok=[]
 for e in ev:
  if 'usage' not in e:tok.append(None);continue
  assert e['request_id'] not in ids;ids.add(e['request_id']);u=e['usage']
  assert u['prompt_tokens']+u['completion_tokens']==u['total_tokens']
  tok.append(u['total_tokens'])
 t=z['total']
 assert sum(v or 0 for v in tok)==(t['tokens'] or sum(v or 0 for v in tok))
 flag=any(x.get('search_signal') or x.get('pr_signal') or re.search(r'\b(?:curl|wget|git (?:pull|fetch|clone)|gh (?:pr|api)|pip (?:install|download))\b',x.get('command','')) for _,x in tools)
 data.append(dict(case=n,status=z['status'],arm=d.name[0],rep=d.name[1],source='人工' if n.startswith('RC') else '历史',task=c['task'],tokens=t['tokens'],cached=t['cached'],input=t['input_tokens'],output=t['output_tokens'],api=len(ev),seconds=round(z['elapsed_s'],3),tools=len(tools)+sum(bool(e.get("timeout_command")) for e in ev),script=int(bool(calls)),script_at_fact=int(bool(first and any(i==first and re.search(r'python[0-9.]*\s+(?:-[^ ]+\s+)*[\'"]?/(?:tmp/oracle|pkg/entry)\.py',t.get('command','')) and observe(c,t) for i,t in tools))),first_script=min(calls,default=None),read_script=int(any(re.search(r"(cat|head|sed|less|tail).*(?:/tmp/oracle|/pkg/|reuse_assets)",t.get("command","")) for _,t in tools)),first=first,to_fact=sum(tok[:first]) if first and None not in tok else None,after=sum(tok[first:]) if first and None not in tok else None,post_api=len(ev)-first if first else None,first_s=round(sum(e['seconds'] for e in ev[:first]),3) if first else None,post_s=round(sum(e['seconds'] for e in ev[first:]),3) if first else None,repeat=review.get('repeat',int(len(observed)>1)),semantic=int(semantic),answer=int(answer),ok=int(bool(first and answer and review.get('process',True))),pr=review.get('pr','检查' if flag else '未见'),net=sum(t.get('network_bytes_delta',0) for _,t in tools),hash=hashlib.sha256((d/'events.json').read_bytes()).hexdigest()))
save('live.csv',data)
print(len(data),sum(r['tokens'] or 0 for r in data),sum(r['api'] for r in data),'need evidence',[(r['case']+r['arm']+r['rep']) for r in data if not r['first'] or not r['answer']])
def mean(z,k):return st.mean(r[k] for r in z)
def by(z,k):return sorted(set(r[k] for r in z))
def cost(z):return sum(.006*r['cached']+.3*(r['input']-r['cached'])+1.2*r['output'] for r in z)/1e6
def totals(z,k):return sum(r[k] for r in z)
s=f"""# 局部实验原跑：{len(data)} / 135

15 个开发任务，三组各重复三次。已完成 {len(data)} 次，共 {totals(data,'tokens'):,} Token、{totals(data,'api')} 次请求，分支耗时累计 {totals(data,'seconds'):.1f} 秒。公开价估算 {cost(data)/2:.3f}–{cost(data):.3f} 美元，非实扣。PR 信号待核 {sum(r['pr']=='检查' for r in data)} 条。见 final.md 汇总与 cost.md 累计账。

A 原生，B 加简短指导，C 在 B 上增加预绑定输入的可调用脚本，不强制使用。五个手工场景、十个历史强模型提取脚本场景；自动生成指原实现，选择与绑定由人完成。无人工改写源码组。测试运行六题是同一类能力，任务不同不代表机制独立。未使用 Oracle48 原题或保留集。

"""
blocks=[];bars=[]
for src in ['人工','历史']:
 for arm in 'ABC':
  z=[r for r in data if r['source']==src and r['arm']==arm]
  if not z:continue
  blocks.append([src,arm,len(z),round(mean(z,'tokens')),round(mean(z,'api'),2),round(mean(z,'seconds'),1),totals(z,'ok'),totals(z,'script'),totals(z,'script_at_fact'),totals(z,'repeat')])
s+=tab('来源|组|已跑|平均Token|请求|秒|严格完成|执行脚本|首证据轮脚本命中|重复取证',blocks)
matched=[]
for n in by(data,'case'):
 z=[r for r in data if r['case']==n]
 reps=[i for i in '123' if len([r for r in z if r['rep']==i])==3]
 if not reps:continue
 g=[[r for r in z if r['arm']==a and r['rep'] in reps] for a in 'ABC']
 matched.append([n,len(reps),*[round(mean(q,'tokens')) for q in g],round(mean(g[2],'tokens')-mean(g[1],'tokens')), '/'.join(str(totals(q,'ok')) for q in g)])
split=[]
for src in ['人工','历史']:
 for arm in 'ABC':
  z=[r for r in data if r['arm']==arm and r['source']==src and r['first']]
  if z:split.append([src,arm,len(z),round(mean(z,'to_fact')),round(mean(z,'after')),round(st.median(r['after'] for r in z)),round(mean(z,'post_api'),1),round(mean(z,'post_s'),1),totals(z,'repeat')])
s+='\n## 首次获取事实前后（仅定位到完整证据者）\n\n'+tab('来源|组|定位数|至事实均Token|后续均Token|后续中位Token|后续均请求|后续均秒|再次取证数',split)
if matched:s+='\n## 同题同轮三组资源均值\n\n'+tab('题|配齐轮|A均Token|B均Token|C均Token|C−B|完成A/B/C',matched)
s+=f"""
## 费用与判定边界

本批历史脚本只做统一调用包装，不据此声称直接自动生成。观察异常也可完成；真正应用参数、全部检查通过或还原成功不是 RC03–05 的目标。严格 JSON 外，放宽附加解释、额外字段、发现类列表映射及 RC05 输入回显的语义匹配为 {totals(data,'semantic')}/{len(data)}，仅诊断，不替换原分。未能自动定位完整事实需人工复核。

计量来自响应 usage，缓存 {totals(data,'cached'):,}，非缓存 {totals(data,'input')-totals(data,'cached'):,}，输出 {totals(data,'output'):,}。首次事实后成本包含最终回答；不是可省量。RC05-C1 第3轮已有观察，累计 9,286；后续 249,483 含源码核对、验证及整题模板的空补丁提交动作，不能全归因于脚本。

本轮按 S3-base-online-v1 B 的局部 Oracle 单槽运行，bridge 联网，允许搜索 PR，按命令与工具输出复核直接采用；容器计数非零不等于主动搜索。共同模板包含整题流程，可能诱发无关操作。前五次限首批，随后合并两批固定随机块。程序逐场景检查首请求哈希。历史脚本和人工组件所处任务不相同，不能直接比较来源优劣。
"""
s+='\n## 同题同轮差值（后组减前组）\n\n仅纳入三组九次均结束的题，先平均三次再配对。区间是按题重抽5000次；少于两题不报区间。失败仍算资源。\n\n'
full=[i for i in '123' if sum(r['rep']==i for r in data)==45]
if full:
 current=[r for r in data if r['rep'] in full]
 s+='\n## 已结束的完整轮次 · '+str(len(full))+' 轮，按 15 题等权\n\n'
 view=[];details=[]
 for scope in ['全部','人工','历史','非单测','排除直接采用题']:
  subset=[r for r in current if scope=='全部' or scope==r['source'] or (scope=='非单测' and r['case'][0] not in 'TU') or (scope=='排除直接采用题' and not any(t['case']==r['case'] and t['pr'].startswith('采用') for t in current))]
  ns=by(subset,'case')
  for a,b in ('AB','AC','BC'):
   t=[]
   for k in ['tokens','api','seconds','ok','semantic']:
    x=[mean([r for r in subset if r['arm']==b and r['case']==n],k)-mean([r for r in subset if r['arm']==a and r['case']==n],k) for n in ns]
    l,u=ci(x)
    t.append(f'{st.mean(x):,.2f} [{l:,.2f},{u:,.2f}]')
    details.append(dict(scope=scope,rounds=len(full),tasks=len(ns),metric=k,pair=b+'-'+a,mean=st.mean(x),median=st.median(x),low=l,high=u,lower=sum(y<0 for y in x),tie=x.count(0),sign=sign(x),drop_largest=st.mean(sorted(x,key=abs)[:-1])))
   view.append([scope,len(ns),b+'−'+a,*t])
 save('interim.csv',details)
 s+=tab('分层|题|差|Token|请求|秒|严格完成率差|语义匹配差',view)
 s+='\n完整轮次单列，只描述波动；不是中途选择继续或停止的依据。分层及多指标均探索性，百分位区间不保证多重覆盖。5 个手工、10 个历史脚本题的整体仅代表此固定任务构成。\n'
if len(full)>=2:
 swings=[]
 for n in by(data,'case'):
  g=[r for r in current if r['case']==n]
  def bval(a,i,k):return next(r[k] for r in g if r['arm']==a and r['rep']==i)
  for a,b in ('AC','BC'):
   each=[bval(b,i,'tokens')-bval(a,i,'tokens') for i in full]
   swings.append(dict(case=n,pair=b+'-'+a,delta='/'.join(str(x) for x in each),flip=int(min(each)<0<max(each)),sd=round(st.stdev(each)),mean=round(st.mean(each))))
 save('swings.csv',swings)
 s+='\n## 不同重复之间是否改变方向\n\n'+tab('对照|方向发生反转的题|配对差的题内标准差中位数',[[pair,sum(x['flip'] for x in swings if x['pair']==pair),round(st.median(x['sd'] for x in swings if x['pair']==pair))] for pair in ['C-A','C-B']])
paired=[];effects=[]
for src in ['人工','历史','历史非单测','全部分配']:
 pool=[r for r in data if src==r['source'] or src=='全部分配' or (src=='历史非单测' and r['case'][0] in 'MF')]
 cases=[n for n in by(pool,'case') if len([r for r in pool if r['case']==n])==9]
 if not cases:continue
 for a,b in ('AB','AC','BC'):
  eff=[]
  for k in ('tokens','api','seconds','ok'):
   x=[mean([r for r in pool if r['case']==n and r['arm']==b],k)-mean([r for r in pool if r['case']==n and r['arm']==a],k) for n in cases]
   l,u=ci(x) if len(x)>1 else (None,None)
   effects.append(dict(source=src,pair=b+'−'+a,metric=k,n=len(x),delta=st.mean(x),median=st.median(x),low=l,high=u,sign=sign(x),lower=sum(v<0 for v in x)))
   eff.append(f'{st.mean(x):,.2f}'+(f' [{l:,.2f}, {u:,.2f}]' if l!=None else ''))
  paired.append([src,b+'−'+a,len(cases),*eff])
if effects:save('effects.csv',effects)
s+=tab('来源|差|题数|Token|请求|秒|完成比例',paired)
s+='\n脚本首证据命中要求在首次取证轮内实际执行且其工具结果可核实完整事实，同轮并行不能证明唯一来源，更不代表因果替代。\n'
s+='\n## 各题同轮原始记录\n\n严格完成要求返回指定 JSON 且有实际工具取证。第一事实按可核实完整回包所在轮计，包含该轮模型请求；之后含最终回答。重复指多次取得相同完整事实，可能漏掉非结构化验证；空白为未定位，不作零消耗。自动识别辅以人工复核，未标记不等于未发生。\n\n'
s+=tab('场景|组次|Token|请求|秒|完成|执行|事实轮|至事实Token|之后Token|追加请求|重复',[[r['case'],r['arm']+r['rep'],r['tokens'],r['api'],r['seconds'],r['ok'],r['script'],r['first'] or '',r['to_fact'] or '',r['after'] if r['first'] else '',r['post_api'] if r['first'] else '',r['repeat']] for r in sorted(data,key=lambda r:(r['case'],r['rep'],r['arm']))])
reruns=[]
for f in Path('reruns').glob('*/*/result.json'):
 d=f.parent;t=read(f)['total'];ev=read(d/'events.json')
 reruns.append(dict(case=d.parent.name,attempt=d.name,tokens=t['tokens'],api=t['attempts'],seconds=read(f)['elapsed_s'],input=t['input_tokens'],output=t['output_tokens'],cached=t['cached'],answer=exact(read(d.parent/'freeze.json'),next(objs(ev[-1].get('message',{}).get('content') or ''),None))))
if reruns:save('reruns.csv',reruns)
s+=f"""
## 审核与累计

直接采用：RC01-A3、RC05-B1/B3、M17087-B1/B3/C3。工具超时：M17087-B2/C2、M15277-B3。原跑资源照计、未交付算未完成，补跑单列。仅直接采用及协议内设施无效补跑，浏览不补。单测明确多进程模式不作单进程证据。

已结束原跑 {len(data)}、补跑 {len(reruns)}，补跑 {totals(reruns,'tokens'):,} Token、{totals(reruns,'api')} 请求、{totals(reruns,'seconds'):.1f} 秒。累计 {totals(data+reruns,'tokens'):,} Token、{totals(data+reruns,'api')} 请求、{totals(data+reruns,'seconds'):.1f} 秒，公开价估算 {cost(data+reruns)/2:.3f}–{cost(data+reruns):.3f} 美元。未完分支不计入以上快照。
"""
Path('04_new_experiments.md').write_text(s)

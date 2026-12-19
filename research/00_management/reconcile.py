import csv,collections as co,json,re,os
from pathlib import Path as P
m=P(__file__).resolve().parent
os.chdir(m.parents[1])
a,b,d=[next(P('research').glob(x)) for x in ('01*/large_scale_study','02*/behavior_study','03*/experience_allocation')]
def rows(p):return csv.DictReader(open(p,encoding='utf-8-sig'))
def index(p):return {(x['source_id'],x['request']):x for x in rows(p)}
S={x['source_id']:x for x in rows(a/'runs.csv')}
L=index(a/'aligned.csv');V=index(b/'verified_calls.csv')
G=L.keys()-V.keys()
def save(name,z):
 with open(m/name,'w') as f:
  w=csv.DictWriter(f,list(z[0]));w.writeheader();w.writerows(z)
H=co.defaultdict(list)
for s,r in G:H[s].append(r)
fix={};stats=co.Counter()
for s,rs in H.items():
 ms=json.load(open(S[s]['relpath']))['messages']
 cmds={c['id']:(i,c['function']['arguments']) for i,x in enumerate(ms) for c in x.get('tool_calls') or []}
 for r in rs:
  hits=[(i,x) for i,x in enumerate(ms) if x['role']=='tool' and r in str(x.get('extra',{}).get('raw_output',''))]
  matches=[(i,x) for i,x in hits if L[s,r]['script'] in cmds.get(x.get('tool_call_id'),('', ''))[1]]
  i,x=(matches or hits or [('',{})])[0]
  j,cmd=cmds.get(x.get('tool_call_id'),('', ''))
  v=str(x.get('content'));kind='summary' if 'v06_tool_output_summary' in v else 'escaped' if r in v else 'cut' if 'too long' in v else 'other'
  y=L[s,r];verified=len(matches)==1 and j!='' and y['script'] in cmd
  stats[bool(y['turn']),kind,len(hits),verified]+=1
  fix[s,r]=dict(msg0=j if verified else '',obs0=i,visibility=kind,tokens=ms[j]['extra']['response']['usage']['total_tokens'] if verified else '')
print(stats)
ad={(x['source_id'],str(P(x['path']).resolve())):x for x in rows(d/'adaptations.csv')}
out=[]
for (s,r),x in sorted(L.items()):
 h=V.get((s,r),fix.get((s,r)));p=ad.get((s,x['artifact_path']),{})
 out.append(dict(source_id=s,request=r,script=x['script'],form=x['form'],parent=x['parent'],artifact=p.get('artifact',''),child=p.get('child',''),msg0=h['msg0'],obs0=h['obs0'],tokens=h['tokens'],visibility=h.get('visibility','mapped'),pattern=h.get('closest_pid',''),text_key=h.get('text_key','')))
libs={x['source_id']:x['lib'] for x in rows(b/'index.csv')}
man={x['relpath']:x['source_id'] for x in rows(d/'history.csv')}
rel={(x['source_id'],x['script'],x['pattern'],x['entry']):x['rules'] for x in rows(d/'relations.csv')}
for x in out:
 x['manifest_id']=man.get(libs.get(x['source_id']),'')
 x['rules']=rel.get((x['manifest_id'],x['script'],x['pattern'],x['parent']),'')
print('manifest rules',sum(bool(x['manifest_id']) for x in out),sum(bool(x['rules']) for x in out))
save('bridge_local.csv',out)
print('join',co.Counter((x['form'],bool(x['child']),x['msg0']!='') for x in out))
print('episodes versions requests',len(set((x['source_id'],x['script'],x['parent']) for x in out if x['form']=='modified')),len(set(x['child'] for x in out if x['child'])),len(set((x['source_id'],str(x['msg0'])) for x in out if x['msg0']!='')))
A={(x['field'],x['text']):x['atom'] for x in rows(b/'atoms.csv')}
D={(x['field'],x['text']):x['id'] for x in rows(d/'requirements.csv')}
print('exact',len(A.keys()&D.keys()))
save('requirement_bridge.csv',[dict(field=k[0],atom=A.get(k,''),requirement=D.get(k,'')) for k in sorted(A.keys()|D.keys())])

print(co.Counter((x['visibility'],x['msg0']!='') for x in out))
print('paths',len(set((x['source_id'],x['script']) for x in out if x['form']=='modified')))

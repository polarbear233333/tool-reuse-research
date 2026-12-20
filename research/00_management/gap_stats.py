import csv,random,collections as co,math,statistics as st
from pathlib import Path as P
m=P(__file__).resolve().parent
def rows(f):return list(csv.DictReader(open(m/f)))
def save(f,z):
 with open(m/f,'w') as h:
  w=csv.DictWriter(h,list(z[0]));w.writeheader();w.writerows(z)
Z=rows('gap_pairs.csv');Y=rows('gap_runs.csv');R=rows('gap_requests_local.csv')
U=[y for y in Y if not y['group'].startswith('SHARED')]
L=[r for r in R if not r['group'].startswith('SHARED')]
def tot(z,k):return sum(float(x[k]) for x in z)
def s(z,k):return int(tot(z,k))
tasks=sorted({r['task'] for r in Z})
Q=[dict(task=t,**{k:tot([r for r in Z if r['task']==t],k)/8 for k in 'total inp out api hit miss wall ok tools cmd_seconds'.split()}) for t in tasks]
save('gap_tasks.csv',Q)
rng=random.Random(22012)
boot=[rng.choices(range(60),k=60) for _ in range(5000)]
for k in ('total','ok','api','wall'):
 v=[q[k] for q in Q];z=sorted(sum(v[i] for i in b)/60 for b in boot)
 print(k,st.median(v),z[124],z[4874],sum(x>0 for x in v),sum(sorted(v)[-5:])/sum(v))
groups=[dict(group=g,**{k:round(tot([r for r in Z if r['group']==g],k)/60,4) for k in 'total inp out hit miss api wall ok first round_reuse'.split()}) for g in sorted({r['group'] for r in Z})]
save('gap_groups.csv',groups);print([(r['group'],r['total'],r['ok']) for r in groups])
gap=s(Z,'total')
for k in ('inp','total','api','wall'):
 print(k,tot(Z,k)/tot(U,k),tot(Z,k)/480)
print('req savings',gap/(s(U,'total')/s(U,'api')),gap/s(U,'inp'))
print('hit',s(U,'hit')/s(U,'inp'),(s(U,'hit')-s(Z,'hit'))/(s(U,'inp')-s(Z,'inp')))
print('prefix',s(Z,'prefix_extra'),s(Z,'prefix_repeat'))
sys=sum(float(y['prefix_extra'])*(int(u['sys_chars'])-342)/(int(u['sys_chars'])-342+int(u['candidate_chars'])) for y,u in zip(Z,U) if y['source_id']==u['source_id'])
print('sys',sys)
kinds='search pattern read copy adapt execute recovery misc source test edit other'.split()
H=[]
for k in kinds:
 q=dict(kind=k,**{key:s(Z,key+'_'+k) for key in ('round','output','request','fresh','carry')})
 q['origin']=q['output']+q['fresh']+q['carry'];H.append(q)
save('gap_origin.csv',H)
print('origin',[(x['kind'],x['origin']) for x in H])
assert sum(x['origin'] for x in H)+s(Z,'initial_all')==gap
for z in [R,L]:
 q=[r for r in z if r['tag']];w=[r for r in q if r['single']=='1']
 print('old',len(q),len(w),s(w,'inp')+s(w,'out'),.05*(s(w,'inp')+s(w,'out'))-200*len(q))
print('mixed check',[(len(w),sum(s(w,k) for k in ['fresh','carry','out'])) for w in [[r for r in L if r['kind'] in kinds[:8] and r['single']=='1']]])
V=[]
for tag in sorted(set(r['tag'] for r in L)-{''}):
 q=[r for r in L if r['tag']==tag];w=[r for r in q if r['single']=='1'];n=len(q)
 p=s(w,'inp')+s(w,'out');base=s(w,'fresh')+s(w,'out');carry=s(w,'carry')
 # Each column is an alternative scenario, not additive
 V.append(dict(tag=tag,n=n,single=len(w),pool=p,new=base,carry=carry,zero=-200*n,mid=round(.05*p-200*n),high=round(.2*p-200*n),no_prop=round(.05*base-200*n),prop=round(.05*(base+carry)-200*n),reject=round(.05*(base+carry)-(200+.05*30000)*n),recommend=round(.05*(base+carry)-(200+.1*10000)*n),maintenance=round(.05*(base+carry)-200*n-100000)))
save('gap_sensitivity.csv',V)
for k in list(V[0])[6:]:
 print(k,sum(x[k] for x in V),[(x['tag'],x[k]) for x in sorted(V,key=lambda x:-x[k])[:3]])
print('prop pool',sum(x['new']+x['carry'] for x in V))
print('reuse',s(Z,'round_reuse'),s(Z,'request_reuse'),s(Z,'output_reuse')+s(Z,'fresh_reuse')+s(Z,'carry_reuse'))
print('residual',gap-s(Z,'prefix_extra')-s(Z,'output_reuse')-s(Z,'fresh_reuse')-s(Z,'carry_reuse'))

modes=[]
for k in 'total inp out hit miss api wall tools ok cmd_seconds'.split():
 vals=[q[k] for q in Q];bs=sorted(sum(vals[i] for i in b)/60 for b in boot)
 modes.append(dict(metric=k,library=tot(U,k),shared=tot(Y,k)-tot(U,k),contrast=tot(Z,k),per_pair=tot(Z,k)/480,median=st.median(vals),low=bs[124],high=bs[4874]))
save('gap_metrics.csv',modes)
for f in ['gap_origin.csv','gap_groups.csv','gap_metrics.csv','gap_sensitivity.csv']:assert rows(f)

# Delete marked requests; on retained requests remove only their own prefix excess and earlier reuse increments.
prefix={x['source_id']:int(x['first']) for x in Z}
car=co.Counter();dedup=0
for r in L:
 k=r['source_id']
 if r['kind'] in kinds[:8]:
  dedup+=int(r['inp'])+int(r['out']);car[k]+=int(r['fresh'])
 else:
  v=prefix[k]+car[k];assert 0<=v<=int(r['inp']);dedup+=v
print('dedup',dedup,gap-dedup)

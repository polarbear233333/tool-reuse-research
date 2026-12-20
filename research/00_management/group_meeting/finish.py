from stats import *
import json,hashlib
rs=rows('live.csv')
assert len(rs)==135 and len(set((r['task'],r['arm'],r['rep']) for r in rs))==135
def avg(z,k):return st.mean(float(r[k]) for r in z)
def sm(z,k):return sum(float(r[k]) for r in z)
def arm(z,a):return [r for r in z if r['arm']==a]
def tasks(z):return sorted(set(x['case'] for x in z))
def summary(z):
 res=[]
 for a in 'ABC':
  g=arm(z,a)
  res.append([a,len(g),*[f'{avg(g,k):,.2f}' for k in ['tokens','api','seconds']],*[int(sm(g,k)) for k in ['ok','semantic','script','script_at_fact','repeat']]])
 return res
def combine(z,a,b,k):
 dif=[avg(arm([r for r in z if r['case']==n],b),k)-avg(arm([r for r in z if r['case']==n],a),k) for n in tasks(z)]
 l,u=ci(dif)
 return [round(st.mean(dif),3),round(st.median(dif),3),round(l,3),round(u,3),sum(x<0 for x in dif),sum(x==0 for x in dif),round(sign(dif),5)]
sets={'整体':rs,'人工':[r for r in rs if r['source']=='人工'],'历史':[r for r in rs if r['source']=='历史'],'单测':[r for r in rs if r['case'][0] in 'UT'],'非单测':[r for r in rs if r['case'][0] not in 'UT']}
g=[]
for name,z in sets.items():
 for a,b in ['AB','AC','BC']:
  for k in ['tokens','api','seconds','ok','semantic']:
   v=combine(z,a,b,k)
   g.append(dict(scope=name,tasks=len(tasks(z)),pair=b+'-'+a,metric=k,**dict(zip('mean median low high down tie p'.split(),v))))
save('contrasts.csv',g)
def table(z):return tab('组|运行数|平均 Token|均请求|均秒|严格完成|语义匹配|脚本调用|首证据轮命中|重复取证',summary(z))
def fmt(v):return f"{v['mean']:,.2f} [{v['low']:,.2f}, {v['high']:,.2f}]"
def get(scope,pair,k):return next(v for v in g if (v['scope'],v['pair'],v['metric'])==(scope,pair,k))
s='# 三轮汇总 · 15 个开发任务，135 次正式原跑\n\n'+table(rs)
s+='\n每组45次。A原生，B简短指导，C同指导加可选预绑定脚本。组均值包括失败和未调用；语义匹配不保证过程合规。\n\n'
s+=tab('比较|Token 均差 [95% CI]|请求差|秒差|严格完成率差|Token 下降题|符号 p',[[p,*[fmt(get('整体',p,k)) for k in ['tokens','api','seconds','ok']],get('整体',p,'tokens')['down'],get('整体',p,'tokens')['p']] for p in ['B-A','C-A','C-B']])
s+='\n## 与任务类型的关系\n\n'
s+=tab('分层|题数|C−B Token|C−A Token|C−B 降低题数|C−B 中位差',[[n,len(tasks(z)),fmt(get(n,'C-B','tokens')),fmt(get(n,'C-A','tokens')),get(n,'C-B','tokens')['down'],get(n,'C-B','tokens')['median']] for n,z in sets.items()])
s+='\n分来源和分操作有重叠，不能相加。数据来自已见开发题，含 12 题 Django，6 题为不同任务上的同类单测。不能把 15 个任务解释为 15 种通用能力。\n\n'
for n in ['人工','历史']:s+='## '+n+'来源\n\n'+table(sets[n])+'\n'
s+='## 逐题三轮 Token（按 1 / 2 / 3 顺序）\n\n'
t=[]
for n in tasks(rs):
 z=[r for r in rs if r['case']==n]
 t.append([n,*[' / '.join(x['tokens'] for x in sorted(arm(z,a),key=lambda x:x['rep'])) for a in 'ABC'],round(avg(arm(z,'C'),'tokens')-avg(arm(z,'B'),'tokens')), '/'.join(str(int(sm(arm(z,a),'ok'))) for a in 'ABC')])
s+=tab('题|A|B|C|C−B均差|完成A/B/C',t)
s+='\n## 长轨迹和样本选择敏感性\n\n'
u=[]
for a,b in ('AB','AC','BC'):
 dif={n:avg(arm([r for r in rs if r['case']==n],b),'tokens')-avg(arm([r for r in rs if r['case']==n],a),'tokens') for n in tasks(rs)}
 drop=max(dif,key=lambda n:abs(dif[n]))
 paired=[]
 for n in tasks(rs):
  v=[]
  for i in '123':
   z=[r for r in rs if r['case']==n and r['rep']==i and r['arm'] in [a,b] and int(r['ok'])]
   if len(z)==2:v.append(avg(arm(z,b),'tokens')-avg(arm(z,a),'tokens'))
  if v:paired.append(st.mean(v))
 u.append([b+'-'+a,drop,round(st.mean(v for k,v in dif.items() if k!=drop)),len(paired),round(st.mean(paired)),sum(int(r['flip']) for r in rows('swings.csv') if r['pair']==b+'-'+a) if b=='C' else '—'])
s+=tab('比较|最大绝对差题|去掉该题均差|双方成功题数|限双方成功均差|反转题数',u)
s+='\n双方成功仅同题同轮成功对，按题先平均，存在选择偏差。反转指同题不同轮中正负差均出现。主分析按题平均三次后有放回抽取 15 题 5000 次，百分位区间，符号检验双侧去零，多指标探索性，非质量非劣验证。\n'
Path('final.md').write_text(s)
print(s[:1100])

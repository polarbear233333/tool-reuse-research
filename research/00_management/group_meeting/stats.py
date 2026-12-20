from pathlib import Path
import csv,random,statistics as st,math,os
H=Path(__file__).resolve().parent
os.chdir(H)
def rows(f):return list(csv.DictReader(open(f)))
def q(x,a):
 y=sorted(x);z=a*(len(y)-1);i=int(z)
 return y[i]+(z-i)*(y[min(i+1,len(y)-1)]-y[i])
def sign(x):
 u=sum(t>0 for t in x);d=sum(t<0 for t in x);n=u+d
 return min(1,2*sum(math.comb(n,k) for k in range(min(u,d)+1))/2**n)
def wil(x):
 y=sorted((abs(z),z>0) for z in x if z)
 a=[z for z,_ in y]
 ranks=[2*a.index(z)+a.count(z)+1 for z in a]
 t=sum(r*b for r,(_,b) in zip(ranks,y))
 w=[1]
 for r in ranks:w=[a+b for a,b in zip(w+[0]*r,[0]*r+w)]
 return min(1,2*sum(w[:min(t,sum(ranks)-t)+1])/2**len(y))
def ci(x):
 rng=random.Random(20261221);n=len(x)
 y=[sum(rng.choices(x,k=n))/n for _ in range(5000)]
 return q(y,.025),q(y,.975)
def stats(x):
 u=sum(z>0 for z in x);d=sum(z<0 for z in x)
 return [st.mean(x),q(x,.25),q(x,.5),q(x,.75),*ci(x),u,d,len(x)-u-d,sign(x),wil(x)]
def tab(header,data):
 return '|'+header+'|\n|'+'---|'*(1+header.count('|'))+'\n'+''.join('|'+'|'.join(str(x) for x in r)+'|\n' for r in data)
def save(f,data):
 with open(f,'w') as out:
  w=csv.DictWriter(out,data[0]);w.writeheader();w.writerows(data)
if __name__=='__main__':
 p=rows('../gap_pairs.csv');runs={r['source_id']:r for r in rows('../gap_runs.csv')}
 groups=sorted(set(r['group'] for r in p));tasks=sorted(set(r['task'] for r in p))
 assert len(groups)==8 and len(tasks)==60 and len(p)==480
 for t in tasks:
  z=[r for r in p if r['task']==t]
  assert len(set(r['baseline'] for r in z))==1 and len(set(r['group'] for r in z))==8
 for r in p:
  for k in ('total','api','ok','wall'):assert abs(float(r[k])-float(runs[r['source_id']][k])+float(runs[r['baseline']][k]))<1e-5
 data=[];table=[];bytask=[]
 for g in ['整体']+groups:
  z=[r for r in p if g=='整体' or r['group']==g]
  vals={k:[st.mean(float(r[k]) for r in z if r['task']==t) for t in tasks] for k in ('total','api','wall','ok')}
  for k,x in vals.items():
   s=stats(x)
   data.append(dict(group=g,metric=k,**dict(zip('mean q1 median q3 low high up down tie sign wilcoxon'.split(),s))))
   if g=='整体' or k=='total':
    table.append([g+{'total':' Token','api':' API','wall':' 秒','ok':' 解决率差'}[k],*[f'{v:,.4f}' if k=='ok' else f'{v:,.2f}' for v in s[:4]],' 至 '.join(f'{v:,.4f}' if k=='ok' else f'{v:,.2f}' for v in s[4:6]),'/'.join(map(str,s[6:9])),*[f'{v:.3g}' for v in s[9:]]])
  if g=='整体':
   x=vals['total']
   bytask=[dict(task=t,**{k:v[i] for k,v in vals.items()}) for i,t in enumerate(tasks)]
   print(data,flush=True)
   sens=[]
   for n in [1,3,6]:
    for label,seq in [('绝对差',sorted(x,key=abs)),('最大轨迹',[x[i] for i in sorted(range(60),key=lambda i:max(float(r['total']) for r in runs.values() if r['task']==tasks[i]))])]:
     y=seq[:-n];sens.append([label,n,round(st.mean(y)),round(st.median(y)),sum(v>0 for v in y),f'{sign(y):.3g}'])
 save('historical.csv',data);save('task.csv',bytask)
 rate=sum(int(r['ok']) for r in runs.values() if r['source_id'] in {x['baseline'] for x in p})/60
 Path('01_historical_results.md').write_text(f"""# 断网实验：{data[0]['up']}/60 题平均增加 Token

先按题平均八种有库配置，再减同题无库。增加 {data[0]['up']/60:.1%}，下降 {data[0]['down']/60:.1%}，持平 {data[0]['tie']/60:.1%}。解决率从 {rate:.2%} 到 {rate+data[3]['mean']:.2%}。未证明质量非劣。

"""+tab('分层|均差|Q1|中位|Q3|均差95%区间|增/减/平|符号p|秩和p',table)+"""
独立单位60题，540条轨迹、480个对照差。5000次按题有放回抽样，百分位区间；双侧精确符号检验去零；Wilcoxon 配对符号秩检验去零、同秩平均、精确枚举符号分布，偏态下以符号检验为主。解决率总体是任务内成功比例差，分层二元差的符号检验即精确 McNemar。八格探索性未校正，不能挑最优。仅描述此断网任务集。

## 去掉极端任务后
按题最大单次 Token 或绝对平均差降序移除，保留全部原始主分析。

"""+tab('排序|去掉题|均差|中位差|增加题|符号p',sens))

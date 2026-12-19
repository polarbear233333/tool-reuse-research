"""Planning only: all paired attempts regardless of outcome. Python stdlib."""
import csv,json,math,statistics as st
from pathlib import Path
M=Path(__file__).resolve().parent
local={(r['scene'],int(r['rep']),r['arm']):r for r in csv.DictReader(open(M/'repeat48.csv'))}
history={(r['task'],r['batch'],r['arm']):r for r in json.loads((M.parents[1]/'deliverables/short_pattern_20261214/scheme3_online_uncapped/RESULTS.json').read_bytes()) if r['arm'] in ('B','E')}
out=[]
for name,data,pair in [('oracle',local,p) for p in ['AB','BC','BD','CD']]+[('history',history,'BE')]:
 tasks=sorted(set(t for t,b,a in data));reps=sorted(set(b for t,b,a in data));k=len(reps)
 assert len(data)==len(tasks)*k*(4 if name=='oracle' else 2)
 for metric,targets in [('tokens',[.05,.1,.2]),('api',[1,2]),('seconds',[.05,.10])]:
  val=lambda t,b,a:float(data[t,b,a][metric])
  scale=1 if metric=='api' else st.mean(val(t,b,pair[0]) for t in tasks for b in reps)
  q=[[ (val(t,b,pair[1])-val(t,b,pair[0]))/scale for b in reps] for t in tasks]
  within=st.mean(map(st.variance,q))
  between=max(0,st.variance(map(st.mean,q))-within/k)
  print(name,pair,metric,len(tasks),round(scale,1),round(between**.5,3),round(within**.5,3))
  for delta in targets:
   for repeats in (1,2,3):
    for factor in (.5,1,1.5):
     n=math.ceil((1.959964+.841621)**2*(between+within/repeats)*factor**2/delta**2)
     out.append(dict(source=name,pair=pair,metric=metric,baseline_scale=scale,between_sd=between**.5,within_sd=within**.5,effect=delta,repeats=repeats,sd_factor=factor,tasks=n,branches=2*n*repeats))
with (M/'power_grid.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)


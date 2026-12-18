from audit import *
def rows(name):return list(csv.DictReader(open(name+'.csv',encoding='utf-8-sig')))
R=rows('runs')
def get(g,num):
 r,=[r for r in R if r['group']==g and r['task'].endswith('-'+str(num))]
 return read(root/r['path']/'trajectory.json')
def show(g,num,sel=None,width=43,output=0):
 print(g,num)
 for j,(i,cs,os,u) in enumerate(turns(get(g,num)),1):
  if sel and j not in sel:continue
  print(j,';'.join(' '.join(q.replace('cd /testbed && ','').split())[:width] for q in cs)[:width*2],*[' '.join(o.split())[:output] for o in os if output])
def detail(g,n,sel):
 for j,(i,cs,os,u) in enumerate(turns(get(g,n)),1):
  if j in sel:
   for q,o in zip(cs,os):
    try:v=json.loads(o)['result'];o=str(v.get('facts',v))
    except:pass
    print(j,' '.join(q.split())[-120:], ' '.join(o.split())[:245])
def compact(g,n,S=None):
 print(g,n)
 for j,(i,cs,os,u) in enumerate(turns(get(g,n)),1):
  if S and j not in S:continue
  for q,o in zip(cs,os):
   q=' '.join(q.replace('cd /testbed && ','').split())
   try:
    v=json.loads(o)['result']
    a=str(v.get('facts',v))[:62]
   except:a=' '.join(o.split())[-53:]
   print(j,q[-85:] if 'reuse run' in q or 'reuse_run' in q else q[:41],a)

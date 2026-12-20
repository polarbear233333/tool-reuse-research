"""Offline transport and independent synthetic reference. No model access."""
import argparse,csv,json,random,statistics
from pathlib import Path
from pipeline import Session,load,dump,sha,size,HERE,ROOT,ARMS,CFG

def reference(c):
    data=c['visible_inputs']['data']
    if c['operation']=='query':
        return [[k,sum(v for a,v in data if a==k)] for k in sorted(set(a for a,v in data))]
    if c['operation']=='mock':
        return [len(x['args'][0] if x['args'] else x['kwargs']['items']) for x in data]
    z=[]
    for i,x in enumerate(data):
        try:json.loads(x);state='observed'
        except ValueError:state='error'
        z.append([str(i),state])
    return z

def judge(c):
    def evaluate(text):
        try:obj=json.loads(text)
        except (ValueError,TypeError):return False
        return isinstance(obj,dict) and obj.get('facts')==reference(c) and (obj.get('ok',True) or c['operation']=='checks')
    return evaluate

def mock(payload):
    ms=payload['messages']
    outputs=[json.loads(x['content']) for x in ms if x['role']=='tool']
    if outputs:
        return dict(message=dict(role='assistant',content=dump(dict(facts=outputs[-1].get('facts')))))
    card=next((x['content'] for x in ms if 'Optional bash: reuse-v1 run ' in x['content']),None)
    cmd='reuse-v1 run '+card.split('reuse-v1 run ')[1].split(' ')[0] if card else 'native-observe'
    call=dict(type='function',id='sim1',function=dict(name='bash',arguments=dump(dict(command=cmd))))
    return dict(message=dict(role='assistant',content='',tool_calls=[call]))

def simulate(out,reps=1,version='original'):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    fixtures=load(HERE/'fixtures.json')
    rng=random.Random(CFG['seed']);results=[]
    for n in range(1,reps+1):
        jobs=[(case,arm) for case in fixtures for arm in ARMS];rng.shuffle(jobs)
        for c,a in jobs:
            path=out/(c['case_id']+'-'+a+'-'+str(n))
            runner=Session(c,a,path,rep=n,version=version)
            z=runner.run(mock,lambda cmd:dump(dict(facts=reference(c))),judge(c))
            records=[json.loads(l) for l in (path/'events.jsonl').read_text().splitlines()]
            req=[r['payload'] for r in records if r['kind']=='request']
            out_bytes=sum(size(r['data']['message']) for r in records if r['kind']=='response')
            z.update(first_bytes=size(req[0]),request_bytes=sum(map(size,req)),response_bytes=out_bytes,
                     selected=runner.selected,case=c['case_id'])
            results.append(z)
    with (out/'simulation.csv').open('x') as f:
        w=csv.DictWriter(f,list(results[0]));w.writeheader();w.writerows(results)
    print('offline',len(results),'passed',sum(x['operation_ok'] for x in results),'provider requests',sum(x['api'] for x in results))
    budget(results[:18],out)

def budget(z,out):
    # Calibrate against a small frozen first-response set only, no prior Oracle averages.
    directory=ROOT/'deliverables/short_pattern_20261214/scheme3_online_uncapped/runtime/runs'
    ratios=[]
    for f in sorted(directory.glob('*baseline*/trajectory.json')):
        ms=load(f)['messages']
        first=next(x['extra']['response'] for x in ms if x.get('extra',{}).get('response'))
        ratios.append(first['usage']['prompt_tokens']/size(dict(messages=ms[:2],tools=[CFG['tool']],model=CFG['model']['model_name'],**CFG['model']['model_kwargs'])))
    assert len(ratios)==11
    scale=statistics.median(ratios);plan=[]
    for turns,output,growth in [(2,250,0),(4,500,1500),(8,1000,4000)]:
        for a in ARMS:
            q=[x for x in z if x['arm']==a]
            base=sum(x['first_bytes'] for x in q)
            delta=sum(x['request_bytes']-2*x['first_bytes'] for x in q)
            # Replay first tool envelope, plus assumed extra generated and tool bytes.
            context=turns*base+(turns-1)*delta+3*growth*(turns-1)*(turns-2)/2
            tokens=round(scale*context+3*turns*output+3*output*turns*(turns-1)/2)
            plan.append(dict(arm=a,turns=turns,first_bytes=base,growth_bytes=delta,extra_step_bytes=growth,
                         coefficient=round(scale,6),output_per_turn=output,requests=3*turns,estimated_tokens=tokens))
    with (out/'budget.csv').open('x') as f:
        w=csv.DictWriter(f,list(plan[0]));w.writeheader();w.writerows(plan)
    for t in [2,4,8]:
        print(t,scale,sum(r['estimated_tokens'] for r in plan if r['turns']==t))

def gate():
    reasons=['no model authorization','no approved cases or judges','synthetic transport only',
             'S3 container, full legacy C tools, accounting and PR audit adapters not released']
    print(dump(dict(released=False,reasons=reasons)))
    return 2
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['simulate','preflight','formal'])
    p.add_argument('--out')
    p.add_argument('--reps',type=int,choices=[1,3],default=1)
    p.add_argument('--version',choices=['original','revised'],default='original')
    args=p.parse_args()
    if args.mode!='simulate':raise SystemExit(gate())
    if not args.out:p.error('new --out required')
    simulate(args.out,args.reps,args.version)

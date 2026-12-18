"""Local HTTP fixture. No provider traffic or real credentials."""
import os,sys,json,threading,tempfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'02_oracle'))
os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP='True',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
import pilot4 as p,provider4
class Fixture(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_POST(self):
  x=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
  assert self.path=='/chat/completions' and self.headers['Authorization']=='Bearer local-only'
  assert x['model']=='deepseek-flash' and x['temperature']==0 and x['parallel_tool_calls']
  assert not any(k in x for k in ['max_tokens','max_completion_tokens','max_output_tokens'])
  assert x['tools'][0]['function']['name']=='bash'
  self.server.calls+=1
  i=self.server.calls
  m={'role':'assistant','content':'{}'}
  if i==1:
   m.update(content=None,tool_calls=[dict(id='call_fixture',type='function',function=dict(name='bash',arguments=json.dumps({'command':'printf transport_OK'})))])
  else:
   assert i==2 and x['messages'][-1]['tool_call_id']=='call_fixture' and 'transport_OK' in x['messages'][-1]['content']
  data=json.dumps(dict(id='fixture-'+str(i),model='deepseek-flash',object='chat.completion',created=1,
    choices=[dict(index=0,message=m,finish_reason='tool_calls' if i==1 else 'stop')],
    usage=dict(prompt_tokens=50,completion_tokens=10,total_tokens=60,prompt_tokens_details=dict(cached_tokens=11)))).encode()
  self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
if __name__=='__main__':
 p.verify()
 with HTTPServer(('127.0.0.1',0),Fixture) as server,tempfile.TemporaryDirectory(dir=HERE) as td:
  server.calls=0
  os.environ.update(ORACLE_API_BASE='http://127.0.0.1:'+str(server.server_port),ORACLE_API_KEY='local-only')
  threading.Thread(target=server.serve_forever,daemon=True).start()
  cfg=p.read(p.P/'formal.json');c=p.read(p.P/'B09-06.json')
  with p.clone(c,'bridge') as (cid,state):
   log=Path(td)/'events.json'
   result=p.trial(cid,c,'D',cfg,provider4.request,log)
   print('http',server.calls,'status',result['status'],'usage',result['total'])
   events=p.read(log)
   assert server.calls==2 and result['status']=='submitted' and result['total']['tokens']==120 and result['total']['cached']==22,[(e.get('error'),e.get('tool_error')) for e in events]
   assert events[0]['tools'][0]['output'].strip()=='transport_OK'
   print('PASS local transport and tool loop, synthetic usage only')
  server.shutdown()

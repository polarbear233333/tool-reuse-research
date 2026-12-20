from peer import *
from compare import rows_json
import tiktoken
enc=tiktoken.get_encoding('cl100k_base')
count=lambda x:len(enc.encode_ordinary(x))
p=Path(sys.argv[1])
for a in 'ABCDEF':
    ds=[p/(c+'-'+a) for c in ('RC01','RC03','RC05')]
    print(a,sum(count((d/'first.json').read_text()) for d in ds),[count(x['result']) for d in ds for x in rows_json(d/'events.jsonl') if x['kind']=='tool'])

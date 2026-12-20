# v1 最小交换协议
UTF-8 JSON，每个独立目录 implementation_v1/ 交付下列文件，数组元素按 case_id 对接。敏感明细仅内部。
1 cases.json: {case_id,operation,goal,visible_inputs,repo,base_commit,source_id,start_msg0,end_msg0,split,history_hash,contamination}。visible_inputs 对象；历史及未来字段只给审核侧。
2 goals.json: {case_id,goal,guidance,required_facts,judge_id,judge_sha256,negative_tests}。裁判、事实要求和反例不得进入提示。
3 scripts.json: {id,version,operation,inputs,summary,sha256,entry}。inputs 是参数名数组。调用 {id,args}，stdout JSON {ok,facts,errors,evidence_id}；中间 steps 仅写独立证据；不得嵌套模型。
4 trigger.py: recommend(visible, catalog) -> {id:字符串或null,reason:字符串}。visible 仅当前可见前缀和输入；不得读来源、未来或裁判，不能调用模型。无命中不改变输入。
0 events.jsonl: {run_id,seq,kind,elapsed_s,...}，按 case_id、arm、rep、attempt 区分。同一请求仅计一次，usage含 input,cached,output；无计量记null。失败与补跑仅追加。
from pathlib import Path
import json,csv
m=Path(__file__).resolve().parent
def load(name):return list(csv.DictReader(open(m/('gap_'+name+'.csv'))))
data={k:load(k) for k in ('origin','sensitivity','groups','metrics')}
assert len(data['groups'])==8 and len(data['sensitivity'])==10
html="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>复用与原生 · 资源差距</title>
<style>body{background:#f4f6f6;color:#143244;font:16px/1.65 system-ui;margin:auto;padding:4vw;max-width:990px}section{padding:22px;background:white;border-radius:14px;margin:18px auto}h1{font-size:clamp(25px,4vw,40px)}small,b{color:#08786f}.row{display:grid;grid-template-columns:26% 48% 26%;align-items:center;margin:9px 0;font-size:14px}.row span:last-child{text-align:right}i{display:block;background:#147e77;height:14px;border-radius:3px}select{padding:7px;max-width:100%}strong{color:#ab4826}a{color:#08786f}</style>
<small>AGENT 0　/　断网跟踪 · 60题 × 8组，60条共享基线</small>
<h1>局部复用能填平 2.50 亿 Token 差距吗？</h1>
<p>固定普通操作路径时，<strong>不能</strong>。即使整轮移除复用请求，保留请求也不再携带多余前缀和复用历史，仍差 9,737 万 Token 和 1,628 轮。实际删除可能损害解决率。</p>
<section><b>01　每个分支的平均差</b><p>+521,181 Token　/　+8.81 轮　/　+54.57 秒　/　解决率 −1.875 个百分点</p>
<select id="mode"><option>按上下文来源（Token）</option><option>按轮数与长度（Token）</option><option>按缓存与输出（Token）</option></select><div id="view"></div>三个视角分别闭合，不能相加。缓存命中不等于免费；无实际扣款。按来源归类是代理，不证明因果。</section>
<section><b>02　八个实验组对同题无库</b><p><select id="metric"><option value="total">平均 Token 差</option><option value="api">平均响应轮差</option><option value="wall">平均秒差</option><option value="ok">解决率差（百分点）</option></select></p><div id="groups"></div>01/02 为批次，yes/no 为有无模式。每组60题，不能当成480道题。</section>
<section><b>03　假设改变时，优先级是否稳定？</b><p><select id="scenario"><option value="mid">当轮5%</option><option value="zero">当轮0%</option><option value="high">当轮20%</option><option value="no_prop">新增5%，不传播</option><option value="prop">新增5%，含传播</option><option value="reject">含传播＋误拒</option><option value="recommend">含传播＋误荐</option><option value="maintenance">含传播＋维护</option></select></p><div id="rank"></div><strong id="net"></strong><p>正数是模拟节省，橙色为净增加。每命中计200 Token；误拒5%×3万、误荐10%×1万、维护每类10万，均为假设。</p></section>
<section><b>04　决策：不放行</b><p>两题六组仅做设计。M1 离线改脚本与指导，M2 复制前判断，必须各自能关闭。当前人工判定含事后信息。控制器仅有已观测用量，不含未知重试。</p>
<a href="https://github.com/polarbear233333/tool-reuse-research/tree/main/research/00_management">报告23–26、数据与复算程序</a></section>
<script>const D=DATA, el=id=>document.getElementById(id), fmt=n=>n.toLocaleString('zh-CN',{maximumFractionDigits:2});
function bars(id,z){let max=Math.max(...z.map(x=>Math.abs(x[1])),1);el(id).innerHTML=z.map(([k,v])=>'<div class=row><span>'+k+'</span><i style="width:'+Math.abs(v)*100/max+'%;background:'+(v<0?'#c75e38':'#147e77')+'"></i><span>'+fmt(v)+'</span></div>').join('')}
function update(){bars('view',[[['初始输入',36855758],['复用相关',77777996],['普通源码等',108208155],['测试与编辑',18691057],['其他',8633834]],[['轮数变化',122267736],['单轮长度',127899064]],[['命中输入',245326572],['未缓存输入',859124],['输出',3981104]]][el('mode').selectedIndex]);
let k=el('metric').value;bars('groups',D.groups.map(x=>[x.group,+x[k]*(k==='ok'?100:1)]));
const labels={increment:'增量复用',init:'环境初始化',long:'长输出',overlap:'模式重合',params:'参数',read:'说明与源码',retry:'恢复',rewrite:'复制与改写',search:'检索',verify:'复验'};
let z=D.sensitivity.map(x=>[labels[x.tag],+x[el('scenario').value]]).sort((a,b)=>b[1]-a[1]);bars('rank',z);el('net').textContent='合计 '+fmt(z.reduce((s,x)=>s+x[1],0))+' Token'}
for(let id of ['metric','mode','scenario'])el(id).onchange=update;update()</script></html>"""
(m/'gap.html').write_text(html.replace('DATA',json.dumps(data,ensure_ascii=False)))

from pathlib import Path
import json,csv
m=Path(__file__).resolve().parent
def read(f):return list(csv.DictReader(open(m/'results'/f)))
page="""<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>多步复用 · 工程核验</title>
<style>body{max-width:970px;margin:auto;padding:4vw;background:#f2f5f4;color:#18374a;font:16px/1.7 system-ui}section{background:white;border-radius:16px;padding:22px;margin:16px auto}h1{font-size:clamp(24px,4vw,40px)}strong,small,a{color:#00766d}b{color:#a34821}select{padding:7px}.bar{display:grid;grid-template-columns:23% 55% 22%;align-items:center;font-size:14px}.bar span:last-child{text-align:right}i{height:10px;display:block;border-radius:4px}hr{border:0;border-bottom:1px solid #eee}</style>
<small>IMPLEMENTATION V1　/　5 个已见案例 · 4 个仓库 · 正式请求 0</small><h1>精简了脚本回包，仍比原生输出长</h1>
<section><strong>5,943 → 1,530 字节</strong>　原生参考 767 字节。这里只计返回内容，不计生成命令、指导、后续携带及调用失败。<b>暂停正式实验。</b></section>
<section><h2>同目标返回大小</h2>蓝灰：完整组件　绿色：精简结果　橙色：原生事实。单位：UTF-8 字节。<div id="bars"></div></section>
<section><h2>模型预算压力测试</h2><select id="turn"><option>2</option><option selected>4</option><option>8</option></select> 响应/分支　<select id="rep"><option value="1">18 分支</option><option value="3">54 分支</option></select><p id="sum"></p><div id="arms"></div>按 RC01、03、05 的新请求和工具回包估计，非实测、非上限；未含补跑和维护。</section>
<section><h2>为什么还不能放行</h2>公开工程输入触发 3/5，无库历史前缀触发 0/5。未触发的两题与 A 首请求相同。原生也能单命令完成。54 次合成模拟只验证代码，不能证明弱模型减少操作。<p><a href="https://github.com/polarbear233333/tool-reuse-research/tree/main/research/00_management/implementation_v1">查看工程文件和审核报告</a></p></section>
<script>const C=COMP,B=BUD,el=id=>document.getElementById(id);
function bar(k,n,max,color){return '<div class="bar"><span>'+k+'</span><i style="background:'+color+';width:'+100*n/max+'%"></i><span>'+Number(n).toLocaleString()+'</span></div>'}
el('bars').innerHTML=C.map((x,i)=>'<hr>'+x.case+' · '+['临时 ORM','批次观测','关键字 mock','独立检查','堆叠还原'][i]+' · '+(x.triggered==='True'?'推荐':'静默')+bar('完整',x.full_bytes,1950,'#456486')+bar('精简',x.compact_bytes,1950,'#008472')+bar('原生',x.native_bytes,1950,'#cc723a')).join('');
function update(){let r=+el('rep').value,t=+el('turn').value,z=B.filter(x=>+x.turns===t),max=Math.max(...z.map(x=>+x.estimated_tokens));el('sum').textContent=18*r*t+' 次请求 · 约 '+(r*z.reduce((n,x)=>n+Number(x.estimated_tokens),0)).toLocaleString()+' Token';el('arms').innerHTML=z.map((x,i)=>bar(['A 原生','B 指导','C 旧库','D 多步','E 精简','F 触发'][i],r*x.estimated_tokens,r*max,'#008472')).join('')}
el('turn').onchange=el('rep').onchange=update;update()</script></html>"""
(m/'report.html').write_text(page.replace('COMP',json.dumps(read('comparison.csv'))).replace('BUD',json.dumps(read('budget.csv'))))

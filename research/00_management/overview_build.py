from pathlib import Path
import csv,json
m=Path(__file__).resolve().parent
def table(n,cols):
 return json.dumps([{k:r[k] for k in cols.split()} for r in csv.DictReader(open(m/n))],ensure_ascii=False).replace('<','\\u003c')
h="""<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>脚本复用 · 研究总览</title>
<style>*{box-sizing:border-box}body{margin:auto;max-width:1180px;padding:4vw;color:#172e40;background:#f4f6f8;font:16px/1.7 system-ui,sans-serif}h1{font-size:clamp(26px,5vw,44px);line-height:1.25;margin:12px 0}h2{font-size:22px}header,section,article{padding:24px;background:white;border-radius:14px;margin-bottom:18px}header{background:#113748;color:#fff}header a{color:#aef4db}strong,b,a{color:#00665b}a{margin-right:12px}small{color:#496078}header small{color:#b2ded7}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,375px),1fr));gap:0 16px}article h2{margin-top:0}button,select{color:inherit;background:#eef3f4;border:1px solid #bad1d1;border-radius:6px;padding:8px;margin:3px;font:inherit}button{cursor:pointer}button[aria-pressed=true]{background:#05685f;color:white}.scroll{overflow:auto}table{width:100%;font-size:14px;border-collapse:collapse;white-space:nowrap}td,th{text-align:right;border-bottom:1px solid #e1e8ea;padding:7px}td:first-child,th:first-child{text-align:left}summary{cursor:pointer}p{margin:8px 0}.bar{display:inline-block;background:#218274;height:11px;border-radius:2px}footer{font-size:14px}</style>
<header><small>研究管理 · 2026-12-20 · 历史数据分析</small><h1>脚本复用能否降低弱模型的使用成本？</h1><p>严格验收下，每次成功的 Token 成本以 D 最低。仅忽略 JSON 围栏后，B 最低。没有证据表明脚本已经稳定降低整题成本。</p><a href="#oracle">切换验收口径</a><a href="#inventory">查看样本</a><a href="#methods">方法与依据</a></header>
<main>
<article><h2>01 · 轨迹与脚本</h2><b>18,242 条技术有效轨迹 · 240 个题号</b><p>5,534 条有相似代码候选。无库 1,832 条中有 670 条。相似可能来自必要重测，不能直接折算节省。</p><a href="inventory_summary.csv">清单</a><a href="identity_sample.csv">150 条抽查</a></article>
<article><h2>02 · 行为模式</h2><b>8,936 条可定位曝光的有效轨迹</b><p>33,594 个关联调用中 28,329 个在单方法规则下无法判定。展示与遵循必须分开。20 条新增跳过原因线索仅来自一道题。</p><a href="historical_slice.py">复算</a><a href="16_agent_review.md">审核</a></article>
<article><h2>03 · 经验分配</h2><b>182 份清单 · 6,312 条字段要求</b><p>2,402 条仍未定类。已核对模拟查询分支，不能把同名入口或同一代码包当成独立能力。</p><a href="peer_check.py">抽样程序</a><a href="18_next_method.md">设计</a></article>
<article><h2>04 · 相关工作</h2><b>66 个文献编号 · 20 篇重点</b><p>已有工作覆盖成本改写及脚本与说明协同优化，仍需比较未采用和再次核验的成本。未做全量复现。</p><a href="https://arxiv.org/abs/2610.34679">AT-AT</a><a href="https://arxiv.org/abs/2606.09421">成本改写</a><a href="17_research_synthesis.md">对照表</a></article>
</main>
<section id="oracle"><h2>Oracle · 4 个场景 × 4 组 × 3 轮</h2><p>48 次运行，共 1,040,463 Token、232 请求、545.99 秒。失败成本保留在分子；统计不含人工和准备开销。</p>
<div id="modes"></div><div class="scroll"><table><thead><tr><th>组别</th><th>通过</th><th>Token / 成功</th><th>请求</th><th>秒</th><th>未缓存输入</th></tr></thead><tbody id="cost"></tbody></table></div>
<small>各资源列均按所选口径每次成功计算。单轴不代表完整达标。</small>
<details><summary>逐分支证据 · 选择场景</summary><select id="filter" aria-label="场景"><option value="">全部</option><option>01</option><option>02</option><option>04</option><option>06</option></select><div class="scroll"><table><thead><tr><th>场景组</th><th>轮次</th><th>严格</th><th>调用</th><th>核验重复</th><th>Token</th><th>请求</th><th>秒</th><th>事件 SHA 前12位</th></tr></thead><tbody id="runs"></tbody></table></div></details>
<a href="repeat48.csv">路径与摘要</a><a href="oracle_axes.csv">三轴结果</a><a href="14_oracle_interpretation.md">解释</a></section>
<section id="inventory"><h2>历史样本 · 不是独立任务数</h2><div class="scroll"><table><thead><tr><th>目录</th><th>轨迹路径</th><th>身份已核</th><th>题号</th><th>网络未知</th></tr></thead><tbody id="inv"></tbody></table></div><p>身份可核仍含试跑和失败。早期身份未知归档隔离，保留集不参与。题号跨目录重复，不按行相加。</p></section>
<section id="methods"><h2>接下来先验证什么</h2><p>断网60题有库平均多52.1万Token；另一组在线短卡组合省26.3万Token，但少通过5次。不同实验不能相减。同一事实下比较原生、最短指导、可执行脚本和组合，再独立测试短证据回包。尚未授权任何新增运行。</p>LINKS</section>
<footer>原始证据定位：服务器 research/00_management/runs/oracle_b09_v1（第2、3轮加_r2、_r3）/attempts，按分支表物理编号与哈希复核。整题由 inventory_local.csv 的 source_id 连接。公开版内嵌脱敏统计；本地单文件可交互。外部证据链接指向公开仓库。受限原始事件在服务器按批次、attempt 和摘要复核。</footer>
<script>
const data=DATA,rows=ROWS,inventory=INV;
const el=id=>document.getElementById(id), line=arr=>'<tr>'+arr.map(v=>'<td>'+v+'</td>').join('')+'</tr>';
const labels={strict:'严格',ignore_fence:'仅忽略围栏',target:'目标事实',process:'过程合规',format:'输出格式'};
function show(k){let s=data.filter(x=>x.metric===k&&x.arm!=='*'),max=Math.max(...s.map(x=>+x.tokens));el('cost').innerHTML=s.map(x=>line([x.arm+' '+({A:'原生',B:'指导',C:'原始脚本',D:'预适配'})[x.arm],x.success+'/12','<span class="bar" style="width:'+Math.round(90*x.tokens/max)+'px"></span> '+Number(x.tokens).toFixed(1),Number(x.requests).toFixed(2),Number(x.seconds).toFixed(2),Number(x.uncached_input).toFixed(1)])).join('');for(let b of el('modes').children)b.setAttribute('aria-pressed',b.id===k)}
for(const k in labels){let b=document.createElement('button');b.id=k;b.textContent=labels[k];b.onclick=()=>show(k);el('modes').append(b)}show('strict');
function draw(){el('runs').innerHTML=rows.filter(r=>r.cell.startsWith(el('filter').value)).map(r=>line([r.cell,r.rep,r.completed,r.invoked,r.repeat,r.tokens,r.requests,Number(r.seconds).toFixed(2),r.events_sha.slice(0,12)])).join('')}el('filter').onchange=draw;draw();
el('inv').innerHTML=inventory.map(x=>line(Object.values(x))).join('');
</script></html>"""
links=' '.join('<a href="'+p.name+'">'+p.read_text().splitlines()[0].strip('# ')+'</a>' for p in sorted(m.glob('1[2-8]_*.md')))
h=h.replace('LINKS',links).replace('DATA',table('oracle_yield.csv','arm metric success tokens requests seconds uncached_input')).replace('ROWS',table('repeat48.csv','cell rep completed invoked repeat tokens requests seconds events_sha')).replace('INV',table('inventory_summary.csv','family paths identified tasks unknown_network'))
import re
h=re.sub('href="([a-zA-Z0-9_]+[.](?:md|csv|py))"',r'href="https://github.com/polarbear233333/tool-reuse-research/blob/main/research/00_management/\1"',h)
(m/'overview.html').write_text(h)


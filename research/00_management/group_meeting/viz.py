from stats import *
import markdown,html,json
def write(k,s):Path(k+'.md').write_text(s)
def bar(label,x,m,fmt='',color='#147e79'):
 return f'<div class="r"><span>{label}</span><div style="background:#e8eff4"><i style="display:block;background:{color};height:16px;width:{100*abs(x)/m:.2f}%"></i></div><b>{fmt or round(x)}</b></div>'
write('02_resource_decomposition',"""# 多出的 Token，约一半来自轮数，一半来自上下文变长

按相同任务比较，有库总量减去 8 倍无库：增加 250,166,800 Token。它是对照差，不是额外账单。输入增加 246,185,696（98.41%），输出增加 3,981,104；其中缓存命中输入增加 245,326,572，非缓存增加 859,124。不能把总Token涨幅换算成费用涨幅。

|算术来源|输入|输出|占增量|
|---|---:|---:|---:|
|轮数增加|119,961,094|2,306,642|48.87%|
|单轮变长|126,224,602|1,674,462|51.13%|

按两侧均值对称分摊，无法直接推断因果。此前按可定位请求做极端模拟，即使免费移除复用请求和相关携带，在其他路径不变时仍多 97,370,928 Token 和 1,628 轮。应测脚本能否替代原生探索，而不是只测输出压缩。历史计量为可见响应，不含不可观测供应商尝试。""")
old=rows('../repeat48.csv')
def avg(z,k):return st.mean(float(r[k]) for r in z)
t=[]
for a in 'ABCD':
 z=[r for r in old if r['arm']==a]
 t.append([a,sum(int(r['auto']) for r in z),sum(int(r['invoked']) for r in z),round(avg(z,'tokens')),round(avg(z,'requests'),2),round(avg(z,'seconds'),2)])
write('03_oracle48',"""# 旧 Oracle：提供脚本不等于使用

4 个 Django 场景 × 4 组 × 3 次。A 原生、B 指导、C 原始可改脚本、D 人工预适配。旧 C 与本次可直接调用的 C 不是同一处理。

"""+tab('组|严格完成/12|调用/12|平均Token|平均请求|平均秒',t)+"""
C、D 仅 9/24 真正执行，无一次改写入口。双方严格通过的配对中 C 比 B 8/8 更耗 Token，D 比 B 仅 1/8 更低。成功配对有选择偏差。严格 41/48，7 个失败有 5 个涉及围栏。场景 06 三轮均 A<B<C<D，不能推广到整个库。""")
if not Path('04_new_experiments.md').exists():write('04_new_experiments','开发场景滚动执行中，暂不作效果判断。')
write('05_overall_conclusions',"""# 对组会可作出的判断

1. 在断网 60 题上，传统有库方案的额外消耗具有普遍性。移除最大 Token 轨迹所在的 6 题后，仍有 48/54 题增加，平均增加 385,642。
2. 解决率差 −1.875 个百分点，95% 区间 −6.875 至 +2.5；不足以宣称保持能力。
3. 旧 Oracle 不能识别改写成本。新实验检验“同样指导上，额外提供现成可调用程序”的增量效果，按分配计入不用脚本和失败。局部成功不能外推到整题。""")
write('05_overall_conclusions',"# 组会结论：脚本更早给出事实，但没有稳定降低全程成本\n\n**传统方案**：断网 60 题中 53 题平均增加 Token，双侧符号检验 p=7.67×10⁻¹⁰。删除最大 6 条轨迹所在任务后仍为 48/54。解决率差 −1.875 个百分点，95% 区间 −6.875 至 +2.5，不能证明非劣。\n\n**新局部实验**：C 相对 A 平均多 35,281 Token，仅 4/15 题下降。去掉最大绝对差题 M17087 后均差反转为 −7,167；排除全部直接采用上游答案的 3 题后为 −9,815，仍只有 3/12 题下降。C 相对 B 平均少 31,609，任务中位差仅 −653；轮次间 8/15 题方向变化。指导组表现不稳，不宜只用它作基准。\n\n**机制线索**：同题同轮三组都有完整证据的 38 个组合（不是 38 道题）：\n\n|组|截至事实均 Token|之后均 Token|之后中位 Token|\n|---|---:|---:|---:|\n|A|39300|67737|17208|\n|B|43023|104533|20913|\n|C|14725|129587|18921|\n\nC 全部 45 次中 42 次调用，36 次首证据轮脚本命中，30 次重复取证。首个完整证据后占 C 总 Token 的 88.79%，含必要回答、验证与模板诱发操作，不能全部计为可节省量。共同证据子集为描述性敏感性分析，不是随机化的成功子样本。\n\n**下一步**：先检验相同脚本、相同事实下，明确的操作结束提示与目标字段投影能否减少重复验证。对照原生一步命令，保持联网和 PR 条件。不要先扩大脚本库。本次只是局部操作，不能推断整题解决率、自动触发能力或强模型生成质量。")
data=rows('historical.csv')
charts=''.join(bar(r['group'],float(r['mean']),700000) for r in data if r['metric']=='total' and r['group']!='整体')
page="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>脚本复用 · 组会</title><style>body{background:#edf2f7;color:#19334a;max-width:1120px;margin:auto;font:17px/1.7 system-ui}section,header{background:white;padding:2.3vw;margin:18px;border-radius:16px;overflow:auto}header{background:#123452;color:white}h1{font-size:26px;line-height:1.35}h2{font-size:20px}strong{color:#00bca8}table{border-collapse:collapse;font-size:14px;width:100%;white-space:nowrap}td,th{text-align:right;padding:7px;border-bottom:1px solid #dee8ef}th{background:#eaf3f4}td:first-child,th:first-child{text-align:left}.r{display:grid;grid-template-columns:155px 1fr 100px;align-items:center;gap:12px;font-size:15px}b{text-align:right}@media print{section{break-before:page}body{background:white}}</style><header>脚本复用研究 · 开发集与历史实证<h1>脚本提前取得事实，但未稳定节省全程成本</h1>局部 15 题 × 3 组 × 3 次：脚本组比原生平均多 35,281 Token，少 3.37 秒，两个区间均跨零。<br>另：历史断网对照 53/60 题增加 Token，任务平均增加 52.12 万。</header>"""
page+='<section>'+markdown.markdown(Path('05_overall_conclusions.md').read_text(),extensions=['tables'])+'</section><section>'+markdown.markdown(Path('final.md').read_text(),extensions=['tables'])+'</section>'
z=rows('live.csv')
def fig():
 parts=[]
 for k,unit in [('tokens','总 Token'),('api','请求数'),('seconds','端到端秒')]:
  items=[]
  for n in sorted(set(r['case'] for r in z)):
   a=[r for r in z if r['case']==n]
   reps=[i for i in '123' if len([r for r in a if r['rep']==i])==3]
   if not reps:continue
   vals=[avg([r for r in a if r['rep'] in reps and r['arm']==b],k) for b in 'ABC']
   items.append((n,len(reps),vals))
  if not items:continue
  top=max(max(v) for n,t,v in items)
  s='<h2>同题同轮 · '+unit+'</h2><p>已配齐的重复取均值；蓝 A 原生，橙 B 指导，绿 C 指导加脚本。右侧按 A / B / C 列数值。</p>'
  for n,t,vals in items:
   b=''.join(f'<i style="display:block;margin:2px 0;height:7px;background:{col};width:{x/top*100:.2f}%"></i>' for x,col in zip(vals,['#3a69ad','#da8b28','#147e79']))
   fmt=' / '.join(f'{x:,.1f}' if k!='tokens' else f'{x:,.0f}' for x in vals)
   s+=f'<div class="r" style="grid-template-columns:130px 1fr 255px;margin:8px 0"><span>{n} ×{t}</span><div>{b}</div><b>{fmt}</b></div>'
  parts.append(s)
 return '<section>'+''.join(parts)+'</section>' if parts else ''
facts=[r for r in z if r['first'] and r['arm']=='C' and r['script']=='1']
page+='<section><h1>先拿到事实，却没有先结束</h1>RC01 · ORM 初始化 · 仅第一轮 · 三组均严格通过。蓝色：首次完整证据前（含该轮），橙色：后续。'
for r in sorted((r for r in z if r['case']=='RC01' and r['rep']=='1'),key=lambda r:r['arm']):
 x,y=float(r['to_fact']),float(r['after'])
 page+=f"""<div class="r" style="grid-template-columns:95px 1fr 245px"><span>{r['arm']} · 第{r['first']}轮</span><div style="display:flex;height:24px"><i style="width:{x/5400}%;background:#3a69ad"></i><i style="width:{y/5400}%;background:#da8b28"></i></div><b>{x:,.0f} + {y:,.0f} = {x+y:,.0f}</b></div>"""
page+='<p>C 在第 7 轮获得事实，之后继续检查排序、读取详情并再次执行。通用模板中的提交要求也会带来额外工作。不能用这一次重复推断总体收益。</p></section>'
if facts:
 scale=max(float(r['tokens']) for r in facts)
 page+='<section><h1>执行脚本后，模型是否及时结束？</h1><p>蓝色为截至首个完整证据轮的累计 Token，橙色为其后开销（含回答）。显示已执行且定位到证据的 C 组，按后续消耗取前八；用于排查长轨迹，不能视为可节省量。</p>'
 for r in sorted(facts,key=lambda x:-float(x['after']))[:8]:
  x,y=float(r['to_fact']),float(r['after'])
  page+=f"""<div class="r" style="grid-template-columns:120px 1fr 190px"><span>{r['case']} C{r['rep']}</span><div style="display:flex;height:16px"><i style="width:{x/scale*100}%;background:#3a69ad"></i><i style="width:{y/scale*100}%;background:#da8b28"></i></div><b>{x:,.0f} + {y:,.0f}</b></div>"""
 page+='</section>'
page+=fig()
if Path('cost.md').exists():
 page+='<section>'+markdown.markdown(Path('cost.md').read_text(),extensions=['tables'])+'</section>'
for k in ['01','02','03','04']:
 s=next(Path('.').glob(k+'_*.md')).read_text()
 page+='<section>'+markdown.markdown(s,extensions=['tables'])+({'01':'<h2>八个配置的平均额外 Token</h2>'+charts,'03':'<h2>旧 Oracle 平均 Token</h2>'+''.join(bar(x[0],x[3],30000) for x in t),'02':bar('轮数项',48.87,100,'48.87%')+bar('单轮项',51.13,100,'51.13%','#d98732')}.get(k,''))+'</section>'
Path('report.html').write_text(page+'<section>附录 · <a href="https://api-docs.deepseek.com/quick_start/pricing/">估算单价</a> · 来源：gap_pairs / gap_runs、repeat48、各场景冻结包与 events。统计程序 stats.py；公开表不含原始模型回包。</section></html>')

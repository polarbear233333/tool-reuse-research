from phase2 import *
marks="""B1-7671 10 版本比较非mock
B1-12304 2 枚举模板非DB表单
B1-20826 27 明说用原生测试与自写复现
B1-7277 4 sys.path非Django
B1-8035 14 autodoc非mock
B1-9698 2 Python域非Django
B1-19954 2 无SymPy匹配
G1-14096 2 Astropy非Django
G1-7671 2 版本无脚本；后续模式用途不明
G1-14351 17 GROUP_BY非级联删除
G1-20826 2 matplotlib不匹配；11轮并行复现和查模式
G1-7277 5 自写路径守卫
G1-8035 14 明确排除Django和mock
G1-12481 2 SymPy无匹配
G1-14531 3 排除Django测试模式
G1-16450 2 假设系统无脚本
G1-19040 36 多项式非MySQL
B2-13453 2 无Astropy入口；只见后续读HTML实现
B2-7671 12 R9读runner说明，指出不适用pytest
B2-7277 12 排除序列化和slots
B2-10297 5 Ridge无匹配；未见模式归因
B2-13779 8 voting无脚本；模式是否采纳不明
B2-25232 2 插补无脚本；后续直接查fill_value
B2-10323 30 过滤器无脚本；R23模式后查git
B2-9258 17 类型解析无适用模式
G2-13453 2 无匹配；查模式后读HTML
G2-14096 2 SkyCoord无脚本
G2-7166 5 明确拒绝序列化模式
G2-12304 4 自述CLI不可用，改用独立复现
G2-10297 3 Ridge非KMeans
G2-25232 2 插补无脚本
G2-10323 20 明说Django测试模式不适用
G2-9258 3 类型注解非Django
G2-19040 25 排除slots模式"""
uncertain=set('G1-7671 G1-20826 B2-13453 B2-10297 B2-13779 B2-25232 B2-10323 G2-13453'.split())
A=[]
for line in marks.splitlines():
 key,j,why=line.split();j=int(j)
 x,=[z for z in W if tag(z)==key and not int(z['started'])]
 t=read(path(x)/'trajectory.json');T=list(turns(t));es=events(x)
 i,cs,os,u=T[j-1];text=t['messages'][i]['content']
 assert text
 exposure=[];manual=[]
 for k,(idx,qs,outs,_) in enumerate(T,1):
  if any(re.search(r'reuse (patterns|describe|search)',q) for q in qs):exposure.append(k)
  if any(re.search('<<|write_text|cat *>',q) for q in qs):manual.append(k)
  assert not any(re.search(r'reuse[ _-]+(source|copy|run)|reuse-copies|REUSE_INPUT|reuse_assets|entry[.]py',q) for q in qs)
  assert not any('"execution_ok"' in o and '"request_id"' in o for o in outs)
 A.append(dict(case=key,task_id=x['task'],classification='证据不足' if key in uncertain else '没有使用相关经验（可观察）',reason=why,turn=j,msg=i,explicit=text[:370],action=cs[0][:90] if cs else '',queries=exposure,patterns=[e['pattern_ids'] for e in es if e['kind']=='patterns_shown'],details=sum(e['kind']=='details_viewed' for e in es),inline_or_writes=manual,run=x['path'],sha256=x['sha256'],base=x['base'],d_api=x['d_api'],d_tokens=x['d_tokens']))
assert len(set(r['case'] for r in A))==34
save('review34',A)
print(c.Counter(r['classification'] for r in A),sum(bool(r['patterns']) for r in A))
windows=[
(15572,10,12,'定位模板套件唯一失败并验证原版','1405项只知异常→再跑取test_permissions_error→原版同节点失败','保留首次完整日志和签名，唯一节点才在隔离原版复核；R10混有edge'),
(15987,17,19,'配置fixture目录检查','app未注册→缺app_label→得到FIXTURE_DIRS约束','隔离配置应用与命令属性；只替代初始化，不能推断业务预期'),
(16642,7,8,'压缩文件类型矩阵','未配置settings→初始化并得到各后缀类型','配置后逐项真实取头；R7并行22项，勿算两轮节省'),
(10323,59,60,'验证缩进与日志','logger代理无addHandler→改探针取得文本','封装版本兼容捕获；仅文本不能验无警告'),
(10297,7,9,'核实二分类及多分类维度','二分类断言失败→核实LabelBinarizer与测试假设','批量记录实际维度并隔离每例异常；判断预期仍交模型'),
(25102,37,38,'编码器列维度','长度不符→新例给出两类编码结果','保留列数与输入；样例改变不可视作原例通过'),
(7277,21,22,'直接调用与runpy路径','同轮pytest和直接检查→runpy哨兵','均可预先给定，先试原生并行；无依赖优势'),
(13363,4,4,'已知标签批跑','两项同轮','负对照，无轮次余量')]
B=[]
for n,a,b,goal,obs,mechanism in windows:
 x,=[x for x in R if x['group']=='N' and x['task'].endswith('-'+str(n))]
 T=list(turns(get('N',n)))[a-1:b]
 B.append(dict(task=x['task'],start=a,end=b,goal=goal,observed=obs,mechanism=mechanism,msg=[z[0] for z in T],tokens=sum(z[3]['prompt_tokens']+z[3]['completion_tokens'] for z in T),path=x['path'],sha256=x['sha256']))
save('native_windows',B)

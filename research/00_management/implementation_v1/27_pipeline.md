# 27｜方案三真实路径与差额
依据 scheme3_fixed60_20261127/base、deliverables/short_pattern_20261214/scheme3_online_uncapped/launch.py 和 docs/research/protocol_v1/defaults.json。
- harness/entrypoint.py 注册 ReuseEnvironment。runtime.py:83–100 初始化有库 Catalog、校验入口、加载能力索引和 DemandRetriever；启动开销不是模型调用。
- ReuseAgent.step:37–65 首次 query 前可注入历史诊断，必须为空。none 不查库；非 none 自动 search 或 flat list。标题、描述、匹配能力等以用户消息展示；B08 original top5。operation_demand_v3 取消自动模式卡，不取消候选和系统提示差异。
- execute 规范 cd 后分派 demand_runtime.py:8–70。普通查询按关键词，结构化查询移除模式ID。patterns 六字段请求或 pattern 详情按需，top2、5000字符。describe/source/copy/run/run-adapted 输出经工具消息进入历史，宿主日志和隐藏附件不等于模型可见。mini-swe-agent DefaultAgent.step 先 query 后执行 actions；一响应可多工具。主动查库、阅读、改写、验证可能多占轮次，自动检索和执行器不额外生成。即使未调用，提示、候选、检索和已展示内容的传播仍有成本。
- resource_reduction_20261206/variants/V04/harness/batch_runtime.py 批调度1–20个输入已知的请求；本版在组件内处理依赖、捕获、失败继续。V06/harness/output_summary.py 有6000字符摘要与12000字符页；Agent 2 Store 复用 OutputStore，补结构化事实、错误、分运行隔离和按需取证。旧错误回放不能证明原生需要帮助；本版用4的前缀判断，M1仅选冻结包。
- pipeline.Session 为局部循环，s3_bridge.V1Agent/V1Environment 继承实际基类，C 走原 step 与工具分派，其余组为 none + 可选干预。离线 C 用 B08 Catalog 首检，预算的旧回包只作长度参照，并未真实执行有模型的完整 C。局部模板保留完整任务提交文案与局部终点要求，正式前须消歧并统一 Session/Bridge 的指导位置和最终输入。历史正式环境未改。

## 7477072
peer.py 逐行断言480对 initial_all=prefix_extra+prefix_repeat。n为轮数、h为首轮输入、L有库、N无库：
nL hL−nN hN = nL(hL−hN)+(nL−nN)hN。
36,855,758=29,378,686+7,477,072。23的来源图含后一项，24仅免费删除新增前缀；全扣初始差和复用来源则剩135,533,046，只扣新增前缀和复用来源剩143,010,118。差在多出的轮次也携带基础前缀，不是负增量、分类或去重错误。整轮删除再扣保留轮仍为独立口径。
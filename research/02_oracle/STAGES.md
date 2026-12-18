# Oracle 16 格：独立审计与阶段统计

正式调度、物理运行 ID 和原跑/补跑唯一入口归 Agent 0。这里只读已保存的事件，不发布请求、不替换配置、不给模型加提示。四组均 S3-base-online-v1 B，bridge，开放 PR。每个物理运行使用独立根、attempt 和事件文件，旧版单次 report4 不能合并补跑。原始网络命令与回包只在原事件中保留。

## 分账操作

从 research/02_oracle 执行，设 EV 为一个冻结 trial 的 events.json 绝对路径，RID 为唯一物理运行 ID。所有输出使用新路径。

    PY=../../.venv/bin/python
    "$PY" -B launch4.py check
    "$PY" -B audit4.py check runs/frozen_bridge
    "$PY" -B test_p0.py -v
    "$PY" -B stages4.py draft "$EV" "runs/$RID.labels.json"
    # 以下在复核员完成标签后执行
    "$PY" -B stages4.py one "$EV" "runs/$RID.cost.json" --labels "runs/$RID.labels.json"
    "$PY" -B stages4.py summary runs/index.jsonl runs/summary_v1

需要重做无模型 bridge 验收：用 audit4.py bridge runs/新目录。终端显示匹配布尔，未改 C 的三次失败是保留的观测。不要用旧的断网 smoke 当正式验收。在 Agent 0 统一放行前不启动模型。既有 formal 子命令不是本轮入口，不得靠填0规避旧人工成本校验。

每条 index.jsonl 记录为对象，ledger 放 Agent 0 的 attempt_ledger.py 原始一行对象，events 和 labels 两字段是相对 index 的路径或绝对路径。按物理运行先后排列。唯一键为 ledger.attempt；轮次用其与 phases.attempt（从1开始）组合，供应商 request_id 可空，不拿它代替物理 ID。每次补跑另记一行，不重用事件。每批单独汇总；无完整事件的设施故障仍入 Agent 0 总账，标为无法拆分，不能用空数组伪装零成本。缺臂、待补跑不能报最终比率。

draft 自动带事件摘要、请求 ID、工具序号、返回码、包变化和搜索信号。复核员参考本轮收到的消息、实际命令、回包及相关上下文，填写 reviewer、每行 stages 列表、note（证据，如 tool 0 读入口、tool 1 修路径）和 invocation。不要只凭命令关键词归类。无正文证据不能声称模型读懂。不同活动同时发生填多个标签，一轮一次计入 mixed，保留组成，不按工具数分摊。一个标签下多次同类操作算一轮。若不确定用 uncertain；本地接口错误等无模型响应使用 transport，不从分母剔除。

|标记|边界|
|---|---|
|instructions|主动读取帮助、参数说明、README；仅被动收到首轮提示不加轮|
|source|读取脚本入口、依赖、适配源码；查看项目源码为查参或核验，按目的标|
|parameters|定位/确认模块、可用类名、标签、参数契约；普通传参不额外标|
|adapt_code|编写代码、改接口、绑定或脚本；A/B 原生自编代码也计，另在 note 标明|
|execute|真实调用入口或等价原生操作；只展示命令、读脚本不算执行|
|recover|因错误定位原因、修环境或重试；同时改代码或执行则混合|
|inspect|解析结果、检查缺项、给出最终事实；只运行而无人查读不能虚增|
|repeat|已经获得同一有效事实后重复确认；失败重试归 recover，不自动再贴 execute|
|other / uncertain / transport|无关、无法判定、未收响应的调用；不能与其他标签并用|

invocation 是本轮脚本证据的独立属性，none/unknown/started/completed/failed；后3种需填 invocation_evidence，写明工具序号、真实进程或回包、脚本路径和变体证据。同轮多次调用在 note 逐一写清，不将模型轮数当脚本次数。文件变化、参数调整、入口被提及、脚本启动、跑完、目标达成是不同事实。按冻结父版区分直接、参数化、保留逻辑适配、模板、近乎重写；记录复制到新路径和原生回退。监测差值不证明主动搜索，题面 PR 链接不算访问。核对命令、回包与实际采用证据，由 Agent 4/0 盲判，无前置拦截。

每轮 API 尝试一次，收到模型消息计一次响应；按供应商输入（含历史）+输出，不重复加缓存、推理；缺失为 null，CSV 空白。seconds 是该轮单调时钟，api_s 和 tool_s 已包含其中；与总墙钟差记 unallocated_s，不再叠加。超时未完成的工具没有精确子耗时，以整轮为准。rounds.json 留阶段与证据，stages.csv 按组及 original、reruns、cumulative、last_prespecified 列账，四种口径不相加。comparisons.json 仅双完成配对计算差值，pending 未清空不作最终比较。直接采用只按 Agent 0 规则同条件补一次，原始与累计均留，不能择优。preparation.json 单列 D 制备，不进入试验分支账。

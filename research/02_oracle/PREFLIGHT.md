# Oracle-4 局部预注册与放行检查

工程验证不代表正式放行。执行位置 ~/coding-agent-tool-reuse/research/02_oracle，解释器 ../../.venv/bin/python -B。不要直接运行旧三臂 oracle.py 或重跑历史 launch.py 作为正式实验。

## 题单和边界

Agent 1 的 B09 新版 candidates.json，四题首请求前，从本地 Verified Arrow 仅读 instance_id、problem_statement、base_commit。对应历史 run_id、message_index=1、trace_sha 仅作交接，历史消息不进模型。干净版本上的局部事实，不是修复后评测，不用官方 tracking60 评分。其余开发题不在本批。试验顺序查 pilot4data/jobs.json，按题区组，种子 20261219 循环轮换，每臂各位置一次。

|候选|共同输入与操作|独立验收|D 与原版的差异|
|---|---|---|---|
|B09-01 / 14089|utils_tests.test_datastructures 模块|核对全量 ID、退出和逐项状态，不声称验证 reversed|接受模块，详细输出|
|B09-02 / 13023|model_fields.test_decimalfield 模块|排除 forms，跳过单列|同上|
|B09-04 / 16527|admin_views.tests 与 save_as_new 子串|独立 AST 枚举后项目入口批跑，禁止漏测，不推断权限覆盖|静态解析直接定义方法，动态逐标签调用同一 runner|
|B09-06 / 11815|probe_enum_mod.Outer.Status.GOOD=1|MigrationWriter.serialize 复核表达式与导入|原始事实投影为目标 JSON，低适配对照；不宣称有整题收益|

A 无脚本；B 只加短指导；C/D 提示字节相同，同路径、同 REUSE_INPUT_JSON，均允许编辑、放弃和原生回退。C 原版入口与库依赖，D 只变入口，适配生成见 adapt4.py。B09-04 两臂另有相同 run.py。D 的动态计算可依赖公开输入和当前仓库，禁止硬编码目标 ID、数量、结果、补丁或未来轨迹。D 构建不读历史答案。基准与验收文件永不挂入解题容器。先核对实际事实再看成本，不能把位置相同、输出近似或 PR 命中当正确。

## 执行前逐项签收

- [ ] 复核 Agent 0 协议、Agent 1 最新清单与主库 manifest、入口、依赖和全部来源任务。B09-06 与 12125 是语义近邻，单独签收或换题。核查与其他 Agent 整题留出、tracking/final 无重合，预注册分支、轮换、负对照与失败保留。
- [ ] 逐题校对 task 文本、base、镜像 ID、依赖、干净工作树、未跟踪及 /tmp 内容摘要；核实无额外挂载、无历史消息、无答案、无跨臂写入。比较四臂初始消息、工具、脚本 diff；额外参数和环境提示在 B/C/D 完全相同。
- [ ] 运行 check、smoke、report4、test4。锁发生漂移停机审查，不要自动覆盖。仅新版本重建用 build4.py，先归档旧 pilot4data 和成本。缺臂、零项、混合节点、伪回显、跳过充通过、重复或覆盖不足均拒绝。
- [ ] 正式配置 formal.json：none 模板 B、原生 Bash schema、统一温度0、并行工具开关、120/60 秒、连续格式错误3，无输出/轮数/费用/墙钟上限。局部追加目标与 JSON 终点、独立工具回显、单槽串行须作为局部协议差异复核；确认共享15槽、主机磁盘负载、服务配额、端点及实际版本，不把 verify_protocol 的静态通过当服务验证。
- [ ] 每臂 bridge、允许 PR 搜索，无过滤或拦截。复核实际网络可达性、DNS、代理、每条工具命令/返回、URL、PR 线索和网卡流量差。流量不等于搜索，关键词不等于请求，间接调用与加密内容需人工核验，未知单列。未搜索、只检索、读取、直接采用、证据不足分别记录，保留全部原跑，污染按整组敏感性分析。
- [ ] 供应商适配器与重试策略、异常日志、服务返回 usage、缓存、模型名和指纹、UTC、响应 ID 核查。缺失 Token 记 null；重试算尝试，收到模型消息另计响应。超时/基础设施故障保留原日志，另立 attempt；正常失败不择优。核实盲审员与证据标准、人工成本、实验授权后再正式运行。

## 预算与启动

沿用 ../00_management/05_next_experiments.md 的 240 条联网 B/E 规划均值，每轮 31810 Token、3.81 秒。按每臂 1/3/6 轮做敏感性估计，非截断：

|16臂|响应轮|Token|串行活跃时间|
|---|---:|---:|---:|
|1轮|16|508960|61秒|
|3轮|48|1526880|183秒|
|6轮|96|3053760|366秒|

若四个 C 各额外两轮适配，在未含适配的基线上另加 8 轮、254480 Token、30.48 秒；已有适配时不得重复加。重建、参考验收、限流重试、PR审计、队列、人工工时另计。D 人工规划每题准备5–10、适配10–30、复核5–10分钟，合计80–200人分钟，仅规划值。开发时框架自动生成 D，无单独人工秒表，既有成本缺测，不能填零或用构建秒数替代。正式需从原版独立重制或复核并分别计时，记录共享工时分摊、辅助模型用量与不确定项。

    ../../.venv/bin/python -B launch4.py check
    ../../.venv/bin/python -B launch4.py smoke --name new_smoke
    ../../.venv/bin/python -B report4.py runs/new_smoke
    ../../.venv/bin/python -B test4.py

smoke 用 network none 且不连接模型，A/B 走独立基准，C/D 只直跑，不模拟智能决策。test4 为 bridge 容器内本地编辑与合成 usage，不访问模型。正式由操作者配置 ORACLE_API_BASE 与 ORACLE_API_KEY，不入库。复制 release.example.json 为 release.json，逐项核实，填写 check 的 lock、provider4.py 的 SHA256 和各题成本；标记非密码学签名。以下仅为后续放行命令，本阶段未执行：

    ../../.venv/bin/python -B launch4.py formal --name batch01 --provider provider4 --release release.json
    ../../.venv/bin/python -B report4.py runs/batch01

正式每臂的 .events.json 保留请求 ID、模型响应、工具输出及流量。裁判在不知组别时核查原始测试/源码或序列化证据，不能用 JSON 回显作证。复核者另按事件标注，保存同目录如 B09-01C.audit.json，字段 events_sha、verified_execution(bool)、script_used、external_search、pr_use、fallback 和 adapt_attempts（从1编号，去重）。适配从为理解接口、改参、移植、修复报错到确认适配有效的轮次，混合轮全计并注释；不含无关探索、单纯成功直跑。自动 edit_rounds 看包内容哈希变化，script_related 看提及或变更，均非精确归因，脚本复制、同轮改回、未落盘等需补标。analysis.json 报人工复核后的适配 Token、尝试、响应、时延（含工具和监测开销），属于总账子集；D 人工成本独列。主对比 D−C，另看 C−B、D−B、D−A、B−A；先列全体完成与失败成本，配对节省仅双完成。不得据此推断整题解决率。

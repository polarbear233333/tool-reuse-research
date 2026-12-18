# Agent 2 | Oracle-4 | 2026-12-19

本阶段完成 4 操作 × 4 臂预配置、容器和计量本地验证，正式模型 API 调用 0。已读 ../00_management/HANDOFF.md、04_agent_progress.md、02_experiment_protocol.md 与 05_next_experiments.md。依本轮要求改为四臂；三臂记录归档 STATUS_phase1.md，旧 settings.json、oracle.py CLI 只用于工程回归。本轮不再使用旧 B01 选题，早期迁移试验也不并表。

- 入口、预算、适配标注规范、检查清单见 PREFLIGHT.md；正式放行模板 release.example.json。launch4.py、pilot4.py、provider4.py、report4.py 分别负责调度、容器与计量、供应商接口、审计分析。build4.py 与 adapt4.py 编译原版及同源适配。pilot4data/formal.json 与 jobs.json 已生成，按顺序锁定 16 个 run_id。原始历史 16 事件 15 modified、1 direct，不能据此断言有 15 次净收益。
- 输入 research/01_benefit_analysis/candidates.json SHA256 47c71c506446efa19044c81816b03bc533cf0245e08e1f39940cc3b0ac72c24e。pilot4data/lock.json SHA256 c82e34c9e914beae89eaad132ba73db1e9ad929463c9274623b0bb9aa7f66a5c。provider4.py 单独锁 32ac55b7d53ff5bafc972fb46813025500857f28776f2918fa59524bd129c7a8。各题 JSON 含历史 run_id、消息位置、轨迹摘要、题目、base、镜像、脚本血缘与哈希，历史摘要引自 Agent 1；模型仅见新模板和干净题面、共同目标及对应处理。
- 最终工程记录 runs/final4/*.json；report4.py 核过同题四臂初态、指导及 C/D 提示，verify_protocol.py none 静态 135 文件通过。image 包装提交不同于 base，容器内显式 checkout 并检查干净。桥接 test4.py 仿真：可编辑脚本，合成每轮21 Token、修改1轮、相关2轮、全部3轮，缺 usage 不填零；无真实外部搜索或模型服务验证。

|操作|环境摘要前12位|独立基准|C 原版直跑|D 直跑|
|---|---|---|---|---|
|B09-01|d062d5f956bb|43个ID|入口只接受单方法|一致|
|B09-02|dd6fc4e0f9a9|11个ID，含跳过|入口只接受单方法|一致|
|B09-04|c74d14c12d5b|4个ID|应用注册异常|一致|
|B09-06|9fc5266d2afe|表达式、导入集合|一致|一致|

A/B 工程探针均与参考相符，不代表模型决策。C 直跑不含弱模型适配。不能把工程结果当完成率、节省量或整题收益。四题集中于 Django，同一 runner 的结果存在相关性。B09-04 逐标签执行可能更慢；B09-06 为低适配边界，需人工确认近邻来源。不以 mock 推断人工成本。D 构建秒数见 *.cost.json；未计时的历史准备、适配、复核保留 null。正式仍阻塞于人工成本签收、独立泄漏/验收审核、在线环境与端点核验及后续启动授权。没有正式 API 支出。

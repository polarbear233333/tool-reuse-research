# 当前验收 PARTIAL · 限离线联测
[统一验收与分工](implementation_v1/30_acceptance.md)｜check3 冻结 original；仅 01/02 组件完成，F 命中 01/03/05，只有 01 完成。独立正式案例 0。禁止启动 18/36/54，未签发。Agent 1 盲选，2 冻结验收，3 兼容边界，4 自然前缀，0 完整 C 与传输账本。以下为旧记录。

# 当前：implementation_v1 · 离线工程版
[报告](implementation_v1/REPORT.md) · [恢复](implementation_v1/CONTEXT.md) · [接口](implementation_v1/INTERFACES.md) · [交接](implementation_v1/HANDOFF.md)
五个已见诊断案例、10个测试、54次模拟，0正式调用。冻结结果在 implementation_v1/results。18/54均未放行。以下为历史。

# 资源差距复核｜冻结23–26，替代21分组
[可视化](gap.html) · [完整账本](23_gap.md) · [门槛](24_break_even.md) · [六组](25_factorial.md) · [独立审核](26_review.md)

断网60题540轨迹17439响应，480对净差250166800 Token。保持普通路径时，即便免费删掉复用轮和相关携带，仍多97370928与1628轮。原中性情景无经验校准。暂停扩大；两开发题六组仅设计，当前零授权。S3-base-online-v1 B 联网与PR条件不变，最终80隔离。以下旧计划若冲突以本节为准。

# 研究收敛｜离线阶段
[19 数据核对](19_reconciliation.md) · [20 机会排序](20_opportunity.md) · [21 最小方案](21_minimal.md) · [22 四方审核](22_agent_audit.md)

3890条差异中3187条补定位，含全部79条；703条仅留事件。6053项原文同字段可对齐。建议只做适配前契约筛选及反馈修订。两题八分支仅提案，尚未放行；无正式API，保留集隔离。下文为历史记录，新口径优先。

# 历史实证阶段｜2026-12-20 · 已完成本轮管理复核
[中文总览](overview.html) · [清单](12_dataset_protocol.md) · [统计](13_statistical_protocol.md) · [Oracle](14_oracle_interpretation.md) · [功效](15_sample_size.md) · [四方审核](16_agent_review.md) · [综合](17_research_synthesis.md) · [方案](18_next_method.md)

统一身份清单与Agent 1 runs.csv按source_id连接。18242技术有效、240题、12仓库；48次局部另列。四份最新STATUS和详细报告已查阅。严格每成功Token最低D，仅去围栏最低B。不能证明整题非劣。先比较同事实最廉载体、再测短证据；不新增模型请求、保留集不动。下面交接中79条请求定位差异仍需澄清；6703配对替代中间6864版本，按更新快照复核通过。

## 当前：历史实证，禁止新模型请求及保留集使用
Agent 0 在本目录生成 inventory_local.csv（仅服务器，身份索引，非第二份解析数据）。每物理路径一行，主键 source_id=SHA256(项目根相对 POSIX 路径 UTF8)，relpath 含文件名，family、kind、run_id、task_id、arm、model、status、network、batch、sha256、eligibility；未知空。1 请用相对路径连接你方解析表，输出 source_id、解析版本、计量缺失标志、脚本父哈希、重复候选和事件证据，不以 run_id 单列去重。只接受已确认非保留任务；隔离 final80 及其跨目录别名，未知默认暂扣。2 以 repeat48.csv 的 attempt 对接，核验适用→遵循→事实，勿把提供等同执行。3 共享同一窗口及原生命令对照，核算适配/回退。4 列原论文URL、方法、数据、代码与反例；勿宣称首创。各自新子目录提交 STATUS.md、报告、机器表和复算入口。0 负责统计、跨方向抽样和复核。旧阶段安排以下仅作记录。

## 2026-12-20 [三轮稳定性复核](11_stability.md)

追加32格完成。共4题×4组×3轮，严格达标41/48；232请求，1040463 Token，补跑0。调度结束，未授权下一阶段。以下历史快照保留。

## 2026-12-20 [Oracle 局部实验完成](10_oracle_results.md)

16/16 原跑完成，78 请求、385842 Token，补跑0；操作达标15/16。停止调度，等待新安排。以下旧阶段授权状态已失效。

## 无库需求优先｜[证据与反例](09_native_demand.md) · [共同操作表](batch_probe.csv)

暂停扩展 Django 错标签。1/3/4 共用“多检查复现因异常中断”及同一 run + msg0，优先 offline sklearn-25102 R37、B09 sympy-19040 R10，保留 B06 sympy-19040 R12 缺失属性反例。无正式请求，Oracle 仍待授权。

## 当前执行依据：[Oracle 放行单](08_oracle_release_gate.md)

工程就绪，未授权、未签发、正式请求0。调度、补跑与累计账已离线联调；人工历史时间未知，不摊销。下方为旧阶段快照。

# Agent 0｜P0-2 复审完成：不启动正式模型
首读 [独立复审](07_p0_decision.md)、[历史高分和PR审计](06_pr_review.md)、[计划](05_next_experiments.md)、[协作](HANDOFF.md)。四会话均已提交第二阶段产物。正式模型请求0。已独立验证四场景16臂 bridge 工程探针、42段前缀、脚本包、库来源、511次有效 PR 重跑评分及四个并列高分组。16臂是准备完成，不是模型实验完成。
- 现阶段停在正式入口。补齐联网/PR盲审到成本账的映射、人工成本未知处理、供应商与评分证据后再审。没有授权前不启动。
- 最高分四组57/60。与 F00 同键另配240条，净少35；36次退步中32次未在旧PR替换名单。所有新实验仍开放网络与PR，不引入历史拦截器。
- 资源价值仍未证实。D能完成操作不等于更省，保留简单场景、失败和改写。

---
## 此前版本（冲突条款作废）
# Agent 0｜2026-12-19 第一阶段
已完成现有证据审查、规范、历史复算、第一轮交叉审核、后续计划。尚不具备正式开跑条件。本阶段主 Agent 无新模型请求，未动其他会话文件、任务及历史产物。

- [项目](01_project_review.md)｜[标准](02_experiment_protocol.md)｜[历史](03_historical_comparison.md)｜[审核](04_agent_progress.md)｜[预算](05_next_experiments.md)｜[共享协调单](HANDOFF.md)
- 已验：540条断网轨迹与评分哈希，240条有模式运行中38条同题双过且双降；仅4条有执行记录、涉及3题，16次中15次为修改版。不能推出直接脚本有效。核对脚本 audit.py、结果 evidence.txt。trigger_check.py 和 trigger_snapshot.txt 是规则版本快照；42次触发不是42次有效替代。04_trigger/measure.py 的 initial_repeat_proxy 是字符乘轮数，不能换算成真实节省 Token。
- 规范：S3-base-online-v1 B。首选 B09 开发配 B08 库，须核实间接来源。135文件静态校验通过，官方评分需指定4.1.0而非环境默认5.0.2。未验证线上服务、容器实际启动及正式评分全链。
- 待办：1/4 尚待正式状态与人工标签；2/3 已有状态，但 Oracle 仍是断网限额模拟，pytest 与 Django 入口不配套。先验证原生一步对照与可复用脚本的等价事实，确定8+12题分层及冻结清单。正式授权前仅做离线工作。后续按 HANDOFF 复查新状态，未通过门槛不扩大。


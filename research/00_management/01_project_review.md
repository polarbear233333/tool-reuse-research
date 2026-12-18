# 项目审查｜2026-12-19
目标是同等解题质量下同时降低总 Token、模型往返与墙钟时间。六份计划已读，01–05 正文均逐字包含在 00 中。00 的本机 CSV 链接不是服务器证据；以下用原始文件复核。路径均从项目根算起。

## 一次任务如何运行
1. 开发/建库与评测分开。script_reuse_restart_20261118/campaign/three_iteration_v1/batch_XX 下开发 jobs、冻结 library/variants/iteration_bXX_v1 的脚本、模式及共享能力索引供后续评测。方案三固定评测直接读冻结库，不重新调用强模型建库。建库成本另列，不能据在线成本声称全系统省钱。
2. 参考 deliverables/short_pattern_20261214/scheme3_online_uncapped/launch.py:16–88。它链接 scheme3_fixed60_20261127/base 的 harness、legacy_snapshot、configs、data，读取历史 agent.yaml，按组修改参数、路径和提示，生成作业并校验配置哈希。它按旧失败记录筛题，不能直接用来跑新的公平对照。pipeline/scheme3 指向更早的 scheme3_20261126。
3. budget_recovery_v2_20261123/run_one.py:5–30 读取 Catalog，写 snapshot、agent.yaml、REQUEST_POLICY，拉起 harness.entrypoint。后者注册 ReuseEnvironment、补入 SWE-bench 环境工厂后进入 minisweagent 单题入口。子进程耗时含启动，不含调度队列和独立评分。completed 可含格式退出，并不代表提交或通过。
4. 基础版 harness/runtime.py:37–65、173 起：首轮前如存在前序诊断文件会注入，因此新题须置空；非 none 会先自动 search（flat 列目录）。v3 只取消自动注入模式，**脚本候选仍进入历史上下文**。执行时先规范命令前缀、分派 demand_command，再处理运行请求和普通命令。结合 events.jsonl、outputs、adaptations、trajectory.json 判断展示、复制、运行、实际证据和后续使用。
5. finish.py:66 起绑定评分源码；score_phase.py 读取提交、按补丁哈希检查评分缓存、生成预测、调用官方评测。缺补丁与评分故障不同。最终按题配对，保留原跑和审计记录。

## 代码差异
- 一：pipeline/scheme1/harness/runtime.py:53–57 分别请求脚本和行为模式。二：pipeline/scheme2/harness/runtime.py:90 的 operation_hybrid_strict_v2 将操作级检索引入联合召回。不能仅凭系统文字相同认定输入相同。
- 三 base：operation_demand_v3，demand_runtime.py:38–62 隐去搜索结果中的模式 ID，另用六字段操作请求；demand_retrieval.py 兼容旧 triggers。guided 与 base 的 harness 目录除缓存外差异在 demand_runtime.py、three_batch_start.py、three_batch_evaluate.py。关键是 guided 在命令分派前调用 guided_interface.handle，在搜索结果增加可选提示，describe --guidance 返回详情及至多一条关联指导。两边都有 guided_interface.py，文件存在不代表启用。合并请求不等于自动触发，也不能推断模型少了一轮。
- V04：resource_reduction_online_20261207/variants/V04/harness/batch_runtime.py:79–115 先规范全部输入，再顺序执行至多 20 项并汇总嵌套结果。已有失败判断；新机制须证明由中间结果动态生成下一步参数。短卡、固定规则和语言先验改的是展示或决策线索，不等于脚本执行。

## 实际问题
方案三固定评测 README 的 5400 是两线九批五组全展开，PLAN 的 4380 等于两线各九批四个有库组加一份60题共享基线（不能凭计划认定完成量）。断网另一个计划 2220，实际仅核验 540。历史提示文字与硬预算错位见 03。脚本名称也不能说明最终功能：四条双降样本全部复制过脚本，事件中有 15 次 adapted_package_loaded、16 次 execution_finished；其中 Sphinx BASE 首次、pylint 第三次返回码均为 0 但 covered=false。应查事实覆盖，不能把进程成功当验证成功。

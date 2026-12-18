# 统一协议｜S3-base-online-v1 B
沿用 docs/research/EXPERIMENT_STANDARD_v1.zh.md。优先于计划 05 的断网建议。下列约束适用于新完整任务；Oracle 的差别仅限局部快照、工具干预、终点和计量窗口。禁止将局部目标判定当官方解决率。

## 冻结与隔离
- 基础代码采用 01 所列 base。项目根执行 python3 docs/research/verify_protocol.py，135 文件及评分提交本次通过。使用 docs/research/protocol_v1/defaults.json；再按 none/with/without 执行 python3 docs/research/verify_protocol.py with 作业.json 等。核查的是模板和部分预算，不覆盖全部参数。保留模板 B，不保留 40 步文字。记录最终消息哈希，禁止注入历史答案、诊断轨迹或额外指导；实验变量逐字段登记，需改变模板的分支独立版本化，不能跳过校验冒充 B。
- 主库 script_reuse_restart_20261118/library/variants/iteration_b08_v1/original/manifest.json（236 条脚本、85 模式，含历史条目，不等于均可见），同目录上一级 shared_capabilities.json SHA256 7eff69f41dede107cee5b297f241b2da407b6aafdd1e1497e6a25a2374df0b53。B09 仅独立跨库复核（269/97）。脚本源文件哈希全匹配；库及题单完整摘要见 evidence.txt。新脚本单列增量、冻结实现、依赖、索引、缓存和生成来源。R1 原版有模式，v3，脚本 top5、模式 top2、5000 字符，ReuseAgent/ReuseEnvironment。R0 同底座，none，禁用库及模式。R2 不得暗改非处理参数。
- 开发：B09 development.jobs.jsonl 去重20题，配 B08 库。四套题 ID 两两不交。按 manifest 的 source_task_ids 和模式 evidence.task_id，B08 库命中 B08 开发11题、B09开发0题，B09库命中两批各11题。不可使用同批建库后的开发题作无泄漏证据；零命中仍须查间接来源。开发题只用干净任务描述；生成独立官方评分子集，核对 base_commit，不能误传 tracking60。
- 跟踪和最终分别固定 budget_recovery_v2_20261123/datasets/tracking60.json 与 final80.json。两库对二者显式来源命中均0。前者仅冻结后追踪，后者方案锁定后一次评测，历史已用过，不能称全新盲测。两文件含金补丁及测试，评分端独占，禁止拼入提示或工作容器。
- 同题从相同镜像 ID、干净提交和依赖开始，独立可写层，/testbed，解题显式 bridge，记录实际网络。180 个预期 Docker 标签均在本机，未启动容器核验内容；不能以标签代替摘要。磁盘检查时剩328G、使用91%，并发前复核空间和其他任务负载。禁止自动清理共享缓存。

## 调度和评分
模型 openai/deepseek-flash，temperature=0、parallel_tool_calls=true、drop_params=true、请求120秒、工具60秒、连续格式错误阈值3。step_limit、cost_limit、wall_time_limit_seconds=0，删除三种 max_*tokens 输出上限。记录服务端实际模型、可用指纹、重试、缓存和 UTC；别名不保证后台版本。并发全局15槽，种子20261219，按题分块轮换各臂次序、均衡分槽；全组同期新跑。登记依赖、镜像、题单、处理差异、验收和停止规则后才允许启动。

.venv 当前 mini-swe-agent 2.4.6、litellm 1.103.0、docker SDK 7.2.0、swebench 包 5.0.2。评分必须像 finish.py 那样设置 score_phase.CODE 为 pipeline/evaluation/swebench-v4.1.0 绝对路径并通过 PYTHONPATH 优先加载；已验证模块解析路径及干净提交 726c5461e2ef52d83cf1ea2107870a8bb3328d57。每个评分进程 workers=2、timeout=1800、namespace=docker.1ms.run/swebench、cache_level=instance。保留 run_id、attempt、trajectory 哈希、patch 哈希、官方 resolved/error。无补丁未通过，评分故障只重评原补丁；基础设施失败记录后取首个有效完成，正常失败不择优。
联网不限 PR 搜索。事后按命令、输出、补丁和时间线审计，不因浏览就剔除。确认直接采用才可同条件补一次，开放原跑主表不改；另报补跑、重复采用、剔除受影响题全配对敏感性结果及额外成本。

## 统一账本
每条 extra.response.usage 全角色输入加输出，推理已在输出内，缓存另列不重复加，含格式错误及可见重试；缺失记未知。API 以 model_stats.api_calls 为主，同时记录实际请求、响应数与失败；一个响应多命令只算一轮。整题墙钟为 run_one 子进程启动前至退出，含初始化、工具、重试，不含排队和评分；另报调度至评分延迟。cepd_resource_ledger.py:96 的时间戳跨度不能替代墙钟。记录脚本重复输入量、查询至有效证据、适配/回退、重复验证、工具与模型分时；无逐次请求则仅报字节代理。按题报告全样本均值、中位数、配对差和胜负；同题跨批先聚合，按题重采样给95%区间。失败和无触发也进分母，另列同成功子集。

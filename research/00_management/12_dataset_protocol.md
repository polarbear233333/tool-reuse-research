# 历史数据身份与使用协议 v1｜2026-12-20

唯一连接清单为服务器 research/00_management/inventory_local.csv。由 [inventory.py](inventory.py) 从项目根生成；本版已交付1/2/3，不在分析途中重建。下次扫描先换输出版本，按 source_id 和内容摘要外连接，保留删除、变化、重复、缺失记录。公开 [目录汇总](inventory_summary.csv)、[独立抽样](identity_sample.csv)，不公开原始输入、完整路径、模型消息、提示、密钥或受限数据。

## 账目

筛后21911条轨迹/事件路径；18568条身份可核（18520完整任务类轨迹文件+48局部，含失败、试跑和未完），241个不同任务标识，18568个不同文件摘要；不能据此假设18568次独立实验。归档3343条无可靠任务身份，quarantine，不读正文。另有454个无同目录轨迹的快照、22730条潜在来源/修订路径、3365个索引类文件，均非运行分母。未展开压缩包、非标准文件名和外部目录，不能宣称全部强模型调用已覆盖。路径初扫22219未做别名隔离，不能作分母。

|历史入口（项目根）|身份可核轨迹及用途|
|---|---|
|script_reuse_v2_20261111|3318，方案一相关及早期对照，路径批号01–09：721/320/320/320/320/320/320/320/335，另22无批号；不可全作正式方案一|
|script_reuse_restart_20261118|2469，方案二相关，重启版 B05–09、试跑、短卡及对照；short20261214-test 360、rep20 120、shortindependent B08/09各120；以 deliverables/short_pattern_20261214 的 RUN_PROTOCOL、job_specs、fixed_rules、language_priors、历史索引映射长卡/短卡/固定规则/语言先验，不将历史引用重复记账|
|scheme3_fixed60_20261127|4650，base 2355、guided 2295，B01–09；共享无库由 SHARED_BASELINE 回链，不按缺格补零|
|scheme3_threebatch / scheme3_offline_rerun|35开发诊断；540断网（共用60基线，见03）|
|budget_recovery_v2 / ablation_legacy|1288预算恢复（旧1035、新233、共享20），900历史消融；恢复前后分层|
|resource_reduction / resource_reduction_online|1460/740，V01–06，在线正式720与额外路径分离|
|resource_iteration / expanded / online|96/384/480，R00–03各240；仅这三个目录判定R系列|
|pr_recovery_and_fusion / exact_prompt_replay|1504=variants 972+pilot 2+recovery 530，F00–03含试跑；另351精确回放；原跑按06的映射，511个替换不能抵消530次实际成本|
|deliverables/short_pattern_20261214/scheme3_online_uncapped|305，B/E各120，另65为选择子集|
|research/00_management/runs|三个批次48个 events；物理 attempt 唯一，不能按重复的16个 run_id 合并|

## 连接及准入

- source_id 为相对文件路径 POSIX UTF8 的 SHA256；sha256 为文件字节指纹；run_id 是逻辑标识，1514行空，不能单独连接。family、batch、variant 来自目录线索，不代表实验身份；config_sha 为配置文件字节或局部协议摘要，不跨格式比较。Agent 1 负责解析事实表；2/3消费同键。任务键须再核仓库、基线提交和题面版本，重名冲突暂扣。
- 只在身份已确认范围继续。读取 final80/jobs.jsonl 仅取80个留出ID作排除表；目录名、规范化别名、快照匹配均排除，未读留出轨迹或评分。无身份、压缩备份、未知来源不能准入；强模型混合文件在逐项排除前只登记路径。跟踪集已被反复查看，不能称独立验证。
- snapshot arm 计 original 9929、fine_split 2518、merged 2545、none 1669；真正曝光还须验 manifest、policy、模型首轮、运行事件和 mutation。原版不等于无库。长短卡需按实际文本哈希核对。显式配置 none 2480、bridge 2898、未知13190；bridge不证明访问，网络未知不得填在线。status completed 18376、submitted 48、blocked_billing 85、billing 12、failed 37、running 10，快照不是官方评分。
- 强模型溯源从 campaign 的 strong_reviews、weak_sources、library manifest、revision/curation、review.json 连接任务→输入轨迹摘要→生成/复盘响应→父子脚本摘要→冻结库→实际装载。生成、人工审查、重写、离线构建分别计；缺供应商凭据链不推定作者或费用。
- [抽样程序](identity_sample.py) 每个非归档整题家族按 source_id 排前10，共150条，任务和哈希核对通过；145条调用数及用量完整，另5条均为 threebatch 失败，有1次计数、0条返回，不可记0成本。抽样用于查错，不估计发生率。


### 解析表交接
身份层唯一连接 01_benefit_analysis/large_scale_study/runs.csv（L1）；不要把中间 manifest.csv 叠加。18520整题类扣迁移120和其他158，技术有效18242，240题12仓库，网络未核12977、bridge 2805、none 2460，缺缓存332、墙钟4、评分751。缺失不可推定，详见 L1 缺失列。另有8条未索引线索（6个换行目录及2个 smoke）不纳入。短卡正式表720条按引用去重，A/B不是新增运行。术语：技术有效仅表示有完整调用账，并非成功，超限也可技术有效。

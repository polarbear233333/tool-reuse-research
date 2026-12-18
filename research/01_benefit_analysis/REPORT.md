> 第二阶段请先读 PHASE2.md 和 HANDOFF_234.md。当前 candidates.json 为 B09 × B08，本文 B01 仅保留作历史诊断。

# 方向一｜脚本究竟替代了什么
2026-12-19 · 第一阶段，离线读档。编号见 goals.csv，N 是同题无库，R 是从 1 数的响应轮。路径均相对项目根，官方评分路径保留原值。

**优先验证实际插入批长 O06，其次是无效主键消息 O07。** 前者能把建模、mock、调用与纠正取值方式收进一次执行；后者只在允许模拟查询时成立。跟踪集四条亮点证明了脚本能产出被使用的验证事实，但没有一条能证明现成脚本在相同状态、相同验收范围下净省多轮。不要把整题差值当脚本收益。

## 数据边界与复核
以 OFFLINE_RERUN_ACCURACY_20261208.json 中 scheme3_offline_rerun 的有效 ID 为入口，逐项对比实际 trajectory.json SHA256、提交文本 SHA256、snapshot 身份和完成状态、official_by_run_id.json 的 resolved 与补丁摘要。沿用历史官方判分，未重新评分。540 个运行每个一次尝试、均见 offline_network_verified=none；60 个 N 被八组共用。排除未齐批次和在线实验。开发集 pilot 仅用于操作取证，绝不并入分母。没有依赖计划中的 Windows CSV。

检查 scheme3_offline_rerun_20261207/variants/BASE/harness 下 experiment_runner.py、experiment_report.py、demand_metrics.py、library.py 及 jobs.jsonl；按所有 extra.response.usage 的 prompt_tokens + completion_tokens 加总，缓存不扣减。17,439 次响应与 model_stats.api_calls 逐运行相符，17 次存于 user 消息；只算 assistant 会漏 G1 django-13551 的 8,002 及 G2 django-11099 的 15,745 等。每轮可多命令。快照 elapsed_wall_seconds 是启动求解进程前至结束的 monotonic 墙钟，含进程开销，不含后续官方评分和排队，不是消息跨度或纯模型耗时。未计不可见供应商内部重试。

响应 model 均为 deepseek-flash，配置 deepseek_weak、step_limit=0、输出 provider_default。这不证明后端版本、缓存、并发和时段一致。B/G 分别 BASE/GUIDED，w 表示有库无模式。批1与批2分别为 reuse_pilot_b01_v2、iteration_b02_v1 的 original，18 与32个可执行入口；已核 manifest 和入口文件哈希，未验证整套依赖镜像。不得将跨批差视作提示词单因素效应。

|组，每组60|通过|相对N新增/丢失|Token/题|API/题|秒/题|双方过且Token和API降|再要求秒降|
|---|---:|---:|---:|---:|---:|---:|---:|
|N|47|—|696190|24.47|112.00|—|—|
|B1|45|2/4|1089329|30.58|145.72|8|8|
|B2|46|1/2|1183536|31.82|150.01|8|8|
|G1|47|1/1|1204313|34.07|177.20|11|6|
|G2|48|3/2|1061336|30.43|142.78|11|9|

G2 多解1题但换掉2题，平均多365,146 Token、5.97轮、30.78秒。按 N 的每轮均值固定，新增轮次约占17万，其余约19.5万来自平均每轮变贵这一算术余项；输入差约359,230，输出差约5,916。无法指定其中多少来自脚本说明反复进入上下文。仅双方通过的179对中，配对差中位数仍为 +156,134、+5轮、+25.63秒。四个 w 组各通过45/46/45/45，均值见 summary.csv；32条双降中仅B2w sklearn-10297有执行（4次改写，1次未覆盖），不并入主分析。

|有模式分层|总数|双方过|双降|双方过的配对差中位数 Token / API / 秒|
|---|---:|---:|---:|---|
|执行|98|77|4|+311202 / +9 / +31.96|
|无执行|142|102|34|+52889.5 / 0 / +18.49|

分层由求解路径决定，长题本就有更多机会触发；同一基线反复比较，不能当独立试验，也不能说执行导致差值。34条逐一检查 commands 的 source/copy/run、reuse-copies、REUSE_INPUT、reuse_assets、entry.py 及事件，没找到复制手跑证据；仍有候选返回、模式展示，不能排除自行实现。unmarked.csv 列出可能写文件或内联代码的轮次供追查。

## 四条逐一核查
下列 Δ 均为整题有库减 N；每一条都有改写。步骤表只累计指定响应的全上下文成本，不能抵减为净节省；跨窗口可重叠，空侧零表示没有对齐，不能解释为免费。

* **Sphinx-10323 B1**（−1,311,955 / −22 / −93.63秒，#1、3）。django_trim 原本测 Django 文档裁剪，R10改为实际 LiteralIncludeReader。R11入口成功却 JSONDecodeError，R12绕开入口，R16五例只过二，R17修改，R18六例过五，R37才全过。N53已能直接看 prepend/append 的缩进，N58追加确认。两边40项回归均原生一轮（N55/B25）。批量断言有用，不能把矩阵扩充、代码修改和重试都算成被替代。
* **同题 G1**（−1,188,327 / −23 / −7.86秒，#2、4）。同一父入口，非同一现成程序。R7已有独立复现，R22–25查源、复制、构造四例，发现两个失败，R26修改，R27五例全过且并行原生40项。N16–21、36–43有缓存、版本历史等探索，两边实际路线不同。B2/G2未执行也分别少23/33轮。同入口反例 G1 django-11099 R7同样空结果，R8–10手动诊断恢复，整题多19轮。
* **Pylint-7277 G2**（−373,526 / −8 / −70.02秒，#5–7）。N21同轮做直接检查和目标 pytest，N22验证 runpy 注入路径。G2 把 Django runner 改为三类探针，R13一次返回 direct_check、pytest_node 1 passed、runpy_repro，执行端有二轮合一轮的迹象；计入R4–7失败重搜和R9–12准备则九个相关响应166,245 Token，对照两轮77,249。R15回退后哨兵未保留，R18又写矩阵，R19两项通过但 covered=false，R20额外跑 runner 文件，R21复验。N24两节点三项不能和R19直接相比。B1 R6、G1 R6/8、B2 R15均直接pytest；三组未执行也少20/19/9轮，公共点是定位修改路径函数并定向验证，N6–19的大范围探索不是 runner 实现的功能。
* **scikit-learn-25102 G2**（−443,932 / −1 / **+45.46秒**，#8–9）。R12检索、28查源，48–51复制重写 xarray 探针。R52返回 identity、modify、select，但选中 other/cat，R53调整，54确认 small/cat 的 float16/category。R55明确据此转向 helper，56确认列表、映射、单 dtype 和 DataFrame；R57转原生测试，62再次合批。N35已输出选择列后断言报错，N36查 scaler，37–38调编码器。不能说脚本替代了整个调试段。该入口全样本仅此一运行，缺独立反例，不能外推。

## 库的取舍与反证
execution.csv 按 request_id 对齐 events 和工具原始返回，1,157次均找到响应轮。主组605次中365直接、240改写；527次成功且 covered，68次成功但未覆盖，10次执行失败。协议成功、覆盖、有效事实、模型采纳和净节省是五个不同判断。路径带 run-adapted 也可能未实改，按 execution_started.reuse_kind 计。不要套用其他实验的适配比例。

triage.csv 用全部480次有库运行筛选50个版本入口：29未观察、4高潜力待验、11条件待验、6低优先。规则见 verify.py：批插入、注册及关系构造特定入口按机制优先；已知标签runner、trim、至少四分之一执行失败者降级；其余观察项待验。它是筛查规则，不能给未观察者判低，也没有已确证普遍高收益的入口。脚本共现时 win 可重复，禁止相加。

1. **现成操作替代**：#11 N9与B1 django-13363 R18同跑79项，一轮换一轮，18,392 对25,957 Token。此前 R13失败，R14原生已得42项，R17又跑42项。已知标签直接用原生命令。B2同题 R7猜类错误，R8仅跑日期一项，N4一次两项。计划中描述的报错链不能拼成这条轨迹。
2. **查名后运行有条件**：G2 django-16569 R4 discover 与 sed 同轮均找到方法，R5跑1项；无法判定靠哪条。B2 django-15987 R19应用未注册，20 grep，21四命令一轮，27原生跑57项，N15模块也是57项。可优先封装静态查名、唯一性检查和执行计数；已知名称、多个歧义项或原生一轮足够就跳过。B2w sympy-13480 R12、15输出合约连续失败，先修解析。
3. **高潜力是消除中间判断**：G1 django-12325 的关系探针覆盖不同父链接顺序和缺失配置，但仍多47轮，说明构造复杂并不自动省。开发题11951更有力：N7/11错用 call.args 得到四个4，R12查结构，13用 call[0][0] 才见3/3/3/1；pilot R4看到5/5，R6改后得到3/3/3/1并验证较小请求。13933 N6–9查配置建库，pilot R6/8直接给改前后错误消息。两例均有接口或输入差异，#18–19仅作潜力证据。12155原生R8一次完成六项，pilot反复复制后才完成（#20），是反例。

## 给 Agent 2
candidates_b01_archived.json 为数组，8个操作来自5道 dev_batch_01 题，全部以无库前缀为起点。历史开发配置40轮，非跟踪组条件，且脚本可能由同批轨迹提炼，只能做机制开发。O01–02已知标签对照；O03–05查信息，尤其核实导入失败和返回粒度；O06–08构造。先试O06、O07，再用O08检验简单矩阵是否仅增加开销。另有待开发场景：12155 N9缺 admin_docs，10缺 admin，11才得到渲染标题，现有 trim 不处理，勿当现成候选。

每条 before_turn 从1计，message_index_zero_based 指该响应，历史只取此前消息。先审前缀，离线安全重建文件、改动、依赖和临时状态，不能直接执行历史命令。14376仅用开头，后续有联网记录。所有 ready=false；参数契约通过不代表运行通过。无法还原则在开发题另建同等起点。A只给目标与公共输入，B加 guidance_BC，C再给冻结调用；args 中任务线索三组共享，尤其O08六组样例；禁止投喂 evaluator_only、参考轨迹和答案。相同镜像、模型参数、预算、并发、断网，随机同期交错。逐分支保留未调用、失败、零测试及重试，从首个新请求到验收计真实秒数、全量Token及API。只在等覆盖下C优于B及A才进入完整任务；完整任务重新看官方解题得失。

## 复现及证据定位
在项目根运行 bash research/01_benefit_analysis/reproduce.sh 。只读历史文件，覆盖本目录生成的 CSV/JSON。用项目 .venv 的 Python 和 jsonschema；依赖原机评分索引绝对路径。audit.py 重建 runs、pairs、rounds、events；evidence.py 生成 summary、execution、library、unmarked；goals.py 重放人工标注窗口，anchors 记录原输出列表摘要；candidates.py 重建开发清单；verify.py 校验并生成 strata、triage。inspect_cases.py 与 dev.py 只读辅助。分类与验收是人工判断，复现的是取数和已标注窗口，不是自动语义判定。

按 group + task 联 runs.path/trajectory.json、events.jsonl、snapshot.json；rounds.msg 为零基消息下标，turn 为一基响应。events 与 execution 通过 request_id/request 连接。goals 使用任务尾号与分组，anchors.path 直接定位；pilot行的N特指同题开发无库。raw_output 长度不是Token，reuse/execute/copy为命令字符串线索而非执行事实。局部表计完整响应开销，非脚本独占；未从历史推算精确局部秒数、反复输入的脚本Token或模型因果节省。

例如在本目录用项目 Python 只读查看：
```python
from inspect_cases import detail
detail('G2', 25102, [52,54,56,62])
from dev import dump
dump(11951, [7,11,12,13])
```

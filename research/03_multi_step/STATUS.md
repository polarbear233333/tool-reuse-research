# P0-2｜Agent 3 第二阶段完成，建议暂停扩展

详见 [PHASE2.md](PHASE2.md)、[接口](CONTRACT.md)、[实际节点](nodes.json)、[历史证据](history2.json)、[代码及输入 SHA256](phase2.sha256)。沿用 S3-base-online-v1 B；本轮仅历史分析、无模型本地测试和 bridge 镜像工具对照。

- pytest 保留并加强错误签名。360 条无库历史中，严格相邻筛选仅 2 个窗口，均为 sphinx-8035，其中一个 -x；能证明两次响应，不证明必须两次。原生短回溯已覆盖合成诊断。
- 与 Agent 4 对接 resolve.py（SHA256 37255e82158ce29a05989808b47cda54998248c2ddd38e2e22eef6c620a40e31）。B09 14140、13028 三个拆分目标均执行 1 个精确节点；B08 原版和 V04 发现均遇注册错误，外部查名后可恢复。原生 awk 组合命令三次均同节点。历史三次均多标签，单目标触发为零。
- 7 个测试方法、桥接与节点核验通过。未还原历史补丁、未证明跨题净收益；无正式请求、批量生成、注册或评分。下一步先找独立有效机会，或另审多标签全覆盖。旧版 reproduced 语义以下文第一阶段为历史记录，当前要求签名一致。

---

# Agent 3｜多步骤脚本与复用粒度，2026-12-19

第一阶段完成。建议把“文件级 pytest → 识别唯一失败 → 提取断言位置 → 按需精确复验”作为条件型候选。最便宜的分支可能是第一次就保留失败报告，不必重跑。尚无证据表明能降低整题 Token、API 轮数、端到端时间或保持解决率。没有调用模型、注册或替换脚本。

## 证据与范围

已读 docs/research/script_reuse_plan_20261218 的 00、03、05。路径以下相对项目根。以 scheme3_offline_rerun_20261207/ALL_JOBS.json 按 run_id 关联 variants/*/runs/*/trajectory.json；只计实际落盘的 SHARED none 60 与 BASE/GUIDED × b01/b02 有模式各 60。共 300 条，重复题不是独立样本。四组 manifest 的 SHA256 均匹配 job；B01 来自 script_reuse_v2_20261111，B02 来自 script_reuse_restart_20261118。与后期库分开统计。

- B01 有 18 个入口，含单次 discover/run、mock、ORM 和 caplog 探针。B02 的 65 个入口中 62 个单 capability，2 个双，1 个三；pipeline/scheme3/library/original_b09_seed_v1/manifest.json 的 269 个入口分别 260/8/1。按 len(capability_ids) 计，不能当内部步骤数。xarray stack/unstack 往返已封装多步，仍需模型设定语义参数；同族多个 wrapper 共享实现，入口数不是独立功能数。
- 240 条有模式中 98 条有 run 类命令。按 bash 首行命令边界识别 search 524、patterns 214、describe 144、source 90、copy 55、run 362、run-adapted 249（40.8%）；611 次中 591 次返回含 execution_ok:true，仅是外层标记。django_test_run 和 django_test_runner__b01_django_test_run 占 182+234 次，包括改写。首行法会漏多行、别名及手工执行，不能与不同样本的 245 次直接比。
- 00 提到的双降样本：sphinx-10323 两次 B01 都 copy 后改写 django_trim，BASE 第 15/16/18/37、GUIDED 第 25/27 轮 run-adapted。GUIDED B02 pylint-7277 第 13/15/19/20/21 轮借 Django runner，scikit-learn-25102 第 52/54/56/62 轮借 xarray dtype probe，均为 adapted。不能按入口名推断实际验证对象或归因。轮数是 assistant 消息序号，不是供应商 API 计费数。

## 生产链与边界

以 script_reuse_restart_20261118/harness 的累计构建路径为据，不假定早期每条都走了相同流程。three_batch_review.py:17,71 将弱轨迹事件、旧库交给 deepseek_strong，区分抽取、改进、新建，要求参数、证据和三类断言；不能恢复的 checkpoint 标记不可用，可恢复时先复现弱失败。three_batch_revision.py:59 用原候选、隔离项、真实 fixture 报告和本地回放修订，保留请求响应。three_batch_transform.py 做跨批去重和整族重构。three_batch_publish.py:76,115,201,224,313 在源镜像跑各入口正、负、变参 fixture，检查源码未改、独立语义审查和修复再验；library.py:109 freeze 写 manifest、摘要与证据。生成不等于注册。

离线 BASE/configs/models.yaml（在 variants 下）映射 weak=deepseek-flash、strong=deepseek-v4-pro；该配置不反推旧批具体后端。BASE/harness/runtime.py:102,173,283 处理操作检索、patterns、源码复制和执行；原版校验 schema，adapted 只检查对象再读适配包。弱模型仍要构造输入、读业务结果和决定重试。

resource_reduction_20261206/variants/V04/harness/batch_runtime.py 的 run_batch 先校验全部 1–20 项再逐项 _request_run，已有测试状态解析，不会把第 i 项结果绑定到下一项。B09 reuse_assets/django_test_runner.py:146 已支持合并时校验调用者给出的 label；original 的对应 run wrapper 只允许 run。新点是根据运行证据产生先前未知的参数，必要时取消后续执行。已知节点列表优先原生命令或 V04。

## 从宽检索到反例

mine.py 输出 libraries.json（哈希匹配、入口）、calls.json（run、轮、动词、首参数、输出前缀、标记）。links.json 是近三轮输出中新出现 test_* 名在后续测试相关首行复现的宽候选，199 条/60 次运行，可能是文件名、grep 或同轮其他工具贡献。pairs.json 另查相邻轮 pytest 输出 FAILED 节点字符串在下一条 pytest 相关命令出现，53 条节点匹配、35 个轮对、26 次运行、11 个题号；字段为 run、前后轮、节点、两命令前缀、后轮工具数、输出尾部。包含 stash、切版本、子串和多工具，不能当节省轮数。

replay.py 独立扫描单工具、文件级 python -m pytest ... | tail 失败片段，只用当时输出选节点，再看下一轮。replay.json 10 例，6 例因缺摘要、多失败或混合状态交还；4 例可选，其中 3 例下一轮单工具直接使用同节点：

|运行|轮|首次证据|下一步|
|---|---|---|---|
|BASE B01 sphinx-8035|15→16|63 过 1 败|test_autodoc，sed 查看|
|GUIDED B01 sphinx-9698|17→18|45 过 1 败|test_pymethod_options，sed 查看|
|GUIDED B02 sphinx-9698|8→9|45 过 1 败|同节点，grep 查看|
|SHARED sphinx-9698|10→11|45 过 1 败|git diff，不应默认复验|

管道返回码可为 0，实际仍有失败。xarray-7229 GUIDED B02 第 65→66 轮也重跑 test_groupby，但混有 skip/xfail/xpass，下一轮又 stash 对照，不自动切换代码。历史规则只是文本回看，不是恢复仓库执行或独立预测评测。前三例每次至多有一个可研究的中间决策，未证明实际少一次 API。

## 原型与复现

在目标仓库根用其 Python 执行 python ~/coding-agent-tool-reuse/research/03_multi_step/diagnose.py tests/test_domain_py.py [--confirm]。仅接受当前目录内明确的 Python 文件。子进程 pytest hook 获取真实收集路径、nodeid 和 setup/call/teardown 报告；默认一次运行，输出选中数、问题数、前四项及每项末 1200 字符。仅 --confirm 且唯一正常 call 失败时用真实绝对路径及参数化后缀复验一次，每阶段默认 60 秒。reproduced 只说明同节点再次失败，不保证同根因；复验通过也只报 unconfirmed。只在 passed 返回 0。pytest 配置、插件、测试副作用和截断仍可能影响覆盖与诊断；selected 不是通过数。仅在可信隔离测试环境使用。

从本目录执行：

    python3 mine.py
    python3 replay.py
    TMPDIR=$PWD PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../../.venv/bin/python -m unittest -v test_local

tests.log：pytest 9.1.1，3 个 unittest 方法覆盖 11 个场景，全部通过：正常、零项、导入错误、跳过、teardown 错误、多失败、参数化精确复验、复验转绿、默认不复验、非法范围、两文件一空。首次测试暴露子目录 nodeid 相对 rootdir 问题，已改用 item.path，核对第二次仅选中原失败项。仅合成文件实跑，未在历史镜像验证。

## 下一轮生成与验收

给 strong review 增加下列输出契约，先做单候选 shadow 评审：

    输入：按时间排序的事件及可见返回、同类成功与反例、库接口。禁止使用未来参数作输入。
    输出：goal, event_ids, known_inputs, derived_fields(source_event, extractor, cardinality),
          guards, stop_reasons, side_effects, max_calls, result_oracle, fixtures, fallback。
    每条边给出上游字段与下游参数，删除仅有时间邻接的边。若已有单命令同效，输出 reject。
    只对可验证、单义、有界的边生成函数；禁止猜测语义、改工作树或自动扩大范围。

示例：files + confirm → report.call.failed → 恰一项且生命周期完整 → item.path + node 后缀 → 二次 ids 严格相等。把改名、换类、换仓库、混合状态、第二次异常和参数变更设为保留测试；修订只看开发 fixture 的失败报告，再独立审查，不用保留集调参。通用部分是证据绑定和停止策略；pytest 适配器可换仓库，Django 需真实测试标签及执行数适配器，ORM 预期行为与是否比较基线仍交模型。

先在未参与筛选的仓库和任务复核。原版/V04/动态脚本同保存点、同文件范围、不给真实节点；另用 pytest --tb=short 或相同指导作廉价对照，区分输出保留与复验收益。固定模型、库、断网镜像、并发、预算、评分、计量，同期交错。先核对首次覆盖、失败节点、断言信息和目标完成，再统计中间模型轮、总 API、输入输出及缓存 Token、工具与端到端秒数，计入重试与放弃。若单命令等效、只减少命令数、漏测或复验代价抵消收益则停止。局部跨题有效才进入 05 的完整任务对照，优先检查官方解决率。

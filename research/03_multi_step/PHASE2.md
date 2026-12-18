# P0-2｜先对照原生一步，再决定是否生成

结论：观察到模型读取结果后又发请求，但没有证明必须多轮。当前不建议整题推广。无模型请求、无官方评分，未批量生成或注册。按 00_management/HANDOFF.md 第二轮及 04_agent_progress.md；脚本和证据版本见 phase2.sha256。

## 1 无库响应证据

history2.py 独立读取 SHARED none 60 和 iter3 B05–09 tracking60-none 300，另读 B09 dev20 original 20（有库，仅开发）。history2.json 保存相对路径、SHA256、run_id、从 1 起的轮、从 0 起的消息位置、response.id、usage.total_tokens、工具 ID 和输出位置；响应 ID 不是服务端重试日志。无库 360 条有 33 条 assistant 数与 api_calls 不同，不用轮号估算请求尝试。只用跟踪题回顾，未从中取开发用例。

筛首行含 pytest、返回行首 FAILED 文件节点；18+53 个工具结果，下一轮含 pytest 和同节点子串 5+4 个。再要求单失败摘要、未见混合状态、单工具直接运行且原命令无该 ID，0+2 个。正则不保证执行或覆盖；以下人工核实：

|无库 run_id|响应轮 / 消息索引|实际发生|边界|
|---|---|---|---|
|iter3-b06-tracking60-none-sphinx-doc-sphinx-8035|18→19 / 56→58|两文件 tail 后 63 过 1 败，第二次精确跑 test_autodoc 取 AssertionError|两个响应 b6ff6349、c363454e，usage 38477、39146；全程 30/30|
|iter3-b09-tracking60-none-sphinx-doc-sphinx-8035|17→18 / 51→53|同节点，61 过 1 败再取断言|f0bc201e、fc9c605c，25540、26378；-x 提前停止，不等于全覆盖，34 消息/40 API|
|diagnostic-s3offline27-shared-b00-none-sphinx-doc-sphinx-8035|23→24 / 46→48|FAILED 后精确重跑，首轮末尾无总数|4712f2ff、675ace31；不入严格统计|
|iter3-b09-tracking60-none-django-django-15268|26→28 / 73,75,77|多标签类名错误，grep 类后换类再运行|多目标，不是当前可触发样本|

三条 pytest 实际仅一题，第二次为了读断言，不证明要独立确认失败稳定性。无库 9698 转去 diff 是反例。历史 usage 含上下文，不能当净省量。模型仍决定范围、是否复验及修复；程序可收集阶段、选唯一失败、保留位置、传参、核对 IDs 和签名。diagnose.py 保留原型并将 reproduced 收紧到同节点且 reprcrash 路径、行、消息 SHA256 相等；消息漂移保守交还，不代表根因证明。controls.json 合成两项：pytest -q --tb=short 一次已给同一断言、位置和 1 败 1 过；仅要求独立复验时它少第二次观测。--lf 倚赖缓存，不等于受限单节点及签名校验。

## 2 共同对象和实测

Agent 1 的 REPORT、O04/O05 提醒静态定位可一轮，native_windows.csv 的 15572 是原版复核，均不当新验证题。依据 P0-2 与 Agent 4 的 PHASE2.md、bridge.py 收敛到 Django 错误标签后精确换类。B09×B08 的 b09_overlap.csv 两题 direct/ancestry/pattern 均 False，不能排除语义近邻。B08 manifest 7aac6dfc…；开发 20 题 12 Django，旧 Trigger 模拟挂载给 3 次建议，全部多标签，按新 single 门槛这三次 **0 次可触发**。不外推未检出的事件。

- iter3-b09-dev20-deepseek-original-django-django-14140：T26–29 消息 62,64,66,68，从失败到 grep 方法、按行取类再精确执行。原始多目标，单项只研究修复子目标。
- 同前缀 13028：T11–16 消息 30,33,35,37,39,41，首次猜类，查类再猜仍错，按方法和类边界核实后跑整个 NonQueryWindowTests。T11、13 对应同一纠错过程；单方法不等于整类。两题不是无库。

images.py 使用本机 B09 基础镜像，bridge 网络，按镜像 ID 启动临时容器，挂只读研究代码与 B08 original，未恢复历史补丁，故只验工具机制。每目标各臂顺序共享同一基础工作树、独立子进程，非隔离保存点或时延实验。observer/sitecustomize.py 记录 unittest.startTest ID，非命令回显；nodes.json 逐项清单，image_*.json 含镜像、HEAD、源哈希、实际参数和输出。无模型 request_id。共同输入只有当时的 module、method、错误类别、证据轮；不注入正确类。

|手工拆分的单目标|动态执行实际节点（各 1 项通过）|原生 -k|原生 awk+runner|原版 / V04 首次|
|---|---|---|---|---|
|14140 T26|expressions.tests.BasicExpressionsTests.test_boolean_expression_combined_with_empty_Q|同 ID|同 ID|均 0|
|13028 T11|expressions_window.tests.NonQueryWindowTests.test_invalid_filter|不支持，退出 2|同 ID|均 0|
|13028 T13|expressions_window.tests.NonQueryWindowTests.test_conditional_annotation|不支持，退出 2|同 ID|均 0|

grep -nE 列出类和方法，本身不执行。原生 -k 是子串筛选，其他仓库可能多选。compare.py 的单条 bash 命令以 awk 记最近类、遇唯一方法才运行；三个目标均等价，遇嵌套、异步、装饰器或复杂格式不具 AST 保证。它也可以一轮生成，不能把两条子命令算两轮。

原版实际执行 B08 django_test_runner__b01_django_test_discover wrapper；V04 用 resource_reduction_online_20261207/variants/V04/harness/batch_runtime.py 真 run_batch，Adapter 仅代替环境分发，不含完整 schema、搜索和模型。两者 django.setup 后导入都因应用未注册失败，故没有凭空预填 run。另用外部 awk 查类后分别调用原版 run 和第二批 V04 run，三项均执行相同 ID。V04 先归一化全部请求，无返回值绑定；若提前给正确类可直接跑，若提供动态脚本 V04 也能调，收益来自脚本。动态入口不导入模块，AST 唯一后启动项目 runner，检查数量、ID、状态及退出码。详见 CONTRACT.md。单目标能力不等于真实多目标覆盖。

## 3 为什么旧流程未稳定产生这个入口

根据 script_reuse_restart_20261118/harness 代码及 B08 产物推断设计缺口，不推断模型动机：

1. three_batch_review.py:17、three_batch_revision.py:59 看轨迹证据、去重、修 fixture；没有强制标注“第几次响应才知道参数”、无库同目标、一步反例或混合轮。只需可运行探针，不保证消除等待。
2. three_batch_transform.py:103,130,158 已要求真实数据流，three_batch_publish.py:27 甚至明确要求传递发现标签。但同文件 :279 修订提示接受验证请求标签；B08 reuse_assets/django_test_runner.py:145 仍需 run_args.label，original wrapper 仅允许一种操作。共享初始化或校验已知值不等于推导未知值。
3. publish 的 workflow fixture 可预填 operation_inputs，正负变参和语义审核能防假成功，却不要求隐藏下游值、验证不同版本注册失败或胜过原生一步。没有证据说明模型完全不会生成多步。

建议在 review 前构造同目标响应边，在 transform 后、freeze 前增设以下盲验。可直接作为下一版强模型指令，未执行生成：

> 给定前缀和工具协议，输出 reject 或候选。逐边列观察事件、可见输入、未知参数、提取规则、唯一性、停止条件、输出证据及对照。不得将后续答案作为输入。若一次原生命令能取得同一事实，默认 reject，除非另有可量化的错误保护。先生成不依赖目标环境导入的提取器，再生成执行及验收器。只允许目标语义明确的重绑定；不改变测试范围。返回可执行入口、最小反例、恢复动作和原生对照命令。

验证者隐藏真实类，随机改类名、重复定义、空文件、导入错误、skip、同名不同类、同节点不同异常和多目标；对照独立 startTest 集合和签名。失败报告回传 revision，不透露保留集。能运行但仅有安全收益的留作审计工具，不进默认库。下一步先找单目标真实机会；若转向多标签，必须单独定义全部未解决标签集合、禁止漏项，并和一次 awk 组合命令同条件比较。当前不启动模型或整题。

## 复现

本目录 export PYTHONDONTWRITEBYTECODE=1 TMPDIR=$PWD PYTEST_DISABLE_PLUGIN_AUTOLOAD=1。依次 python3 history2.py、python3 images.py（需两个已缓存镜像）、../../.venv/bin/python controls.py、../../.venv/bin/python -m unittest -v test_local test_phase2。phase2.log 七个测试方法通过；controls.py 另实测 Agent 4 propose → 本地 CLI → accepted、重复及多目标静默。合成测试和真实基础镜像与正式任务分开。历史 trigger.py、bridge.py 为协作依赖，复现前查版本。

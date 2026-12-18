# Oracle 16 格放行单｜2026-12-19

结论：工程准备通过，等待用户授权和签发；现在不启动。固定 pilot4data/lock.json SHA256 c82e34c9e914beae89eaad132ba73db1e9ad929463c9274623b0bb9aa7f66a5c。旧 launch4.py formal 不再使用。只验证 Django 局部机制，不估计脚本库整体收益或整题解决率。

## 判定与公平

复核 pilot4.messages/install/clone、四份任务 JSON、C/D 入口、独立容器参考结果及 ../02_oracle/REVIEW.md；audit4.py check runs/frozen_bridge 通过。16 格同题同镜像、基线、初始状态、目标和验收。A 原生，B 加指导，C/D 加可编辑入口及相同说明，区别在预适配；不强制使用。三项测试相关操作中两项已给模块，只有一项按关键词发现方法。以下数量只给裁判，不作为提示。工程探针 A/B 共用原生命令，不能解释为模型解题率。

|场景|共同输入与风险|独立验收及原脚本工程表现|
|---|---|---|
|01|模块名是输入，题面有实现线索|43 项；C 单方法入口不支持整模块|
|02|model_fields.test_decimalfield；题面自带 PR 链接不等于已访问。B/C/D 指导提及 forms，有额外工作的风险|11 项含 1 跳过；只验指定模块，额外 forms 计费并标 off_target_forms，混入答案拒绝；C 同上|
|04|模块和 save_as_new 子串共同给出，不给完整方法清单|4 项按集合验，C 应用注册问题；不算错标签恢复|
|06|合成枚举名、成员和值 1 共同给出；原题有建议写法。11815 与库来源 12125 语义近邻，潜在污染|表达式及导入两字段，须真实调用；C 可用；单报且并列给出去掉 06 的敏感性结果|

四个 D 工程匹配，三次 C 失败全留。未见通过目标、节点数、路径、参数直接预填参考答案；路径和参数已给定意味着不测定位这些输入的成本。原全题模板与末条局部指令有张力，偏离目标同判同计，禁止中途改提示。盲包输出格式可能暴露来源。验收要求实际执行、完整无重复、状态及返回码一致；盲评和原命令复核冲突先暂停裁决，保留证据，不靠模型自述。

## 运行与分账

- S3-base-online-v1 B，bridge 自由联网、自由 PR 搜索，guard=false，无新增限制。openai/deepseek-flash，温度0，并行工具，单槽串行，模型超时120s、工具60s、格式重询3，原 step/cost/wall 为0（不设额外上限），不加 max_tokens。完整任务才用 SWE-bench 4.1.0。
- 供应商 https://api.deepseek.com 的 /models、/user/balance 只读检查均 HTTP 200，含 deepseek-flash，余额状态可用。transport_check.py 用本机假服务验证 LiteLLM → 工具 → 回传 → usage 两轮。未验证线上生成、指纹或稳定性；授权后首个真实请求即入账，核查返回模型、端点、request_id、usage、缓存与可用指纹。模型端直连要求不限制容器搜索。
- cost_record.json 绑定 4 个 D，01/02 共用适配，共 3 个单元。自动构建 0.37–0.48 毫秒/格，不含设计、调试、验收。历史人工三阶段、制作模型用量无实测，记 null，禁止摊销及宣称净节约。若估算重制，按每单元 0.25/0.5/1 人时仅作敏感性，另加逐题审核。后续新工时记工作ID、人员、起止、暂停、产物哈希。
- 仅下列 check 可立即运行。授权后由负责人从 release.candidate.json 另存 release.json，核实六项布尔、签名 reviewer 和 approved；保留 pins 和未知工时策略。运行环境须安全注入 ORACLE_API_KEY、ORACLE_API_BASE=https://api.deepseek.com，模型传输不走代理。未签发不得执行 formal。

```bash
cd ~/coding-agent-tool-reuse/research/00_management
PY=../../.venv/bin/python
"$PY" -B dispatch4.py check
"$PY" -B dispatch4.py formal --name oracle_b09_v1 --release release.json
"$PY" -B dispatch4.py export --name oracle_b09_v1 --out reports/v1
# 仅当对应物理记录已审且符合补跑规则，RID 取实际 run_id
"$PY" -B dispatch4.py formal --name oracle_b09_v1 --release release.json --retry "$RID"
"$PY" -B dispatch4.py export --name oracle_b09_v1 --out reports/v2
```

每次生成 runs/批次/attempts/时间-UUID 与 blind/随机码。两人分别填 audit.json 和 blind/*.verdict.json，按 ../02_oracle/STAGES.md 标阶段。记录命令、回包、流量与采用依据，区分 none_observed/search/read/direct/uncertain；不确定须披露。仅直接采用外部 PR 答案同条件补一次，不论对错；再采用只标记。设施无效单列，经核实才补；中断后原命令加 --resume 仅补缺格，残缺 start 必须人工核账。原始、补跑、累计、预定最后一次分表，累计不算准确率。未知用量不填零；missing_jobs/pending 非空不发最终结论。保留失败和未用入口，双完成只作配对副表。test_dispatch4.py 用假调用走完16+1并拒绝重复补跑；test_p0.py 四项通过，含补跑转错。

## 容量（不是预算限制）

budget4.py 用 11 条历史首轮与增长量，按现有消息字节估计。16 格每格 2/4/8 轮分别 32/64/128 请求，约 7.01/26.73/106.05 万 token。按历史整题每请求约3.81秒粗折 122/244/488 秒，仅排队规划，不是局部实测，另计容器与裁判。中央情景每多跑一格约 1.67 万 token、4 请求；实际逐次加账。整题另按 240 条 B/E 均值，36 次约 3218 万 token、1012 请求、3852 秒；120 次约 1.073 亿、3372 请求、12839 秒。未安排整题，不合并两类预算。


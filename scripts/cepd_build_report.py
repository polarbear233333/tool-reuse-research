#!/usr/bin/env python3
"""Generate the Chinese CEPD progress report and HTML dashboard."""

from __future__ import annotations

import html
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "cepd"
PROGRESS_DOCS = DOCS / "progress"
RESULT_DOCS = DOCS / "results"
EVALUATION_REPORTS = ROOT / "data" / "cepd" / "results" / "evaluation_reports"


def load(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def pct(new: float, old: float) -> str:
    return f"{(new / old - 1) * 100:+.1f}%" if old else "n/a"


def arm(report: dict, prefix: str) -> dict:
    return next(item for item in report["arms"] if item["prefix"] == prefix)

def metric(row: dict, key: str) -> float:
    return float(row.get(key, row.get("model_span_s", 0.0)))


def eval_report(path: str) -> dict:
    return json.loads((EVALUATION_REPORTS / path).read_text(encoding="utf-8"))


def main() -> int:
    PROGRESS_DOCS.mkdir(parents=True, exist_ok=True)
    RESULT_DOCS.mkdir(parents=True, exist_ok=True)
    current = load("data/cepd/results/resource_ledger_current.json")
    strong = load("data/cepd/results/strong4_resource_ledger.json")
    evidence = load("data/cepd/production/weak/summary.json")
    replay = load("data/cepd/replay/deepseek-v4-pro/summary.json")
    weak_empty = arm(current, "cepd-expand12-empty-r1")["totals"]
    weak_micro = arm(current, "cepd-expand12-micro-r1")["totals"]
    strong_empty = arm(strong, "cepd-strong4-empty-r1")["totals"]
    strong_micro = arm(strong, "cepd-strong4-micro-r1")["totals"]
    weak_empty_eval = eval_report("openai__deepseek-flash.cepd-expand12-empty-r1-eval.json")
    weak_micro_eval = eval_report("openai__deepseek-flash.cepd-expand12-micro-r1-eval.json")
    strong_empty_eval = eval_report("openai__deepseek-v4-pro.cepd-strong4-empty-r1-eval-v3.json")
    strong_micro_eval = eval_report("openai__deepseek-v4-pro.cepd-strong4-micro-r1-eval-v3.json")
    generalized = {}
    repaired = {}
    for capability in evidence["capabilities"]:
        generalized[capability] = load(f"data/cepd/generalized/deepseek-v4-pro/{capability}.json")
        repaired[capability] = load(f"data/cepd/generalized/deepseek-v4-pro-repaired/{capability}.json")
    generalizer_tokens = sum(item["usage"].get("total_tokens", 0) for item in generalized.values())
    generalizer_latency = sum(item["latency_s"] for item in generalized.values())
    repair_tokens = sum(item["usage"].get("total_tokens", 0) for item in repaired.values())
    repair_latency = sum(item["latency_s"] for item in repaired.values())

    md = f"""# CEPD Phase 1–4 实验进展与纠错报告

> 日期：2026-10-18  
> 模型：强模型 `deepseek-v4-pro`；弱模型 `deepseek-flash`；单 seed。  
> 结论边界：旧循环没有泛化，不能作为泛化有效性的证据。本报告只汇总严格接入复用协议的 pilot、独立扩大集、强 consumer 诊断，以及本轮从真实 producer 脚本重新开始的 CEPD 生成与回放。

## 1. 当前结论

1. **已有 micro pilot 显示能力相关的 token 节省，但不是稳定的总体成功。** 独立扩大集 12 题中，micro 相对 empty 的 ITT 输入从 `{weak_empty['input_tokens']:,}` 降到 `{weak_micro['input_tokens']:,}`（{pct(weak_micro['input_tokens'], weak_empty['input_tokens'])}），输出 {pct(weak_micro['output_tokens'], weak_empty['output_tokens'])}，API 调用 `{weak_empty['api_calls']}→{weak_micro['api_calls']}`；但 resolved 都是 6，且 2 gained / 2 lost。
2. **节省主要来自 SymPy printer，不来自 Django ORM。** Django 内部机制仍过宽，出现单题大涨、一次 probe 非零返回和 harmful transfer。
3. **强 consumer 小样本得到正信号，但不能升级为主结论。** 4 题中 micro 输入 `{strong_empty['input_tokens']:,}→{strong_micro['input_tokens']:,}`（{pct(strong_micro['input_tokens'], strong_empty['input_tokens'])}），模型请求跨度 {pct(metric(strong_micro, 'model_request_span_s'), metric(strong_empty, 'model_request_span_s'))}；它不是端到端 wall-clock latency。官方 resolved `{strong_empty_eval['resolved_instances']}→{strong_micro_eval['resolved_instances']}`。样本仅 4 题，且 Django 两题 token 都增加。
4. **本轮真正从 producer 脚本重做 CEPD 后，发现生成器仍未通过契约 gate。** 强模型能够提出 A/B 来源探针并生成可运行代码，但多份脚本仍输出题目式 `pass/fail`、完整值或自由字段，违反“只观察行为、不判答案”的核心要求。因此没有把这些候选送入 validation/test。
5. **Phase 4 仍 blocked。** 仓库没有经过验证的 history compression agent/开关，不能伪造 CEPD × compression 的 2×2。

## 2. 训练、验证、测试集

旧人工 split 仍作为冻结题池使用，但本轮重新区分“训练题”与“真正产生了脚本的训练题”。

| capability | train | 有可追溯 producer 脚本 | 缺失脚本的 train | validation | test |
|---|---:|---:|---:|---:|---:|
| Django URL | 8 | {evidence['capabilities']['django_url']['producer_scripts']} | {len(evidence['capabilities']['django_url']['missing_train_tasks'])} | 4 | 5 |
| Django ORM | 8 | {evidence['capabilities']['django_orm']['producer_scripts']} | {len(evidence['capabilities']['django_orm']['missing_train_tasks'])} | 4 | 10 |
| SymPy printer | 4 | {evidence['capabilities']['sympy_printer']['producer_scripts']} | 0 | 2 | 10（其中 1 题有镜像 infra 问题） |
| SymPy evalf | 4 | {evidence['capabilities']['sympy_evalf']['producer_scripts']} | 0 | 2 | 4 |

仓库当前能严格证明的是 **14 条** producer 脚本，不是口头记录中的 16 条：URL 3、ORM 3、printer 4、evalf 4。缺脚本的 Django 训练题只提供题面，作为 B（task-implied）证据，不能冒充 A（actually executed）。证据包在 `data/cepd/production/weak/`，每条代码保存来源路径与 SHA-256。

## 3. L0–L3 与 A/B/C/D

### 3.1 抽象层级

- **L0 实例脚本**：producer 在某一道训练题里写出的具体 reproduction，含 fixture、常量、断言。
- **L1 原子行为探针**：一个不确定性 + 一个 API/path + 一个输入分区 + 一个有限观察；必须删除 ticket oracle。
- **L2 能力微套件**：围绕一个机制组合 2–6 个 L1，共享 setup，输出不超过 250 token。
- **L3 暴露给 consumer 的 skill**：listing + 一个或少量 L2；不是“整个 Django ORM”。

当前旧 pilot 的 `cepd_django_query_building` 和 `cepd_sympy_advanced_printers` 接近 L2/L3，但 Django 仍混了 Q 编译、Subquery、aggregate 三条不同不确定性，粒度偏粗。

### 3.2 人工新增的可解释性

- **A Inherited**：producer 脚本真实执行过的调用。本轮由 `data/cepd/production/weak/*.jsonl` 直接证明。
- **B Task-implied**：训练题题面明确需要、但 producer 没成功写脚本。本轮仅 Django 有 B。
- **C Document-neighbor**：官方文档同机制邻接 API。只能进入扩展消融，不能进主方法。
- **D Free hypothesis**：主观猜测。正式候选中拒绝。

这比“人觉得同一路径可能还会遇到”更可解释：每个新增 probe 必须指向一个冻结训练题和一条题面证据；validation skip 不能反向制造 B/C。

## 4. 本轮强模型泛化成本

| capability | A 脚本 | B 题面 | 输入 token | 输出 token | 总 token | 时延 |
|---|---:|---:|---:|---:|---:|---:|
"""
    for capability, item in generalized.items():
        usage = item["usage"]
        md += f"| {capability} | {item['evidence_summary']['producer_scripts']} | {item['evidence_summary']['task_implied_tasks']} | {usage.get('prompt_tokens', 0):,} | {usage.get('completion_tokens', 0):,} | {usage.get('total_tokens', 0):,} | {item['latency_s']:.1f}s |\n"
    md += f"\n初次生成合计 `{generalizer_tokens:,}` token、约 `{generalizer_latency:.1f}s`。contract 修复轮又消耗 `{repair_tokens:,}` token、约 `{repair_latency:.1f}s`，但仍未通过动态 gate。两轮强模型成本合计 `{generalizer_tokens + repair_tokens:,}` token。这还未包含 producer rollout、人工审计、镜像回放和 consumer 验证，因此现在不能给最终 break-even。\n"

    md += f"""
## 5. 资源与正确率结果

### 5.1 弱 consumer 独立扩大集（12 题）

| arm | input | output | API/轮次 | 调用题 | 提交 | resolved |
|---|---:|---:|---:|---:|---:|---:|
| empty | {weak_empty['input_tokens']:,} | {weak_empty['output_tokens']:,} | {weak_empty['api_calls']} | 0/12 | {weak_empty['submitted']} | {weak_empty_eval['resolved_instances']} |
| micro | {weak_micro['input_tokens']:,} | {weak_micro['output_tokens']:,} | {weak_micro['api_calls']} | {weak_micro['invoked_runs']}/12 | {weak_micro['submitted']} | {weak_micro_eval['resolved_instances']} |

- ITT 输入减少 `{weak_empty['input_tokens'] - weak_micro['input_tokens']:,}`（约 12.6%）。模型请求跨度从 `{metric(weak_empty, 'model_request_span_s'):.1f}s` 增到 `{metric(weak_micro, 'model_request_span_s'):.1f}s`；这不是端到端 wall-clock latency。
- gained：`django__django-12774`、`django__django-15128`；lost：`django__django-13158`、`sympy__sympy-19346`。
- `sympy__sympy-22080` 两臂均为镜像 infra failure，做配对排除。

### 5.2 强 consumer 诊断（4 题）

| arm | input | output | API/轮次 | 调用题 | resolved |
|---|---:|---:|---:|---:|---:|
| S0 empty | {strong_empty['input_tokens']:,} | {strong_empty['output_tokens']:,} | {strong_empty['api_calls']} | 0/4 | {strong_empty_eval['resolved_instances']} |
| S1 micro | {strong_micro['input_tokens']:,} | {strong_micro['output_tokens']:,} | {strong_micro['api_calls']} | 4/4 | {strong_micro_eval['resolved_instances']} |

逐题 token：Django 14140 `+4.9%`，Django 15382 `+27.3%`，SymPy 15976 `-47.6%`，SymPy 18763 `-13.2%`。所以总量下降仍由 SymPy 驱动；“强模型更会用 probe”不能解释为 Django probe 已经合理。

## 6. 为什么有时 token 减少，有时增加

整题输入是每轮 prompt token 的累计。probe 的固定成本包括 listing、决策轮、执行输出，以及该输出在后续轮次中被重复携带。只有它替代了更多的 grep、读文件、自写 reproduction 和错误测试，才会净省。

- **此前减少**：主要发生在 printer 题。probe 直接给出打印入口与输出形状，少走定位/复现轮次，累计历史显著缩短。
- **当前 Django 增加**：同一个微套件跨越 Q 编译、Subquery、aggregate 等机制；观察与目标题不完全对齐，模型既付工具税，又继续正常搜索。
- **monolith 爆炸**：工具输出 7,999 bytes，4/4 调用，输入相对 empty 约 +390%，并出现 LimitsExceeded。
- **调用率不是目标**：val3 把调用拉到 8/8 后输入反而 +26.9%。主排序必须是 correctness 非劣 → ITT input → latency/cost。

## 7. Probe 是什么

probe 不是“函数列表”，也不是“这道题应该通过”的测试。它是对当前 checkout 的一个有限行为测量。例如：

```yaml
uncertainty: QuerySet.union 后再次 values_list 是否改变投影
api: QuerySet.union + values_list
input_partition: compatible projection / repeated projection
observation: status + exception_type + result_shape
forbidden: 断言结果必须等于某个训练题列表
```

本轮回放发现强模型仍生成了 `status: pass/fail`、`accepted`、完整输出、布尔 oracle 等字段。第一次 contract 修复后，ORM 静态检查看似通过，但动态输出仍是顶层 list，并含 `first_result`、`second_result`、`result_count` 等自由字段。代码多数 `returncode=0`，不等于契约合格。两轮回放的严格 contract 合格数仍为 0，因此 validation 未启动。

## 8. Phase 1–4 状态

| Phase | 状态 | 已完成 | 未完成/阻塞 |
|---|---|---|---|
| Phase 1 CEPD 可行性 | 进行中 | 有效弱模型 pilot、expand12、资源账本、真实 producer 证据包 | 新 A-only/A+B 候选尚未通过 contract gate，不能进 validation |
| Phase 2 强写弱用 | 部分完成 | strong generalizer、weak consumer pilot、strong consumer 4 题诊断 | W2 strong producer 上界尚未跑；当前 pilot 源曾误用人工 class script |
| Phase 3 扩大范围 | 未开始正式 consumer | URL/evalf 已生成候选 | URL/evalf 候选需重组为 2–6 probe suite 并去 oracle；Matplotlib 尚未按 CEPD 重做 |
| Phase 4 效率叠加 | blocked | 已确认指标与 2×2 设计 | 无可靠 history compression 实现，禁止伪造结果 |

## 9. 下一步执行顺序

1. 增加 **oracle lint**：禁止 `pass/fail`、accepted 与预期值比较、完整 SQL/字符串、训练题常量；只允许 `ok/error` 与 shape/enum/length。
2. 增加 **suite builder**：按 uncertainty family 自动将单探针候选组合为 2–6 个 probe，禁止一个 L3 暴露整个 class。
3. 在本地已有训练镜像上回放；缺镜像只记 infra blocked，不把拉取失败算代码失败。
4. 通过 gate 后先跑 validation 单 seed：A-only、A+B、compressed、旧人工 class、empty；不跑 test。
5. validation 满足 correctness 非劣、真实调用、ITT input 下降后，冻结 skill hash/listing，再扩大 test。
6. Phase 4 需先实现真正的 history compression agent，并用单题单元测试证明历史确实缩短。

## 10. 工件索引

- 资源账本：`data/cepd/results/resource_ledger_current.json`、`data/cepd/results/strong4_resource_ledger.json`
- 真实 producer 证据：`data/cepd/production/weak/summary.json`
- 新强模型泛化：`data/cepd/generalized/deepseek-v4-pro/`
- 训练回放：`data/cepd/replay/deepseek-v4-pro/`
- 强 consumer 官方评测：`data/cepd/results/evaluation_reports/openai__deepseek-v4-pro.cepd-strong4-empty-r1-eval-v3.json`、`data/cepd/results/evaluation_reports/openai__deepseek-v4-pro.cepd-strong4-micro-r1-eval-v3.json`
- 可视化：`docs/cepd/results/cepd_results_dashboard.html`
"""
    (PROGRESS_DOCS / "cepd_phase1_4_progress_2026-10-18.md").write_text(md, encoding="utf-8")

    cards = []
    for capability, item in generalized.items():
        probes = item["result"].get("atomic_probes", [])
        suites = item["result"].get("micro_suites", [])
        cards.append(f"""
        <section class="card"><h2>{html.escape(capability)}</h2>
        <div class="kpis"><b>{len(probes)}</b><span>atomic probes</span><b>{len(suites)}</b><span>generated suites</span><b>{item['usage'].get('total_tokens', 0):,}</b><span>generalizer tokens</span></div>
        <h3>A/B 来源</h3><ul>{''.join(f'<li>{html.escape(p.get("probe_id", ""))} — {html.escape(p.get("origin", ""))} — {html.escape(p.get("api", ""))}</li>' for p in probes)}</ul>
        <h3>Suite</h3><ul>{''.join(f'<li>{html.escape(s.get("suite_id", ""))}: {len(s.get("probes", []))} probes</li>' for s in suites)}</ul>
        </section>""")
    dashboard = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>CEPD Results Dashboard</title>
<style>body{{font-family:system-ui,sans-serif;background:#f4f6fb;color:#182033;margin:0}}main{{max-width:1200px;margin:auto;padding:32px}}h1{{font-size:34px}}.note{{background:#fff3cd;border-left:5px solid #f0ad4e;padding:14px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:18px;margin-top:20px}}.card{{background:white;border-radius:14px;padding:20px;box-shadow:0 6px 24px #18203312}}.kpis{{display:grid;grid-template-columns:auto 1fr;gap:6px 12px;background:#eef3ff;padding:12px;border-radius:10px}}table{{width:100%;border-collapse:collapse;background:white}}th,td{{padding:10px;border-bottom:1px solid #ddd;text-align:right}}th:first-child,td:first-child{{text-align:left}}.good{{color:#087f5b}}.bad{{color:#c92a2a}}code{{background:#edf2f7;padding:2px 5px}}</style></head><body><main>
<h1>CEPD Phase 1–4 Dashboard</h1><p class="note"><b>当前状态：</b>已有 token 节省信号，但新生成候选未通过 oracle/observation contract gate，因此没有启动正式 validation/test。</p>
<h2>Consumer 对照</h2><table><thead><tr><th>实验</th><th>Empty input</th><th>Micro input</th><th>变化</th><th>Empty resolved</th><th>Micro resolved</th></tr></thead><tbody>
<tr><td>DeepSeek Flash expand12</td><td>{weak_empty['input_tokens']:,}</td><td>{weak_micro['input_tokens']:,}</td><td class="good">{pct(weak_micro['input_tokens'], weak_empty['input_tokens'])}</td><td>{weak_empty_eval['resolved_instances']}</td><td>{weak_micro_eval['resolved_instances']}</td></tr>
<tr><td>DeepSeek V4 Pro strong4</td><td>{strong_empty['input_tokens']:,}</td><td>{strong_micro['input_tokens']:,}</td><td class="good">{pct(strong_micro['input_tokens'], strong_empty['input_tokens'])}</td><td>{strong_empty_eval['resolved_instances']}</td><td>{strong_micro_eval['resolved_instances']}</td></tr></tbody></table>
<h2>真实 producer → 强泛化</h2><div class="grid">{''.join(cards)}</div>
<h2>Gate 结果</h2><div class="card"><p>训练镜像可用的回放中，大多数脚本能以 returncode 0 执行；但输出仍包含 <code>pass/fail</code>、完整值或自由字段。严格 contract 合格 suite：<b class="bad">0</b>。</p><p>这说明“脚本能跑”只完成了安全 gate 的一部分，尚未完成泛化方法最关键的去 oracle 与统一 observation。</p></div>
</main></body></html>"""
    (RESULT_DOCS / "cepd_results_dashboard.html").write_text(dashboard, encoding="utf-8")
    print(PROGRESS_DOCS / "cepd_phase1_4_progress_2026-10-18.md")
    print(RESULT_DOCS / "cepd_results_dashboard.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Coding Agent Tool Reuse

在跨仓库编程任务中，复用脚本与行为模式能否让模型用更少的 Token 完成更多任务？本仓库汇集工具注册与调用实现、实验配置、测试和 2026 年 12 月的研究结果。

## Batch 8–9：缩短行为模式的效果

同一批 60 道题各运行两次。下表按运行统计，配对分析按题目重采样。无库、A、B 使用历史运行，C–E 为新运行。

| 组别 | 官方通过 | 通过率 | 平均总 Token | 平均耗时（秒） |
|---|---:|---:|---:|---:|
| 无库参照 | 93/120 | 77.50% | 359,203 | 109.49 |
| A · 脚本 + 原版模式 | 89/120 | 74.17% | 707,894 | 125.42 |
| B · 仅脚本 | 82/120 | 68.33% | 604,542 | 127.40 |
| C · 脚本 + 短模式 | 87/120 | 72.50% | 660,132 | 80.28 |
| D · C + 五条固定规则 | 85/120 | 70.83% | 660,968 | 76.46 |
| E · D + 八条语言先验 | 84/120 | 70.00% | 649,918 | 75.33 |

短模式 C 相比原版 A 平均少用约 4.78 万 Token，少通过 2 次。按题配对后，Token 差值的 95% 区间为 −107,564 至 +14,456，通过率差值为 −10.00 至 +6.67 个百分点。两个区间都跨过零，尚不能确认短模式稳定节省 Token 或提高通过率。供应商和运行时间也有变化，耗时差异不能全部归因于提示词。

## 阅读路径

- [运行协议](deliverables/short_pattern_20261214/RUN_PROTOCOL.zh.md) · [模式对照](deliverables/short_pattern_20261214/PATTERNS.zh.md) · [具体例子](deliverables/short_pattern_20261214/PATTERN_EXAMPLES.zh.md)
- [分批评分](deliverables/short_pattern_20261214/FORMAL_RESULTS.zh.md) · [配对分析](deliverables/short_pattern_20261214/PATTERN_RESULTS.zh.md) · [资源消耗](deliverables/short_pattern_20261214/RESOURCE_READOUT.zh.md)
- [脚本复用案例](deliverables/short_pattern_20261214/SCRIPT_REUSE_ANALYSIS.zh.md) · [三套断网重跑核验](OFFLINE_RERUN_ACCURACY_20261208.zh.md) · [文献调研](deliverables/tool_reuse_study_20261213/reuse_resource_review.zh.md)

## 本地使用

使用 Python 3.12 和 uv，在仓库根目录运行：

~~~bash
uv sync --frozen
uv run tool-reuse --help
uv run pytest tests -q
~~~

核心实现位于 [src/tool_reuse](src/tool_reuse)，实验模板见 [configs](configs)，辅助分析脚本见 [scripts](scripts)。本快照收录代码和汇总报告。完整评测另需模型服务、基准数据与容器环境；报告中提到的原始轨迹、运行日志和中间产物未随仓库发布。

项目源自 [Oscillater/coding-agent-tool-reuse](https://github.com/Oscillater/coding-agent-tool-reuse) 的研究工作区。

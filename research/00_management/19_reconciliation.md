# 口径冻结与交叉审核｜收敛阶段

项目根运行 python3 research/00_management/reconcile.py。只回查差异轨迹和既有表，保留上游原值。bridge_local.csv 留服务器；requirement_bridge.csv 仅字段和哈希。

## 对账闭合
1 的 aligned.csv 37,484 个执行开始事件，2 的 verified_calls.csv 33,594 是子集。1 align.py 查 raw_output，2 link.py 查模型可见 content 中未转义的编号，trace.py 再核脚本命令。按轨迹+执行号找原始工具消息，再以 tool_call_id 回指模型工具命令，要求命令包含同脚本 ID 且匹配唯一。

- 有 turn 的79条全部定位：77条过长截断；2条 reuse batch 把编号放在转义字符串内，原正则漏掉。均不能据此认定读懂结果。
- 无 turn 3811：3108 条 V06 摘要可定位（2995 单次出现，113 两次出现但只有一个命令匹配）；653 原工具输出无编号命中，50 编号出现但未唯一匹配脚本命令（47单、3双）。后703保留事件，模型位置与成本未知，不按顺序硬配。visibility=escaped 也含未映射的回显，须查 msg0。
- 扩展定位 36781 条，归到 27842 个不同模型消息；只用于成本关联，不回填 Agent 2 的可见性、遵循率或事实采用。摘要不等于原始事实展示。

## 分母和键
- runs.csv 的 source_id 是轨迹键；执行键=(source_id,request)，request 不是供应商请求号。模型成本键=(source_id,msg0零基)，回原 messages[msg0].extra.response.usage，按键取一次；obs0 回工具结果，批处理多执行共享一轮。失败、缺失、重跑分列。
- 16802 direct、20682 modified 是事件，不能当作适配次数。按轨迹×脚本×入口父哈希合并有改版执行的过程代理5495组（可能合并多次独立改写）。真正过程从 copy/首次写到本目标完成、放弃或目标切换；换目标另开，改参数和重试不另开，缺边界记未知。保存的9699包与执行是不同集合。以轨迹和 artifact_path 接 3 adaptations.path，17715 次改版执行接到8385种 child，2967次缺对应包；不以文件名猜版本。entry_parent 与整包 parent 不混。
- 2 index.lib → 3 history.relpath → manifest_id（3 的清单 source_id）；按 manifest_id+script+入口 parent+pattern 接 relations.rules，13432 个有最近卡 ID 的执行全部接通；membership.rules → requirement。2 text_key → members.key → atom 对应展示版本。最近卡并非因果采纳，空值不是未展示。
- 实际调用须命令与执行记录相符；有效替代还需同目标事实完整、被后续使用且未另行重做，并有原生同目标工作证据；Oracle 9调用8事实不等于8次净替代。未知独立列。

## 经验口径
2 atoms.py 展开嵌套映射、拆分句子，含原库与展示卡；3 audit.py 在跨阶段材料保留十字段整项，映射可作一个整体。按字段+原文严格对齐 6053，2独有2026，3独有259，差1767。input_mapping 790 vs 19；guidance、when、check、next 分别519/137/136/1，仅2有。不能把差额当新增经验。
统一以“给定条件下能单独判定的一项动作或约束”为语义原子；保存条件、动作、对象、验收、版本、位置。文本键只作对齐；复合项需双人确认一对多，未审不合并。生成覆盖按规则项，执行遵循按实际可见且适用、可判定的原子×操作机会；无法判断、未触发分别列。资源始终回消息去重。
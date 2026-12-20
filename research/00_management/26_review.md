# 当前交付独立审核｜按实际文件而非口头结论

- 1 adaptation_study/STATUS、REPORT、paired.csv：逐行复算103个改版配对，Token差103/103与本轮原始请求账本相同；不是480全体。5495是运行×脚本代理，9661实际改包与先前9699保存包口径不同。手工可判14/21分类正确，不以细类比例作因果结论；未见覆盖普通路径的全量传播反事实。
- 2 behavior_study/burden/REPORT 与 eligible.csv：重按至少两个点且末段 test_ 开头筛5266条，43条不符、21题、40明确拒绝，另3先遇超时，缺标签的1次不在分母。纠正旧32。只说明标签格式，不能把通过格式视作有效执行或把重跑都判浪费。
- 3 cost_aware_revision/04_real_cases、05_experiment_design、build.py、prototypes/policy.py、routing.csv：6312项中6053一致、259未对齐。revise 会打开 filter_conflicts，旧包 choose 默认不筛；旧四组不能估计M1/M2独立作用。两题手工标签与同题成本使用详见25。旧影子判定留作回归反例，不能用于放行。
- 4 literature_review/audit7/STATUS、candidate_innovation_audit、paper7_matrix.csv：84条，明确19、部分32、未发现31、无法判断2。该审核快照早于3完整设计，不能声称已审核最终实现。论文方法覆盖判断沿用四方证据，不以矩阵条数证明创新；复核应比较只看总成本与看阶段信号的同预算选择器。未独立复跑外部方法。

以上为现阶段文件审查，新分工见 HANDOFF。独立会话后续成果尚待交付；未改其他目录。
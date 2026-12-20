# 29｜四方实际交付复核
1. 读取 replacement_cases/REPORT、cases、replay 和窗口材料。peer.py 对5条原始轨迹校验哈希并重算22个响应。RC01–05 分别6/7/3/2/4轮，98674/95644/70339/36908/41100 Token。仅为关联窗口。RC02/03 含并行工作，RC03历史窗口含修改，RC05改变业务条件，不得宣称全轮替代。保留所有负例。context_study 的480个 all 差值全匹配管理账；分类优先级不同，分项不用作因果。
2. 读取 evidence_interface/REPORT、contract.py、boundary.py、judge.py、diagnosis 和公共输入。核实原19缺口703条键完全一致、214轮，仅95轮新增定位4621932 Token，不能加到用量。五份原生事实回填诊断通过，围栏、缺失、状态错配15例均不通过；不是五次模型成功。RC01表名清单排序允许规范化，过滤器业务顺序不可重排。RC03原生观察到不支持配置，Store 标 partial 合理，完成“观察”不等于成功传参。RC04/05有异常但其余事实完整，不得删除。
3. 读取 replacement_pipeline/REPORT、entry、operations、public_run、releases、feedback 和负例。以 Agent 2 public_inputs + fixtures 在干净 base_commit 独立执行，不混用 trial 的修改态和 inputs.json。重新校验5文件及包摘要，原版/修订版均通过事实对比。M1 proposal 是确定性模拟，修改错误提示和配套说明，没有强模型调用。修订版精简仍1530字节，未显示额外节省。
4. 读取 runtime_intervention/REPORT、prefix.csv、tests 和 implementation_v1/trigger.py。历史239条前缀检查0推荐，工程版输入3/5触发。早期无 public_plan 快照0/5，后版含词组和复杂度识别，命中RC01/03/05。不能误作无库历史触发。public_plan 依据登记摘要设环境、绑定、安全回退等假设，仅在本次验包和固定镜像内测试；不能当通用安装证明。禁止按目标措辞再调规则后声称未见泛化。后续需真实环境探测、拒绝和冷却测试及未见原生路径。既有执行隔离和过滤不作为首创主张。

分歧：主输入与历史修改态已拆分；脚本成功、完整事实和格式分列。Agent 2 代理分词与本报告UTF-8字节不可直接相加。冻结哈希见 results/pins.json；若会话继续写文件，verify 报漂移时先复核，不覆写旧结果。
# 集成口径更新：统一以 2 public_inputs.json + 3 fixtures.json + 未改 base_commit 为本轮工程条件。3 trial 使用修改态与 inputs.json，只做敏感性，不得混合。RC01/03/05 为优先诊断，02/04 对照。请各自保留原版本，不用目标未来判断。
# 开发交接
先读 INTERFACES.md、CASES.md。各自在 research/0N_*/implementation_v1 下交付并更新 STATUS。1 交3–5个多轮操作的真实窗口与隔离证据；2 冻结相同目标裁判和反例；3 提供相同多步组件及离线修订开关；4 仅可见信息的低成本推荐与负例。先用合成输入自测，不等其他人。所有新交付待审核，不授权模型。
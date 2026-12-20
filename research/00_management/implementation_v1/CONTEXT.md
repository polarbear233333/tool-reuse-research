# 当前验收 PARTIAL · 限离线联测
[统一验收与分工](30_acceptance.md)｜check3 冻结 original；仅 01/02 组件完成，F 命中 01/03/05，只有 01 完成。独立正式案例 0。禁止启动 18/36/54，未签发。Agent 1 盲选，2 冻结验收，3 兼容边界，4 自然前缀，0 完整 C 与传输账本。以下为旧记录。

# 恢复与命令
从项目根运行，依赖当前服务器 .venv、原协议模板、其他会话目录及已缓存容器镜像。公开仓库不附轨迹、隐藏裁判、模型凭据或镜像。示例 out 名只可用一次。
```bash
V=research/00_management/implementation_v1
.venv/bin/python -B "$V/test_pipeline.py"
.venv/bin/python -B "$V/s3_bridge.py"
.venv/bin/python -B "$V/peer.py"
.venv/bin/python -B "$V/run.py" simulate --reps 3 --out "$V/internal/example"
.venv/bin/python -B "$V/integrate.py" "$V/internal/base-example" original
.venv/bin/python -B "$V/compare.py" "$V/internal/base-example" "$V/example-results"
.venv/bin/python -B "$V/verify.py"
.venv/bin/python -B "$V/run.py" preflight
.venv/bin/python -B "$V/run.py" formal
```
integrate 最后一项可换 revised 并用新目录。run.py simulate 是独立合成夹具；正式入口与预检当前固定拒绝，退出2，无凭据读取或模型发送逻辑。真正启动需新授权和解锁版适配器。不能将模拟CLI当供应商执行器。
内部：smoke01/02 为接口演变；images01 独立镜像核查；join01/02 为在途快照；frozen01、revised01 为锁定对比，repeat01 为模拟。早期原始严格对比因表名顺序失败，已保留原差异，另列规范化。所有新结果写新目录。
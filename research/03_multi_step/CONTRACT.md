P0-2 / Agent 3 × 4：Django 错误标签 → 仅唯一精确匹配才执行
在仓库根 python /opt/reuse/resolve.py MODULE METHOD --error-type missing_class|missing_method --evidence-round N
字段 module, method, error_type, evidence_round, candidates, node_ids, count, status, returncode, detail。单目标，多个错误逐项交还；未挂载静默。只使用当前轮已完成的 _FailedTest 与对应 AttributeError；module 属性错误为 missing_class，type object 为 missing_method。不得猜近义方法，不把同批其他节点算入。建议默认静默于已见精确类名、同轮定位、无文件、输入不齐和重复命中。部署路径仅提案。

以 ../04_trigger/bridge.py 的 propose/accepted 为准：可信执行器确认单目标、允许重绑定类、尚未知正确类、未见过同 label+kind、真实文件存在且唯一直接定义属于不同类；返回建议，不直接执行。调用者核对 candidates == node_ids == [expected]、count==1 和 (passed,0)/(failed,1)。returncode 是 Django 子进程码；CLI 非 passed 退出 1。缺输入/越界 invalid，零/多定义 not_found/ambiguous，不运行。load_error 查模块注册与导入；empty/unverified 检查环境、版本、输出和节点，不能判过；skipped 排查条件；failed 保留断言交模型，不换类。没有自动二次猜测、扩大范围、安装包或改源码。detail 为末 1200 字符。直接调用 CLI 不能证明触发依据，必须由桥接层检查，只有可信 runner 可用。当前只处理标准 unittest verbose 格式和顶层类直接定义；不推断动态生成、继承或别名。

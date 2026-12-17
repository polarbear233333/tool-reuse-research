# 已完成断网重跑正确率核验（2026-12-08）

仅包含三套断网重跑；未混入新联网结果，未恢复暂停任务。逐条核验有效最新 attempt、snapshot 身份与完成状态、官方 resolved/error 和最终提交补丁 SHA-256，并复核 COMPLETE 映射哈希与评分 ID 集。
expanded 按旧 pilot12＋新48 合并为60；旧 pilot 共96次运行仅计入合并结果一次。

|实验范围|观测运行数|有效评分数|正确次数（跨cell描述性合计）|
|---|---:|---:|---:|
|iteration_expanded_offline|480|480|364|
|resource_reduction_offline|1440|1440|1111|
|scheme3_offline_rerun|540|540|414|

## iteration_expanded_offline

|方案|Batch|组|Correct/N|正确率|验证|
|---|---:|---|---:|---:|---|
|R00|8|original_with_patterns|47/60|78.33%|60/60|
|R00|8|original_without_patterns|47/60|78.33%|60/60|
|R01|8|original_with_patterns|46/60|76.67%|60/60|
|R01|8|original_without_patterns|48/60|80.00%|60/60|
|R02|8|original_with_patterns|44/60|73.33%|60/60|
|R02|8|original_without_patterns|44/60|73.33%|60/60|
|R03|8|original_with_patterns|44/60|73.33%|60/60|
|R03|8|original_without_patterns|44/60|73.33%|60/60|

## resource_reduction_offline

|方案|Batch|组|Correct/N|正确率|验证|
|---|---:|---|---:|---:|---|
|V01|8|original_with_patterns|46/60|76.67%|60/60|
|V01|8|original_without_patterns|45/60|75.00%|60/60|
|V01|9|original_with_patterns|44/60|73.33%|60/60|
|V01|9|original_without_patterns|45/60|75.00%|60/60|
|V02|8|original_with_patterns|46/60|76.67%|60/60|
|V02|8|original_without_patterns|46/60|76.67%|60/60|
|V02|9|original_with_patterns|47/60|78.33%|60/60|
|V02|9|original_without_patterns|48/60|80.00%|60/60|
|V03|8|original_with_patterns|45/60|75.00%|60/60|
|V03|8|original_without_patterns|46/60|76.67%|60/60|
|V03|9|original_with_patterns|44/60|73.33%|60/60|
|V03|9|original_without_patterns|47/60|78.33%|60/60|
|V04|8|original_with_patterns|47/60|78.33%|60/60|
|V04|8|original_without_patterns|46/60|76.67%|60/60|
|V04|9|original_with_patterns|46/60|76.67%|60/60|
|V04|9|original_without_patterns|46/60|76.67%|60/60|
|V05|8|original_with_patterns|45/60|75.00%|60/60|
|V05|8|original_without_patterns|47/60|78.33%|60/60|
|V05|9|original_with_patterns|47/60|78.33%|60/60|
|V05|9|original_without_patterns|47/60|78.33%|60/60|
|V06|8|original_with_patterns|46/60|76.67%|60/60|
|V06|8|original_without_patterns|47/60|78.33%|60/60|
|V06|9|original_with_patterns|50/60|83.33%|60/60|
|V06|9|original_without_patterns|48/60|80.00%|60/60|

## scheme3_offline_rerun

|方案|Batch|组|Correct/N|正确率|验证|
|---|---:|---|---:|---:|---|
|BASE|1|original_with_patterns|45/60|75.00%|60/60|
|BASE|1|original_without_patterns|45/60|75.00%|60/60|
|BASE|2|original_with_patterns|46/60|76.67%|60/60|
|BASE|2|original_without_patterns|46/60|76.67%|60/60|
|GUIDED|1|original_with_patterns|47/60|78.33%|60/60|
|GUIDED|1|original_without_patterns|45/60|75.00%|60/60|
|GUIDED|2|original_with_patterns|48/60|80.00%|60/60|
|GUIDED|2|original_without_patterns|45/60|75.00%|60/60|
|SHARED|0|none|47/60|78.33%|60/60|

## 核验与限制

- 共41个cell、2460个不重复运行观测；原方案三断网重跑540、V01–V06断网1440、R00–R03断网合并480。
- 相同题目在不同方案、组或checkpoint重复出现，跨cell合计不表示2460道独立题目的正确率。
- resolved=False 且无infra error为已评分失败；缺分、infra error、映射或补丁哈希不符不会当作错误题填零。
- 未改变任何实验、controller、评分或完成标记；报告读取期间输入哈希复核一致。
- 每个run的有效ID、patch/trajectory哈希、原始评分路径、输入文件哈希见JSON。
- all_patch_and_mapping_checks_passed: True
- all_completion_marker_checks_passed: True

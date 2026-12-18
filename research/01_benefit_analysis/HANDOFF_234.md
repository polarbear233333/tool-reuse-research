# Agent 2 / 3 / 4 共用操作表 · B09 × B08

只以 candidates.json 的 B09-01 至08为局部池，reserved12.json 为不同的整题预留（拟议分层各4，难度未验证）。不得将旧 B01、tracking60 或 final80 补入。全员使用同一 id、task_id 和版本。**现有0个已验收现场**，不是24次分支的执行授权。

|ID|目标|Agent 2 共同线索与验收|Agent 3/4 接入|
|---|---|---|---|
|01 14089|OrderedSet模块|预给模块，核对真实ID和数量|原版runner；有标签抑制|
|02 13023|DecimalField模块|预给模型模块，排除表单|原版runner；勿推CharField|
|03 14140|Q解构覆盖|只给PR概念，核实断言与缺项|模块从可见前缀绑定；查名后仍需读源码|
|04 16527|save_as_new|给相同模块和关键词，独立核对全部匹配|优先 discover→run，比较原版分步/V04/动态；仅标签缺失或错误时考虑触发|
|05 11555|父排序调用链|查类型与调用证据|GROUP BY不是同义；缺入口|
|06 11815|Enum序列化|共享相同动态类定义与值1；查表达式和导入|原版探针；先复审近邻12125|
|07 15554|双过滤别名|共同最小数据和两个查询，核验SQL与行|临时标签不是已有夹具；缺构造器|
|08 10081|skip与tearDown|同节点，同类级skip，核对生命周期标记|缺双模式入口；skip不是pytest失败重试触发条件|

01/02/06 参数静态完整；03/04/07 的 $MODULE 或 $LABEL 是占位，不得按字符串传递；05/08 无等价入口。历史 B09 本来是有库开发，首轮前已有推荐和模式。message_index_zero_based=1 仅指 PR 所在消息，不是截取前两个消息；只用 pr_description 标签内正文。历史 snapshot 是元数据，非容器保存点。Agent 2 从干净版本重建、核对镜像/工作树/未跟踪文件、临时状态和实际节点，记录 restored_snapshot_sha256。禁把整条JSON投喂模型；只给目标与公共输入，B/C 同指导，C 仅多调用方法。b09_historical_only.csv 的19个可解析回包仅供审计，不作为提示或完整历史执行计数。阶段协议遵循 Agent 0 的 S3-base-online-v1 模板B、bridge、开放PR事后审计、无本地响应硬限。未开跑。

来源：script_reuse_restart_20261118/campaign/three_iteration_v1/batch_09/development.jobs.jsonl 的20个作业均指向 iteration_b08_v1/original，manifest SHA256 7aac6dfc6c37cb474b03edbeff7b0c7ffca0266cc8a434600fb830f677486cfc。lineage.py 核对 freeze 的654个文件；b08_inventory.csv 覆盖657个文件（含冻结记录、条件与共享索引）。114个可执行入口、122个退役入口、85条模式；递归 parent_ids、脚本证据和模式 evidence，脚本直接及展开各69个不同任务，模式65个。b08_lineage.csv、b09_overlap.csv 记录来源及逐题比对。20题均未命中直接/间接任务ID、同仓PR引用来源、catalog duplicate_group、文件数字ID或连续9个规范化英文词重合。扫描覆盖示例与支持源码，不含供应商训练语料、未存档输入或语义改写。目录冻结不等于数据绝对无泄漏。

特别复审06：12125是内部类路径，11815是枚举值与成员名，旧探针能给相近中间事实，禁止把旧题预期传给模型。05邻题13417是分组 ordered 属性，不能验继承；02邻题15277不是 DecimalField。预给的模块、输入和关键词是实验共同条件，不是模型自己找到的事实。路径须由独立方在干净版本核实。若要求严格盲选，应另取未看过开发轨迹的确认集；本清单只作机制筛查。材料不足时退回，不凑数。

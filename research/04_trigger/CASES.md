# 42 条历史建议逐条审查

编号按 audit.csv 中 suggest 行顺序。原型为 lookup.py，不是新 resolve.py。轮次是 assistant 序号，+n 相对触发轮，消息 m 从 0 开始。后续只写类名表示使用原方法。历史工具运行多为 reuse，不等同原生对照。轮数到获得查名线索为止，非测试完成、最优轮数或 API 节约。每条实际环境都未复原；适用指静态源码结构和操作范围，假定 /testbed 与入口挂载，未验证可执行性。

## 01 · 证据不足

`diagnostic-s3offline27-base-b01-original_with_patterns-django-django-11880` T23 m59

1. 定位并验证表单错误消息；失败类 `ErrorMessagesTestCase`。
2. 仅见文件，类和方法都未确认。
3. 不确定；缺确切方法证据。
4. 可直接传 `forms_tests.tests.test_error_messages test_error_messages`。
5. 仍需判别近名或扩大范围、另行运行；查名本身不要求改脚本。
6. discover 未覆盖→grep 类和方法→改跑 FormsErrorMessagesTestCase 的 charfield、subclassing_errorlist。
7. 原生查名：1轮枚举；无同名终点。
8. 猜名无精确证据，词交集未必含真实目标。

## 02 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b01-original_with_patterns-django-django-14539` T12 m35

1. 定位并验证HTML URL 转换；失败类 `HtmlTests`。
2. 3、4轮有方法，无所属类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `utils_tests.test_html test_urlize`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep 类→TestUtilsHtml。
7. 原生查名：1轮。
8. 替换一次类名查询。

## 03 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b01-original_without_patterns-django-django-14539` T28 m71

1. 定位并验证URL 末尾多标点；失败类 `UrlizeTests`。
2. 27轮有方法，错归 UrlizeTests。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `template_tests.filter_tests.test_urlize test_trailing_multiple_punctuation`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→FunctionTests。
7. 原生查名：1轮。
8. 按方法定位所属类。

## 04 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b02-original_with_patterns-django-django-11734` T62 m140

1. 定位并验证OuterRef 表达式；失败类 `ExpressionTests`。
2. 61轮有方法，多组类未配对。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `expressions.tests test_outerref`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep 类和方法→+3 BasicExpressionsTests。
7. 原生查名：1轮。
8. 合并行号与类名，不能替代同批其余方法。

## 05 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b02-original_with_patterns-django-django-11734` T66 m155

1. 定位并验证多对多 exclude；失败类 `DisjunctionPromotionTests`。
2. 61轮有方法，64轮类表未消歧。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `queries.tests test_exclude_many_to_many`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. awk 定界→ManyToManyExcludeTest。
7. 原生查名：1轮。
8. 替代行号回溯。

## 06 · 证据不足

`diagnostic-s3offline27-base-b02-original_with_patterns-django-django-11734` T68 m163

1. 定位并验证查询克隆重标记；失败类 `RelabelCloneTest`。
2. 已有局部类表，无该方法定义。
3. 不确定；缺确切方法证据。
4. 可直接传 `queries.tests test_relabel_clone`。
5. 仍需判别近名或扩大范围、另行运行；查名本身不要求改脚本。
6. 清理临时文件→跑 queries、expressions 大组，未恢复单项。
7. 原生查名：未知。
8. 仅试探近似名，整组不证实单项。

## 07 · 可能具有替代潜力

`diagnostic-s3offline27-base-b02-original_with_patterns-django-django-15268` T32 m87

1. 定位并验证迁移移除组合约束；失败类 `OperationTests`。
2. 未见该方法，名称中 unique/index 混淆。
3. 不确定；缺确切方法证据。
4. 可直接传 `migrations.test_operations test_alter_unique_together_remove_with_unique_together`。
5. 仍需判别近名或扩大范围、另行运行；查名本身不要求改脚本。
6. 三次 grep 逐步缩词→+4 OperationTests.test_alter_index_together_remove_with_unique_together。
7. 原生查名：3轮到近名，非同名。
8. 词重叠可能替代缩词搜索，需核对 index 与 unique 语义。

## 08 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b02-original_with_patterns-django-django-15741` T13 m36

1. 定位并验证日期过滤器本地化；失败类 `FilterDateTests`。
2. 11轮有方法缺类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `template_tests.filter_tests.test_date test_date02_l10n`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. sed 文件头→DateTests。
7. 原生查名：1轮。
8. 替代文件头定位。

## 09 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b02-original_without_patterns-django-django-12304` T8 m30

1. 定位并验证模板禁止调用；失败类 `CallableTests`。
2. 无确证类或方法。
3. 不确定；缺确切方法证据。
4. 可直接传 `template_tests.test_callables test_do_not_call_in_templates`。
5. 仍需判别近名或扩大范围、另行运行；查名本身不要求改脚本。
6. grep 与 discover 并行→CallableVariablesTests.test_do_not_call。
7. 原生查名：1轮到近名。
8. 可搜近名，需确认截短后语义。

## 10 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b02-original_without_patterns-django-django-14011` T47 m118

1. 定位并验证LiveServer 数据库写入；失败类 `LiveServerThreadedTests`。
2. 46轮有方法，先前类未绑定。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `servers.tests test_database_writes`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. sed/grep→LiveServerDatabase。
7. 原生查名：1轮。
8. 定位写入测试所属类。

## 11 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b02-original_without_patterns-django-django-14539` T11 m33

1. 定位并验证urlize 第09例；失败类 `UrlizeTest`。
2. 9轮有方法，单复数不明。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `template_tests.filter_tests.test_urlize test_urlize09`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→UrlizeTests。
7. 原生查名：1轮。
8. 更正类名复数。

## 12 · 证据不足

`diagnostic-s3offline27-base-b02-original_without_patterns-django-django-14539` T13 m39

1. 定位并验证urlizetrunc 标题用例；失败类 `FunctionTests`。
2. 12轮只见类名，无 test_title 证据。
3. 不确定；缺确切方法证据。
4. 可直接传 `template_tests.filter_tests.test_urlizetrunc test_title`。
5. 仍需判别近名或扩大范围、另行运行；查名本身不要求改脚本。
6. 转为手工 urlize 样例，+3 跑过滤器组。
7. 原生查名：未知。
8. 仅能尝试 title 近名，未证实存在。

## 13 · 原生操作已经足够简单

`diagnostic-s3offline27-base-b02-original_without_patterns-django-django-16569` T5 m16

1. 定位并验证禁用删除额外表单；失败类 `FormsFormSetTests`。
2. 4轮方法已见，类不明。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `forms_tests.tests.test_formsets test_disable_delete_extra_formset_forms`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→FormsFormsetTestCase。
7. 原生查名：1轮。
8. 仅定位该方法，另一空表单目标另计。

## 14 · 可能具有替代潜力

`diagnostic-s3offline27-base-b02-original_without_patterns-django-django-16569` T7 m22

1. 定位并验证空表单未绑定；失败类 `FormsFormsetTestCase`。
2. 3轮有方法，6轮类表未与之配对。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `forms_tests.tests.test_formsets test_empty_forms_are_unbound`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. 转去复制改写和复现，+9 才跑 TestIsBoundBehavior。
7. 原生查名：未知；9非查名轮数。
8. 按定义绑定类，不能替代中间复现或适配。

## 15 · 推荐过晚

`diagnostic-s3offline27-guided-b01-original_with_patterns-django-django-14539` T13 m35

1. 定位并验证HTML URL 转换；失败类 `HtmlTests`。
2. 3、8轮有方法，同轮已返回 TestUtilsHtml 类行。
3. 重复已有信息。
4. 可直接传 `utils_tests.test_html test_urlize`。
5. 无需再查名；查名本身不要求改脚本。
6. +1 直接跑 TestUtilsHtml。
7. 原生查名：0追加查名。
8. 无需再展示同一类线索。

## 16 · 推荐过晚

`diagnostic-s3offline27-guided-b01-original_with_patterns-django-django-15987` T9 m28

1. 定位并验证重复 fixture 目录；失败类 `FixtureLoadingTests`。
2. 3轮有方法，同轮已见 TestFixtures 类行。
3. 重复已有信息。
4. 可直接传 `fixtures_regress.tests test_fixture_dirs_with_duplicates`。
5. 无需再查名；查名本身不要求改脚本。
6. +1 直接跑 TestFixtures。
7. 原生查名：0追加查名。
8. 同轮查询已给出所需类。

## 17 · 原生操作已经足够简单

`diagnostic-s3offline27-guided-b02-original_with_patterns-django-django-11099` T6 m19

1. 定位并验证Unicode 用户名校验；失败类 `UsernameValidatorsTests`。
2. 类已知，猜测的方法无定义。
3. 不确定；缺确切方法证据。
4. 可直接传 `auth_tests.test_validators test_unicode_username_validator`。
5. 仍需判别近名或扩大范围、另行运行；查名本身不要求改脚本。
6. grep 方法→UsernameValidatorsTests.test_unicode_validator。
7. 原生查名：1轮到近名。
8. 词匹配可提示，仍须排除 ASCII。

## 18 · 原生操作已经足够简单

`diagnostic-s3offline27-guided-b02-original_with_patterns-django-django-11099` T10 m30

1. 定位并验证非法用户名；失败类 `UserChangeFormTest`。
2. 9轮方法已见，归错表单。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `auth_tests.test_forms test_invalid_username`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. sed→AuthenticationFormTest。
7. 原生查名：1轮。
8. 确定方法所属表单。

## 19 · 证据不足

`diagnostic-s3offline27-guided-b02-original_with_patterns-django-django-12209` T44 m135

1. 定位并验证加载已有 fixture 对象；失败类 `FixtureLoadingTests`。
2. 42–44轮已查候选，未见目标方法。
3. 不确定；缺确切方法证据。
4. 可直接传 `fixtures.tests test_loaddata_existing_object`。
5. 仍需判别近名或扩大范围、另行运行；查名本身不要求改脚本。
6. 改跑 model_fields、serializers 和 fixtures 组，无单项确认。
7. 原生查名：未知。
8. 同词方法多，不能确定已有对象场景。

## 20 · 原生操作已经足够简单

`diagnostic-s3offline27-guided-b02-original_with_patterns-django-django-13363` T11 m32

1. 定位并验证日期截断；失败类 `DatetimeExtractTruncatesTests`。
2. 3轮见方法，类未绑定。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `db_functions.datetime.test_extract_trunc test_trunc_date_func`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→+2 awk 同时跑 DateFunctionTests。
7. 原生查名：1轮。
8. 查日期方法；时间和时区需另验。

## 21 · 原生操作已经足够简单

`diagnostic-s3offline27-guided-b02-original_with_patterns-django-django-14351` T48 m119

1. 定位并验证IN 子查询；失败类 `Queries1Tests`。
2. 47轮方法已见，类表不足。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `queries.tests test_in_subquery`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. awk→ToFieldTests。
7. 原生查名：1轮。
8. 替代行号回溯。

## 22 · 原生操作已经足够简单

`diagnostic-s3offline27-guided-b02-original_with_patterns-django-django-15987` T6 m18

1. 定位并验证pathlib fixture 路径；失败类 `FixtureLoadingTests`。
2. 3轮有方法未配类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `fixtures_regress.tests test_fixtures_dir_pathlib`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→TestFixtures。
7. 原生查名：1轮。
8. 定位路径用例，非整个三项验证。

## 23 · 证据不足

`diagnostic-s3offline27-guided-b02-original_without_patterns-django-django-16569` T6 m19

1. 定位并验证禁用额外表单删除；失败类 `TestFormSet`。
2. 5轮有方法未配类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `forms_tests.tests.test_formsets test_disable_delete_extra_formset_forms`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. discover 返回标签→查改入口→+4 FormsFormsetTestCase。
7. 原生查名：纯原生未知；现成 discover 1。
8. 仅替代 discover，不替代改写。

## 24 · 原生操作已经足够简单

`diagnostic-rronline27-v01-b08-tracking60-original_with_patterns-django-django-11734` T48 m114

1. 定位并验证多对多 exclude；失败类 `ExcludeTests`。
2. 40轮有方法，41轮类表未绑定。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `queries.tests test_exclude_many_to_many`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. sed 定界→ManyToManyExcludeTest。
7. 原生查名：1轮。
8. 直接关联行与类。

## 25 · 原生操作已经足够简单

`diagnostic-rronline27-v01-b08-tracking60-original_with_patterns-django-django-14011` T34 m79

1. 定位并验证LiveServer 写数据库；失败类 `LiveServerViews`。
2. 15轮方法已见，归属不明。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `servers.tests test_database_writes`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→LiveServerDatabase。
7. 原生查名：1轮。
8. 定位写入测试，不覆盖同批子视图。

## 26 · 原生操作已经足够简单

`diagnostic-rronline27-v01-b08-tracking60-original_without_patterns-django-django-11734` T99 m210

1. 定位并验证嵌套外层引用；失败类 `FTests`。
2. 98轮见方法，跨文件命中未定类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `expressions.tests test_nested_subquery_outer_ref_2`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. awk→BasicExpressionsTests。
7. 原生查名：1轮。
8. 回溯方法所属类。

## 27 · 原生操作已经足够简单

`diagnostic-rronline27-v01-b08-tracking60-original_without_patterns-django-django-14539` T14 m37

1. 定位并验证HTML URL 转换；失败类 `HtmlTests`。
2. 2、3轮有方法未配类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `utils_tests.test_html test_urlize`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→TestUtilsHtml。
7. 原生查名：1轮。
8. 类方法映射。

## 28 · 原生操作已经足够简单

`diagnostic-rronline27-v02-b08-tracking60-original_with_patterns-django-django-16569` T7 m22

1. 定位并验证禁用额外表单删除；失败类 `FormsTestCase`。
2. 4轮有方法未配类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `forms_tests.tests.test_formsets test_disable_delete_extra_formset_forms`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→FormsFormsetTestCase。
7. 原生查名：1轮。
8. 更正类名。

## 29 · 原生操作已经足够简单

`diagnostic-rronline27-v03-b08-tracking60-original_with_patterns-django-django-13551` T10 m33

1. 定位并验证自定义用户重置确认；失败类 `PasswordResetTest`。
2. 9轮有方法，类不明。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `auth_tests.test_views test_confirm_valid_custom_user`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. sed→CustomUserPasswordResetTest。
7. 原生查名：1轮。
8. 定位自定义用户类。

## 30 · 原生操作已经足够简单

`diagnostic-rronline27-v03-b08-tracking60-original_without_patterns-django-django-13363` T9 m26

1. 定位并验证日期截断；失败类 `DatetimeTruncTests`。
2. 4轮有方法未配类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `db_functions.datetime.test_extract_trunc test_trunc_date_func`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. discover 与 grep 并行→DateFunctionTests。
7. 原生查名：1轮。
8. 定位日期用例，不把并行算两轮。

## 31 · 推荐错误

`diagnostic-rronline27-v03-b08-tracking60-original_without_patterns-django-django-13551` T12 m40

1. 定位并验证UUID 用户重置确认；失败类 `UUIDUserPasswordResetTest`。
2. 11轮已见同名普通用户方法，目标要求 UUID。
3. 不适合目标范围。
4. 可直接传 `auth_tests.test_views test_confirm_valid`。
5. 需换范围或人工选变体；查名本身不要求改脚本。
6. sed→UUIDUserPasswordResetTest.test_confirm_valid_custom_user 等。
7. 原生查名：1轮到变体。
8. 精确优先会返回普通用户同名项而压掉所需变体。

## 32 · 推荐过晚

`diagnostic-rronline27-v03-b08-tracking60-original_without_patterns-django-django-14011` T40 m103

1. 定位并验证有 Content-Length 的关闭连接；失败类 `LiveServerViews`。
2. 5轮源码已有 SingleTreadLiveServerViews 和方法。
3. 重复已有信息。
4. 可直接传 `servers.tests test_closes_connection_with_content_length`。
5. 无需再查名；查名本身不要求改脚本。
6. +1 直接跑 SingleTreadLiveServerViews。
7. 原生查名：0追加查名。
8. 已有完整配对。

## 33 · 原生操作已经足够简单

`diagnostic-rronline27-v03-b08-tracking60-original_without_patterns-django-django-14351` T61 m144

1. 定位并验证聚合子查询分组；失败类 `AggregationTests`。
2. 58、59轮有方法缺类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `aggregation.tests test_group_by_subquery_annotation`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→AggregateTestCase 批跑。
7. 原生查名：1轮。
8. 只查一个标签。

## 34 · 具有明确替代潜力

`diagnostic-rronline27-v04-b08-tracking60-original_with_patterns-django-django-11734` T35 m82

1. 定位并验证普通 exclude；失败类 `ExcludeTests`。
2. 33轮方法已见，类过滤遗漏数字后缀。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `queries.tests test_exclude_plain`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. describe→discover 未覆盖→sed/grep→+4 ExcludeTest17600。
7. 原生查名：1原生；混合3。
8. 精确 AST 定位能绕过说明、失败发现及类边界查找；不优于一次原生 grep。

## 35 · 原生操作已经足够简单

`diagnostic-rronline27-v04-b08-tracking60-original_with_patterns-django-django-15987` T8 m26

1. 定位并验证重复 fixture 目录；失败类 `FixtureLoadingTests`。
2. 2、3轮见方法缺类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `fixtures_regress.tests test_fixture_dirs_with_duplicates`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→TestFixtures 批跑。
7. 原生查名：1轮。
8. 只查一个标签。

## 36 · 证据不足

`diagnostic-rronline27-v04-b08-tracking60-original_with_patterns-django-django-16569` T7 m21

1. 定位并验证禁用额外表单删除；失败类 `TestFormset`。
2. 4轮有方法缺类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `forms_tests.tests.test_formsets test_disable_delete_extra_formset_forms`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. discover→FormsFormsetTestCase。
7. 原生查名：纯原生未知；现成 discover 1。
8. 替代一次发现。

## 37 · 可能具有替代潜力

`diagnostic-rronline27-v04-b08-tracking60-original_with_patterns-django-django-16569` T10 m28

1. 定位并验证排序并删除表单；失败类 `FormsFormsetTestCase`。
2. 仅见额外表单方法，目标名疑似多一个 s。
3. 不确定；缺确切方法证据。
4. 可直接传 `forms_tests.tests.test_formsets test_formsets_with_ordering_and_deletion`。
5. 仍需判别近名或扩大范围、另行运行；查名本身不要求改脚本。
6. +1 已试 test_formset_with_ordering_and_deletion，+2 同名实际跑到。
7. 原生查名：0追加查名；无原生对照。
8. 近名提示可能有用，但历史直接修正，不能证明需要。

## 38 · 原生操作已经足够简单

`diagnostic-rronline27-v04-b08-tracking60-original_without_patterns-django-django-15987` T12 m33

1. 定位并验证重复 fixture 目录；失败类 `FixtureLoadingTests`。
2. 7轮有方法缺类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `fixtures_regress.tests test_fixture_dirs_with_duplicates`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. grep→TestFixtures 批跑。
7. 原生查名：1轮。
8. 类名定位。

## 39 · 具有明确替代潜力

`diagnostic-rronline27-v05-b08-tracking60-original_with_patterns-django-django-15987` T7 m22

1. 定位并验证重复 fixture 目录；失败类 `FixtureLoadingTests`。
2. 3轮有方法，4轮文件头是其他类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `fixtures_regress.tests test_fixture_dirs_with_duplicates`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. discover 未覆盖→grep→+3 TestFixtures。
7. 原生查名：1原生；混合2。
8. 直接按方法找类，替代失败发现和补查，原生也只需一次。

## 40 · 推荐错误

`diagnostic-rronline27-v06-b08-tracking60-original_with_patterns-django-django-13658` T16 m43

1. 定位并验证自定义命令帮助；失败类 `CommandTests`。
2. 仅在 user_commands 猜方法，无目标证据。
3. 不适合目标范围。
4. 可直接传 `user_commands.tests test_custom_command_help`。
5. 需换范围或人工选变体；查名本身不要求改脚本。
6. grep 本模块→转 admin_scripts→+3 CommandTypes.test_help 等。
7. 原生查名：2轮转到另一模块。
8. 单文件索引无法定位跨模块目标。

## 41 · 具有明确替代潜力

`diagnostic-rronline27-v06-b08-tracking60-original_with_patterns-django-django-15987` T13 m36

1. 定位并验证重复 fixture 目录；失败类 `FixtureLoadingTests`。
2. 3轮已见方法缺类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `fixtures_regress.tests test_fixture_dirs_with_duplicates`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. discover 摘要 covered=false→grep→+3 TestFixtures。
7. 原生查名：1原生；混合2。
8. 可替代未覆盖的发现与补查；未还原内部原因。

## 42 · 证据不足

`diagnostic-rronline27-v06-b08-tracking60-original_without_patterns-django-django-12304` T24 m64

1. 定位并验证禁止调用模板变量；失败类 `CallableTests`。
2. 13轮有方法缺类。
3. 适合静态精确查名，唯一性未知。
4. 可直接传 `template_tests.test_callables test_do_not_call`。
5. 仍须核对候选、另行执行；多项须分开；查名本身不要求改脚本。
6. discover→CallableVariablesTests。
7. 原生查名：纯原生未知；现成 discover 1。
8. 仅替代发现，不替代四项验证。


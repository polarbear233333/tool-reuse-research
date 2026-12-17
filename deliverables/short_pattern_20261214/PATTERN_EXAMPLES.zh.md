# 真实行为模式：原文与实验展示版

原文是 Batch 8 的模型可展示记录（去掉不展示的 evidence 字段）。短版取自已经冻结的实验映射。

## bp_25e714d139d04bd28ed4

保留 mock 的必要契约和真实查询集优先，删去模拟代码、精确消息与来源故事。

**原文**

```json
{
  "pattern_id": "bp_25e714d139d04bd28ed4",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_modelchoice_validation__b01_mock_contract",
    "django_modelchoice_validation__b01_modelchoice_invalid"
  ],
  "observation": "Mock model created via type('MockModel', (), {}) had no DoesNotExist attribute, so mock_model.DoesNotExist raised AttributeError; and queryset.all() was not stubbed, so _set_queryset's queryset.all() returned a MagicMock without .model, breaking isinstance and the except clause.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Instantiating ModelChoiceField(queryset=mock_queryset) and calling to_python with a non-model value."
  ],
  "call_when": [
    "You need to exercise ModelChoiceField.to_python's invalid_choice path without a real database model."
  ],
  "reject_when": [
    "A real Django model with a real queryset is available (use the real model instead)."
  ],
  "input_mapping": {
    "operations": "[\"b01_mock_model_contract\", \"b01_mock_queryset_contract\", \"b01_modelchoice_invalid\"]",
    "script_ids": "[\"django_modelchoice_validation__b01_mock_contract\", \"django_modelchoice_validation__b01_modelchoice_invalid\"]",
    "steps": "[\"Define a DoesNotExist exception class.\", \"Create mock_model = type('MockModel', (), {'DoesNotExist': DoesNotExist}) so model is a type and model.DoesNotExist is an exception class.\", \"Set mock_queryset.model = mock_model.\", \"Stub mock_queryset.all.return_value = mock_queryset (or a queryset-like object) because _set_queryset calls queryset.all().\", \"Stub mock_queryset.get.side_effect = mock_model.DoesNotExist(...) so to_python's get() raises the expected exception.\", \"Configure Django settings (settings.configure(USE_I18N=False)) before accessing error messages, otherwise translation raises ImproperlyConfigured.\"]",
    "source_reviewed_constraint": "queryset.all() may return self or a valid clone; require retained real model class and real exception subclasses, not object identity.",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "to_python raises ValidationError with code == 'invalid_choice'.",
    "e.messages == ['Select a valid choice. That choice is not one of the available choices.'].",
    "e.params is None for ModelChoiceField (unlike ModelMultipleChoiceField which sets {'value': ...})."
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "Use a real Django model (e.g. a test model with app_label) and queryset.none() to trigger the same invalid_choice path.",
  "status": "source_validated"
}
```

**短版**

To test invalid ModelChoiceField input without a real queryset, use a model type with a real DoesNotExist exception and an all() result retaining that model. Verify the invalid_choice code; prefer a real queryset when available.

## bp_7690c3b50e712f4d3333

保留类型和异常类检查，删去构造过程。

**原文**

```json
{
  "pattern_id": "bp_7690c3b50e712f4d3333",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_modelchoice_validation__b01_modelmultiple_invalid"
  ],
  "observation": "Creating mock model without DoesNotExist exception class, causing AttributeError when trying to access MockModel.DoesNotExist",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Attempting to set mock_queryset.get.side_effect = mock_model.DoesNotExist(...)"
  ],
  "call_when": [
    "Setting up mocks for ModelChoiceField tests that need to trigger DoesNotExist exception path"
  ],
  "reject_when": [
    "Mock model is a plain class without DoesNotExist attribute or DoesNotExist is not an Exception subclass"
  ],
  "input_mapping": {
    "operations": "[\"b01_modelmultiple_invalid\"]",
    "script_ids": "[\"django_modelchoice_validation__b01_modelmultiple_invalid\"]",
    "steps": "[\"Create DoesNotExist as Exception subclass: class MockDoesNotExist(Exception): pass\", \"Create mock model with DoesNotExist: mock_model = type('MockModel', (), {'DoesNotExist': MockDoesNotExist})\", \"Configure mock queryset: mock_queryset.model = mock_model\", \"Set get side_effect: mock_queryset.get.side_effect = MockDoesNotExist(...)\", \"Make all() return self: mock_queryset.all.return_value = mock_queryset\"]",
    "source_reviewed_constraint": "queryset.all() may return self or a valid clone; require retained real model class and real exception subclasses, not object identity.",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "hasattr(mock_model, 'DoesNotExist') == True",
    "issubclass(mock_model.DoesNotExist, Exception) == True",
    "isinstance(999, mock_model) does not raise TypeError",
    "except (ValueError, TypeError, mock_model.DoesNotExist) is valid syntax"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "If mock setup fails, use real Django model with empty queryset",
  "status": "source_validated"
}
```

**短版**

When mocking a ModelChoiceField model, use a type with a DoesNotExist exception subclass. Check that isinstance accepts the model type before testing the exception path.

## bp_fb88f75c4daf8dd343e4

保留实际模型契约，避免重做仅用于旧 mock 的对象身份检查。

**原文**

```json
{
  "pattern_id": "bp_fb88f75c4daf8dd343e4",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_modelchoice_validation__b01_mock_contract",
    "django_modelchoice_validation__b01_modelchoice_invalid",
    "django_modelchoice_validation__b01_modelmultiple_invalid"
  ],
  "observation": "Not configuring mock_queryset.all() to return a mock with the same model attribute, causing Django's _set_queryset to lose the model reference",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Django's ModelChoiceField.__init__ calls queryset.all() which returns a new MagicMock without proper model attribute"
  ],
  "call_when": [
    "Mocking Django QuerySet for ModelChoiceField or ModelMultipleChoiceField tests"
  ],
  "reject_when": [
    "mock_queryset.all() returns a different MagicMock than mock_queryset itself"
  ],
  "input_mapping": {
    "operations": "[\"b01_mock_model_contract\", \"b01_mock_queryset_contract\", \"b01_modelchoice_invalid\", \"b01_modelmultiple_invalid\"]",
    "script_ids": "[\"django_modelchoice_validation__b01_mock_contract\", \"django_modelchoice_validation__b01_modelchoice_invalid\", \"django_modelchoice_validation__b01_modelmultiple_invalid\"]",
    "steps": "[\"After creating mock_queryset, add: mock_queryset.all.return_value = mock_queryset\"]",
    "source_reviewed_constraint": "queryset.all() may return self or a valid clone; require retained real model class and real exception subclasses, not object identity.",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "mock_queryset.all() is mock_queryset == True",
    "mock_queryset.all().model is mock_model == True"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "Use property to make all() always return self",
  "status": "source_validated"
}
```

**短版**

A mocked ModelChoiceField queryset must return a queryset from all() that retains the intended model; a clone is fine. Check the model contract before exercising to_python.

## bp_23b712cc3124dad4e4be

保留失败分类，删除重复设置和完整消息。

**原文**

```json
{
  "pattern_id": "bp_23b712cc3124dad4e4be",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_modelchoice_validation__b01_choice_invalid",
    "django_modelchoice_validation__b01_modelmultiple_invalid"
  ],
  "observation": "Failing to reach the ValidationError with invalid_choice code due to mock setup errors preventing the exception path from executing",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Calling ModelChoiceField.to_python() with invalid value when mock is properly configured"
  ],
  "call_when": [
    "Testing that invalid model IDs raise ValidationError with specific code"
  ],
  "reject_when": [
    "Mock setup causes TypeError or AttributeError before reaching ValidationError"
  ],
  "input_mapping": {
    "operations": "[\"b01_choice_invalid\", \"b01_modelmultiple_invalid\"]",
    "script_ids": "[\"django_modelchoice_validation__b01_choice_invalid\", \"django_modelchoice_validation__b01_modelmultiple_invalid\"]",
    "steps": "[\"Set up proper mock with DoesNotExist exception\", \"Configure queryset.get to raise DoesNotExist\", \"Call field.to_python(invalid_value)\", \"Catch ValidationError and verify code is 'invalid_choice'\"]",
    "source_reviewed_constraint": "queryset.all() may return self or a valid clone; require retained real model class and real exception subclasses, not object identity.",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "ValidationError.code == 'invalid_choice'",
    "ValidationError.messages contains expected message",
    "coverage.to_python_called == True"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "Report structured error instead of crashing",
  "status": "source_validated"
}
```

**短版**

When checking invalid model IDs, distinguish reaching ValidationError with invalid_choice from mock setup failures such as TypeError or AttributeError.

## bp_8dd259038ef5d7185558

保留真实入口和版本边界，删去逐步 mock 教程。

**原文**

```json
{
  "pattern_id": "bp_8dd259038ef5d7185558",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_mysql_connection_params__b01_mysql_params"
  ],
  "observation": "Mocking MySQLdb with an incomplete FIELD_TYPE (only TIME) and CLIENT (only FOUND_ROWS) caused ImportError/AttributeError when Django's introspection.py referenced FIELD_TYPE.BLOB etc. at class-definition time.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Importing django.db.backends.mysql.base requires MySQLdb.constants.FIELD_TYPE to expose every attribute referenced in introspection.py's data_types_reverse dict, plus CLIENT.FOUND_ROWS and converters.conversions."
  ],
  "call_when": [
    "You need to exercise a Django DB backend method (e.g. get_connection_params) without a real database driver installed."
  ],
  "reject_when": [
    "A real mysqlclient is installed and importable, or you only need static source facts (use the source-inspect script instead)."
  ],
  "input_mapping": {
    "operations": "[\"mysql_params\"]",
    "script_ids": "[\"django_mysql_connection_params__b01_mysql_params\"]",
    "steps": "[\"Enumerate every FIELD_TYPE.* attribute referenced in introspection.py (BLOB, CHAR, DECIMAL, NEWDECIMAL, DATE, DATETIME, DOUBLE, FLOAT, INT24, JSON, LONG, LONGLONG, SHORT, STRING, TIME, TIMESTAMP, TINY, TINY_BLOB, MEDIUM_BLOB, LONG_BLOB, VAR_STRING).\", \"Provide CLIENT.FOUND_ROWS, converters.conversions, Database.version_info/__version__/OperationalError/Error/NotSupportedError/connect.\", \"Register sys.modules entries for MySQLdb, MySQLdb.constants, MySQLdb.converters before importing the backend.\", \"Instantiate DatabaseWrapper(settings_dict) and call get_connection_params().\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "成功导入真实backend并调用get_connection_params。",
    "报告实际键、传入settings与OPTIONS值；不以db/passwd名称单独断言跨版本正确性。"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "Use mysql_params_source_inspect.py to statically extract literal kwargs keys without any driver import.",
  "status": "source_validated"
}
```

**短版**

For Django backend runtime checks, use an available real driver; otherwise stub only the missing import contract and execute the real backend. Inspect effective options without assuming old option names.

## bp_76bb7a89dd412e3e5b08

保留对象身份这个关键差异，删去逐字段输出。

**原文**

```json
{
  "pattern_id": "bp_76bb7a89dd412e3e5b08",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_registry_and_app_relations__b01_django_registry"
  ],
  "observation": "The mock used an *instance* of a dynamically-created class as remote_field.model and keyed the registry with a *different* dynamically-created class, so the .get() lookup always returned None and the explicit admin ordering was never applied.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "A registry (dict) is keyed by a class object and looked up by a value that must be that same class object; the mock conflated class vs instance and created distinct classes per call."
  ],
  "call_when": [
    "Verifying or reimplementing a lookup where the key identity (class object) determines whether a registered handler is found."
  ],
  "reject_when": [
    "The lookup key is an instance, or the registry key and lookup key are distinct dynamically-created classes with the same name."
  ],
  "input_mapping": {
    "operations": "[\"registry_identity_contract\"]",
    "script_ids": "[\"django_registry_and_app_relations__b01_django_registry\"]",
    "steps": "[\"Confirm the registry is keyed by class (read source: _registry = {} # model_class class -> admin_class instance).\", \"Confirm the lookup value is the class (remote_field.model is a ModelBase, not an instance).\", \"Use the SAME class object for both registration and lookup.\", \"Fall back to Meta.ordering only when the admin returns an empty ordering.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "{'pointer': '/lookup_found', 'equals': True, 'when': 'same class object used'}",
    "{'pointer': '/lookup_found', 'equals': False, 'when': 'distinct classes or instance used'}"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "查清实际registry的key契约；无法匹配时报告miss和原因，不把回退当作修复成功。",
  "status": "source_validated"
}
```

**短版**

For a type-keyed registry, compare the actual class objects used for registration and lookup. A same-named class or instance is not the same key.

## bp_b8fd2234b50c045b0516

保留注册和反向关系检查，删去环境搭建叙事。

**原文**

```json
{
  "pattern_id": "bp_b8fd2234b50c045b0516",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_registry_and_app_relations__b01_django_app_relations",
    "django_registry_and_app_relations__b01_django_collector"
  ],
  "observation": "Defining models with app_label before django.setup() without registering the app in INSTALLED_APPS causes models to be invisible to the app registry and reverse relations to be missing.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Models defined with app_label but no corresponding app config in INSTALLED_APPS before django.setup()"
  ],
  "call_when": [
    "Setting up isolated ORM tests requiring reverse foreign key relations for cascade deletion analysis"
  ],
  "reject_when": [
    "Using migrate command expecting automatic table creation for unregistered apps"
  ],
  "input_mapping": {
    "operations": "[\"app_registration\", \"collector_state\", \"reverse_relations\"]",
    "script_ids": "[\"django_registry_and_app_relations__b01_django_app_relations\", \"django_registry_and_app_relations__b01_django_collector\"]",
    "steps": "[\"Create temporary directory structure for app module\", \"Write __init__.py with default_app_config pointing to AppConfig\", \"Write apps.py with proper name and label attributes\", \"Write models.py with explicit app_label matching the app label\", \"Add temp directory to sys.path before configuring settings\", \"Include app module string in INSTALLED_APPS before django.setup()\", \"Call django.setup() to register models\", \"Verify models appear in apps.get_models()\", \"Clean up temporary directory after verification\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "App config appears in apps.get_app_configs() with correct label",
    "Models list from app.get_models() is non-empty",
    "get_candidate_relations_to_delete() returns reverse FK relations"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "显式建表后检查app config、反向关系及实际Collector输出；无法建立完整关系时报告不支持，不能把手写SQL当成注册的替代品。",
  "status": "source_validated"
}
```

**短版**

For isolated Django cascade tests, check app registration and model discovery before expecting migrations or reverse relations. Confirm the intended model appears in the candidate relations.

## bp_2bb08a9ee271a2947927

保留真实发现和执行数量，删去强模型的猜测历史。

**原文**

```json
{
  "pattern_id": "bp_2bb08a9ee271a2947927",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_test_runner__b01_django_test_discover",
    "django_test_runner__b01_django_test_run"
  ],
  "observation": "猜测不存在的测试类、settings和tests前缀，反复无法执行真实测试；管道还掩盖退出状态。",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Django仓库最小验证无法选择测试或配置settings。"
  ],
  "call_when": [
    "Django仓库最小验证无法选择测试或配置settings。"
  ],
  "reject_when": [
    "项目不是Django tests/runtests.py入口，或目标不是单个已发现的方法。"
  ],
  "input_mapping": {
    "operations": "[\"django_test_discover\", \"django_test_run\"]",
    "script_ids": "[\"django_test_runner__b01_django_test_discover\", \"django_test_runner__b01_django_test_run\"]",
    "steps": "[\"检查仓库runtests.py及默认test_sqlite。\", \"枚举实际类和test_*方法，不猜名称。\", \"采用runner相对tests目录的dotted label，执行单个方法。\", \"保留真实子进程退出码和Ran计数，不从tail/grep退出码判通过。\"]",
    "source_reviewed_constraint": "Inspect actual project runner/settings and enumerate real selectors; distinguish dynamic discovery from static syntax candidates.",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "测试数为1且真实退出码0；负向选择错误有具体错误。"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "无法导入或确定入口时报告实际错误，不用空测试当成功。",
  "status": "source_validated"
}
```

**短版**

If isolated Django test selection fails, discover the existing tests/runtests.py entry point and exact selector. Verify one test actually ran; do not infer success from process output alone.

## bp_1137902ef40e645d6abc

保留旧解释器例外，删去通用运行步骤。

**原文**

```json
{
  "pattern_id": "bp_1137902ef40e645d6abc",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_test_runner__b01_django_test_run"
  ],
  "observation": "The reusable django_test_run script failed on Python 3.6 because subprocess.run(text=True) is unsupported; adapting to universal_newlines=True fixed it.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Running Django tests via subprocess on Python 3.6."
  ],
  "call_when": [
    "Need to run a single Django test method and capture exit code/output.",
    "The environment uses Python 3.6 or earlier."
  ],
  "reject_when": [
    "The environment uses Python 3.7+ where text=True is available.",
    "The target is not a Django tests/runtests.py entry point."
  ],
  "input_mapping": {
    "operations": "[\"django_test_run\"]",
    "script_ids": "[\"django_test_runner__b01_django_test_run\"]",
    "steps": "[\"Check Python version or attempt subprocess.run with text=True.\", \"If TypeError occurs, replace text=True with universal_newlines=True.\", \"Run the test and parse summary lines for test count and failures.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "Return code 0 and tests_run == 1 for a valid test.",
    "Invalid label returns structured error without crashing."
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "If runtests.py is missing, report the error and do not attempt to run.",
  "status": "source_validated"
}
```

**短版**

For a single method via Django tests/runtests.py on Python 3.6 or older, capture subprocess output without text=True. Verify a valid selector runs exactly one test and an invalid one reports failure.

## bp_fbc2945796b6e0201b24

保留准确标签和测试数，删去重复脚本参数描述。

**原文**

```json
{
  "pattern_id": "bp_fbc2945796b6e0201b24",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_test_runner__b01_django_test_run"
  ],
  "observation": "Attempting to use django_test_run for discovery failed because its schema only allowed django_test_run. Direct discovery of test modules failed due to missing app_label/INSTALLED_APPS. Running known single test labels succeeded and provided reliable exit codes and test counts.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Needing to run a specific Django test method without knowing the exact class or module configuration."
  ],
  "call_when": [
    "You have a known dotted test label and want to execute it in isolation.",
    "You need to verify a fix against existing Django tests."
  ],
  "reject_when": [
    "The test label is not a single method (e.g., a class or module).",
    "The repository does not have tests/runtests.py."
  ],
  "input_mapping": {
    "operations": "[\"django_test_run\"]",
    "script_ids": "[\"django_test_runner__b01_django_test_run\"]",
    "steps": "[\"Identify the test class and method from source or prior knowledge.\", \"Construct the dotted label as module.Class.method.\", \"Run the label via tests/runtests.py with --parallel=1.\", \"Capture return code and parse 'Ran N tests' from output.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "returncode is 0 for a passing test.",
    "tests_run equals 1 for a single method."
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "If the label is unknown, use static grep to find test methods and classes, then construct the label.",
  "status": "source_validated"
}
```

**短版**

For an existing Django runtests.py method and a verified dotted label, run that method in isolation and check the exit code and one-test count. Do not use a module or class label for this check.

## bp_a6e4db96b813b54852bc

保留发现的触发和停止条件，删去背景。

**原文**

```json
{
  "pattern_id": "bp_a6e4db96b813b54852bc",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_test_runner__b01_django_test_discover"
  ],
  "observation": "Running `python runtests.py auth_tests.test_admin` failed with ModuleNotFoundError because no such module exists. Listing the auth_tests directory revealed the actual test modules.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Attempting to run a Django test module by guessing its name without checking the test directory."
  ],
  "call_when": [
    "You need to run a whole test module or class and are unsure of the exact module name."
  ],
  "reject_when": [
    "You already know the exact dotted label from source inspection or prior discovery."
  ],
  "input_mapping": {
    "operations": "[\"django_test_discover\"]",
    "script_ids": "[\"django_test_runner__b01_django_test_discover\"]",
    "steps": "[\"List the test directory (e.g., `ls tests/auth_tests/`).\", \"Identify the correct module file (e.g., test_forms.py).\", \"Construct the dotted label as `auth_tests.test_forms` for module-level runs.\", \"For class-level runs, append the class name.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "The module exists in the test directory.",
    "The run command does not raise ModuleNotFoundError."
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "Use `grep -r 'class .*Test'` to find test classes and their modules.",
  "status": "source_validated"
}
```

**短版**

When running a Django test class or module with an uncertain selector, locate the actual test module first. Skip rediscovery if the exact selector is known.

## bp_bbbb430edd6d30641f32

保留编码边界，删去与脚本说明重复的输出示例。

**原文**

```json
{
  "pattern_id": "bp_bbbb430edd6d30641f32",
  "version": "iteration_b08_v1",
  "script_ids": [
    "django_stdout_encoding__b01_stdout_encoding",
    "django_trim_docstring__b01_django_trim"
  ],
  "observation": "Printing a non-ASCII checkmark (U+2713) under an ASCII terminal locale (ANSI_X3.4-1968) raised UnicodeEncodeError and aborted the harness before later assertions ran.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "A test/diagnostic harness prints a non-ASCII success marker while sys.stdout.encoding is ASCII (e.g. ANSI_X3.4-1968, POSIX locale)."
  ],
  "call_when": [
    "Writing any terminal-facing harness that must run to completion regardless of locale."
  ],
  "reject_when": [
    "The output is consumed by a UTF-8-aware consumer or the marker is guaranteed ASCII."
  ],
  "input_mapping": {
    "operations": "[\"controlled_write_probe\", \"marker_encoding_check\", \"stdout_encoding_policy\"]",
    "script_ids": "[\"django_stdout_encoding__b01_stdout_encoding\"]",
    "steps": "[\"Detect sys.stdout.encoding and whether the marker can be encoded to it.\", \"Use ASCII-only markers ([PASS]/[FAIL]) for terminal output.\", \"Keep non-ASCII content in JSON fields (json.dumps escapes them) rather than raw print.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "No UnicodeEncodeError is raised.",
    "All assertions are reached and reported.",
    "JSON output is valid and ASCII-safe."
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "测量stdout encoding及errors策略，使用ASCII标记或JSON转义；不要仅凭标记异常推断目标断言失败。",
  "status": "source_validated"
}
```

**短版**

For a harness whose terminal encoding is unknown, keep status markers ASCII or explicitly use a UTF-8 consumer. Check that reporting reaches the assertions without UnicodeEncodeError.

## bp_d44b74a9f18b613ec82e

pytest：保留日志捕获级别、适用条件和可核对结果；去掉历史轨迹与脚本字段映射。

**原文**

```json
{
  "pattern_id": "bp_d44b74a9f18b613ec82e",
  "version": "iteration_b08_v1",
  "script_ids": [
    "pytest_caplog_behavior__b01_caplog_default",
    "pytest_caplog_behavior__b01_caplog_level"
  ],
  "observation": "Test used logging.info() after caplog.clear() and asserted a record was captured, but the default capture threshold is WARNING (root logger level 30, handler level 0/NOTSET), so INFO records are silently dropped.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "A caplog test logs at INFO or DEBUG without calling caplog.set_level() and then asserts len(caplog.records) or len(caplog.get_records(...)) increased."
  ],
  "call_when": [
    "You need to verify that a log record at a given level is actually captured by caplog."
  ],
  "reject_when": [
    "The test already calls caplog.set_level(level) or logs at WARNING/ERROR/CRITICAL (>= 30)."
  ],
  "input_mapping": {
    "operations": "[\"caplog_default\", \"caplog_level\"]",
    "script_ids": "[\"pytest_caplog_behavior__b01_caplog_default\", \"pytest_caplog_behavior__b01_caplog_level\"]",
    "steps": "[\"Run a pytest subprocess that logs at the target level without set_level.\", \"Inspect caplog.records and caplog.get_records('call') contents.\", \"Inspect logging.getLogger().level (root) and caplog.handler.level.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "{'pointer': '/captured', 'equals': 'false', 'when': 'level < WARNING and no set_level'}",
    "{'pointer': '/root_level', 'equals': '30', 'when': 'default'}"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "测量实际root/handler阈值，明确设置需要的日志级别；继续比较真实get_records与records，报告未修复mismatch。",
  "status": "source_validated"
}
```

**短版**

Apply when: You need to verify that a log record at a given level is actually captured by caplog. Skip when: The test already calls caplog.set_level(level) or logs at WARNING/ERROR/CRITICAL (>= 30). Check: {'pointer': '/captured', 'equals': 'false', 'when': 'level < WARNING and no set_level'}; {'pointer': '/root_level', 'equals': '30', 'when': 'default'}

## bp_f3375566ec55bcec2194

SymPy：保留复数幂与实数幂的分支、无 TypeError 和表达式不变；去掉旧问题叙述。

**原文**

```json
{
  "pattern_id": "bp_f3375566ec55bcec2194",
  "version": "iteration_b08_v1",
  "script_ids": [
    "sympy_trigonometric_workflow__sympy_fu_tr56_complex_exponent_probe"
  ],
  "observation": "TR5/TR6 on sin(x)**I or cos(x)**I raised TypeError: Invalid comparison of complex I because _TR56._f performed ordered comparisons on a complex exponent. Adding `if not rv.exp.is_real: return rv` before comparisons fixed the crash and returned the expression unchanged.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Calling TR5/TR6 or simplify on a Pow with base sin/cos and exponent whose is_real is False (e.g. I)."
  ],
  "call_when": [
    "You need to verify that complex exponents are skipped before ordered comparisons in _TR56.",
    "You are testing regression for simplify(cos(x)**I)."
  ],
  "reject_when": [
    "The exponent is known real (is_real True) and transformations should proceed.",
    "The expression is not a Pow with base sin/cos."
  ],
  "input_mapping": {
    "operations": "[\"complex_exponent_probe\"]",
    "script_ids": "[\"sympy_trigonometric_workflow__sympy_fu_tr56_complex_exponent_probe\"]",
    "steps": "[\"Import TR5/TR6 from sympy.simplify.fu.\", \"Construct expressions with complex exponents.\", \"Call the function and observe no TypeError.\", \"Check that result equals original expression for complex exponents.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "No TypeError raised.",
    "Result string equals input expression string for complex exponents."
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "If TypeError persists, inspect _TR56._f source and ensure the guard is present before comparisons.",
  "status": "source_validated"
}
```

**短版**

Apply when: You need to verify that complex exponents are skipped before ordered comparisons in _TR56.; You are testing regression for simplify(cos(x)**I). Skip when: The exponent is known real (is_real True) and transformations should proceed.; The expression is not a Pow with base sin/cos. Check: No TypeError raised.; Result string equals input expression string for complex exponents.

## bp_dae1ec41eea2d5f2d2e2

Matplotlib：直接检查最后一次设置的可见性，去掉一长串旧的切换步骤。

**原文**

```json
{
  "pattern_id": "bp_dae1ec41eea2d5f2d2e2",
  "version": "iteration_b08_v1",
  "script_ids": [
    "matplotlib_3d_visibility_diagnostics__matplotlib_3d_axes_visibility_state_probe_group"
  ],
  "observation": "The weak agent's verification script asserted `ax1.get_visible() is False` after toggling visibility back to True, causing an AssertionError. The rendering checks had already passed.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Writing a verification script that toggles visibility multiple times and asserts the final state incorrectly."
  ],
  "call_when": [
    "Testing visibility toggling behavior.",
    "Reviewing verification scripts for logical errors."
  ],
  "reject_when": [
    "The assertion matches the actual final state.",
    "No toggling is involved."
  ],
  "input_mapping": {
    "operations": "[\"matplotlib_3d_axes_visibility_state_probe\"]",
    "script_ids": "[\"matplotlib_3d_visibility_diagnostics__matplotlib_3d_axes_visibility_state_probe_group\"]",
    "steps": "[\"Track the sequence of set_visible calls.\", \"After each call, assert the expected get_visible() value.\", \"Ensure the final assertion matches the last set_visible value.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "No AssertionError.",
    "Final get_visible() equals the last set value."
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "Use a state probe script to record visibility states after each toggle.",
  "status": "source_validated"
}
```

**短版**

Apply when: Testing visibility toggling behavior.; Reviewing verification scripts for logical errors. Skip when: The assertion matches the actual final state.; No toggling is involved. Check: No AssertionError.; Final get_visible() equals the last set value.

## bp_f4aa70c215c56215cb10

scikit-learn：保留特征名何时可比、无匹配时的检查；去掉生成输入数据的历史步骤。

**原文**

```json
{
  "pattern_id": "bp_f4aa70c215c56215cb10",
  "version": "iteration_b08_v1",
  "script_ids": [
    "isolation_forest_feature_name_validation__isolation_forest_public_api_warning_preservation_probe"
  ],
  "observation": "After fixing the fit warning, public predict on a numpy array still emits the expected feature-name warning, and predict with mismatched DataFrame feature names raises ValueError. This confirms the public API validation remains intact.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "Calling predict or score_samples on an IsolationForest fitted with a DataFrame, using input without matching feature names."
  ],
  "call_when": [
    "Verifying that a fix to internal fit validation does not break public API validation.",
    "Testing feature-name mismatch behavior."
  ],
  "reject_when": [
    "Input has matching feature names.",
    "The estimator was not fitted with feature names."
  ],
  "input_mapping": {
    "operations": "[\"isolation_forest_public_api_warning_preservation_probe\"]",
    "script_ids": "[\"isolation_forest_feature_name_validation__isolation_forest_public_api_warning_preservation_probe\"]",
    "steps": "[\"Fit IsolationForest on a DataFrame.\", \"Call predict with a numpy array and capture warnings.\", \"Call predict with a DataFrame having different column names and capture the ValueError.\", \"Assert the warning and error are still present.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "ndarray_warning_count == 1",
    "mismatch_error contains 'feature names should match'"
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "If the warning or error is missing, inspect the public method to ensure it still calls _validate_data with reset=False.",
  "status": "source_validated"
}
```

**短版**

Apply when: Verifying that a fix to internal fit validation does not break public API validation.; Testing feature-name mismatch behavior. Skip when: Input has matching feature names.; The estimator was not fitted with feature names. Check: ndarray_warning_count == 1; mismatch_error contains 'feature names should match'

## bp_4e5e96d3a0db75fd1ba7

Sphinx：保留 linkcheck 和本地 URI 的适用条件；去掉已知旧分支探索过程。

**原文**

```json
{
  "pattern_id": "bp_4e5e96d3a0db75fd1ba7",
  "version": "iteration_b08_v1",
  "script_ids": [
    "linkcheck_local_uri_static_inspection__b07_sphinx-doc_sphinx-7985_linkcheck_local_uri_classification_probe"
  ],
  "observation": "The linkcheck builder's check() function returns 'local' for any URI that does not start with http: or https:, without attempting to resolve the local target.",
  "missing_fact_or_operation": "Verify current input/runtime and the observed boundary before deciding next action.",
  "triggers": [
    "A reference node with a refuri that is not an external URL is processed by the linkcheck builder."
  ],
  "call_when": [
    "Diagnosing why local links are not checked.",
    "Planning to add local link validation to the linkcheck builder."
  ],
  "reject_when": [
    "The URI is an external http/https link.",
    "The builder is not linkcheck."
  ],
  "input_mapping": {
    "operations": "[\"linkcheck_local_uri_classification_probe\"]",
    "script_ids": "[\"linkcheck_local_uri_static_inspection__b07_sphinx-doc_sphinx-7985_linkcheck_local_uri_classification_probe\"]",
    "steps": "[\"Inspect the check() function in sphinx/builders/linkcheck.py.\", \"Identify the branch that returns 'local'.\", \"Determine what local resolution mechanism is available (e.g., env.get_doctree, docname mapping).\", \"Implement a check that verifies the local target exists.\"]",
    "source_reviewed_constraint": "",
    "guidance": "Read actual triggers and input contract; bind current inputs, execute, check facts."
  },
  "output_checks": [
    "The local branch is present in the source.",
    "A local URI returns status 'local' without validation."
  ],
  "after_result": "Use real measured facts and boundary checks to choose next edit/test; cite pattern_id when it guides a decision.",
  "fallback": "If the source cannot be inspected, use the runtime probe to confirm classification.",
  "status": "source_validated"
}
```

**短版**

Apply when: Diagnosing why local links are not checked.; Planning to add local link validation to the linkcheck builder. Skip when: The URI is an external http/https link.; The builder is not linkcheck. Check: The local branch is present in the source.; A local URI returns status 'local' without validation.

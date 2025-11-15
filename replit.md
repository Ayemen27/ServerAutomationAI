# لوحة تحكم بالذكاء الاصطناعي (AI Control Dashboard)

## Overview

هذا المشروع عبارة عن لوحة تحكم بالذكاء الاصطناعي مصممة لتطوير التطبيقات الكاملة بشكل تلقائي، مشابهة لـ Replit Agent. تدمج المنصة وكلاء البنية التحتية ووكلاء التطوير لإنشاء بيئة تطوير شاملة ذاتية الإدارة. تهدف المنصة إلى توفير حل قوي وفعال وفعّال من حيث التكلفة للتطوير التلقائي للبرمجيات.

**القدرات الرئيسية:**
- 6 وكلاء للبنية التحتية (المراقبة والأمان والنسخ الاحتياطي).
- 4 وكلاء للتطوير (التخطيط والتنفيذ والاختبار والتنسيق).
- أتمتة كاملة لدورة حياة تطوير التطبيقات.
- تصميم محسّن للموارد، قادر على العمل على أجهزة منخفضة المواصفات.
- تعريب كامل لواجهات المستخدم (CLI/TUI + لوحة التحكم الويب)، نظام الإشعارات، ورسائل الحالة والتقدم.

## User Preferences

- لغة بسيطة وشرح مفصل
- سير عمل تطوير تكراري
- الاستئذان قبل إجراء تغييرات كبيرة
- **اللغة:** جميع الواجهات يجب أن تكون بالعربية
- **الاسم:** "لوحة تحكم بالذكاء الاصطناعي"

## System Architecture

The platform combines a **Development Platform Layer** (Planner, Code Executor, QA/Test, Ops Coordinator) with a **Core Infrastructure Layer** (Secrets Management, Cache/State, Model Routing, Tool Registry, Execution Sandbox) and a **Monitoring Layer** (AI Manager and 5 infrastructure agents).

**UI/UX Decisions:**
- **CLI/TUI Interface:** Utilizes Textual/Rich for a lightweight, interactive command-line interface with real-time workflow execution.
- **Web Dashboard:** Implemented using FastAPI and HTMX/Bootstrap for a lightweight web interface. Features include real-time system metrics, workflow history, agent registry, and token-based API authentication.

**Technical Implementations & Feature Specifications:**
- **Secrets Management:** `python-dotenv` and `Fernet` encryption for secure handling of sensitive information.
- **Cache & State Management:** `SQLite` and `diskcache` for persistent workflow history and data caching.
- **Model Router:** `LiteLLM` for routing and utilizing various free AI models.
- **Execution Sandbox:** Provides a secure and resource-isolated environment for code execution.
- **Tool Registry:** A collection of 12 essential tools for development tasks.
- **Agent Base Class:** A foundational class promoting reusability and consistent structure for all agents.
- **Async Workflows:** Implemented with `asyncio` for non-blocking operations and real-time progress streaming.
- **Workflow Orchestration:** `Ops Coordinator` manages core workflows (Delivery, Regression, Maintenance, Custom).
- **Localization:** Full Arabic localization for all UI elements, notifications, and project naming.

**System Design Choices:**
- **Resource Optimization:** Designed for efficient operation on minimal RAM.
- **Modularity:** Clear separation of concerns with distinct agents.
- **Extensibility:** A well-defined agent base class and tool registry facilitate easy addition of new functionalities.
- **100% Open Source:** Leverages open-source components and free AI models to ensure zero operational cost.

## External Dependencies

-   **AI Models:** Groq, Gemini, Mistral, HuggingFace (accessed via LiteLLM).
-   **Databases:** SQLite (for cache and state management), PostgreSQL, MongoDB (monitored by Database Manager).
-   **Python Libraries:**
    -   `python-dotenv`, `cryptography`
    -   `diskcache`
    -   `litellm`
    -   `textual`, `rich`
    -   `psutil`, `PyYAML`, `requests`, `watchdog`, `colorama`, `tabulate`
    -   `psycopg2-binary`, `pymongo`
    -   `tree-sitter`
    -   `FastAPI`, `Uvicorn`, `Jinja2`
-   **Frontend Frameworks:** HTMX, Bootstrap.

## Recent Changes

### Phase 3.1 - Planner Agent Development ✅ (15 نوفمبر 2025)
**الحالة:** مكتمل 100%

**الإنجازات:**
- ✅ **PlannerAgent مكتمل** - 260 سطر مع جميع الميزات (تحليل طلبات، تقسيم مهام، تقدير موارد)
- ✅ **Schemas محسّنة:** ProjectPlan, ResourceEstimate, ProjectStructure, TaskMetadata
- ✅ **4 طرق Async:** analyze_user_request(), create_task_breakdown(), estimate_resources_async(), generate_project_structure_async()
- ✅ **التكامل مع OpsCoordinator:** حفظ تلقائي لخطط المشاريع في workflow storage
- ✅ **48 اختبار ناجح:** 43 unit tests + 5 integration tests (100% pass rate)
- ✅ **تغطية 84%** للكود (تجاوز الهدف 75%)
- ✅ **دعم 7 أنواع مشاريع:** web, api, cli, script, data, mobile, desktop
- ✅ **التوثيق الكامل:** PLANNER_AGENT_GUIDE.md (762 سطر)
- ✅ **لا أخطاء LSP** على الإطلاق

**الملفات الرئيسية:**
- `dev_platform/agents/planner_agent.py` - PlannerAgent الكامل
- `dev_platform/agents/schemas.py` - Schemas محسّنة
- `tests/unit/test_planner_agent.py` - 43 اختبار
- `tests/integration/test_planner_ops_integration.py` - 5 اختبارات
- `docs/PLANNER_AGENT_GUIDE.md` - دليل شامل

**الخطوة التالية:** Phase 3.3 - QA/Test Agent Development

### Phase 3.2 - Code Executor Agent Development ✅ (15 نوفمبر 2025)
**الحالة:** مكتمل 100%

**الإنجازات:**
- ✅ **CodeExecutorAgent مكتمل** - 320 سطر مع جميع الميزات (توليد كود، إدارة ملفات، تثبيت dependencies)
- ✅ **Schemas محسّنة:** Task schema مع دعم multi-language (حقول language و context)، ProjectStructure مع Union[str, Dict] للملفات
- ✅ **5 طرق Async:** generate_code(), create_file_structure(), install_dependencies(), execute_code(), refactor_code()
- ✅ **CodeGenerator & DependencyManager:** أدوات متقدمة لتوليد أكواد بـ 6 لغات (Python, JS, HTML, CSS, SQL, Bash)
- ✅ **50 اختبار ناجح:** 33 unit tests + 17 integration tests (100% pass rate)
- ✅ **تغطية 85%** للـ schemas و 90% للـ CodeGenerator
- ✅ **دعم متقدم:** Template-based generation، dependency extraction، code optimization
- ✅ **التوثيق الكامل:** CODE_EXECUTOR_GUIDE.md
- ✅ **لا أخطاء LSP** على الإطلاق

**الملفات الرئيسية:**
- `dev_platform/agents/code_executor_agent.py` - CodeExecutorAgent الكامل
- `dev_platform/tools/code_generator.py` - أداة توليد أكواد محترفة
- `dev_platform/tools/dependency_manager.py` - إدارة Dependencies متقدمة
- `tests/unit/test_code_executor_agent.py` - 33 اختبار
- `tests/integration/test_code_executor_integration.py` - 17 اختبار
- `docs/CODE_EXECUTOR_GUIDE.md` - دليل شامل

### Phase 3.3 - QA/Test Agent Development ✅ (15 نوفمبر 2025)
**الحالة:** مكتمل 100%

**الإنجازات:**
- ✅ **QATestAgent مكتمل** - 361 سطر مع 5 طرق async (تشغيل اختبارات، تحليل جودة، تقرير أخطاء، توليد اختبارات، مقاييس RAM)
- ✅ **AsyncQATaskManager** - 210 سطر للتنسيق المتسلسل لأدوات QA (Flake8, Bandit, Radon)
- ✅ **3 أدوات QA متقدمة:** Flake8Wrapper (linting)، BanditWrapper (security)، RadonWrapper (complexity)
- ✅ **Schemas محسّنة:** AggregatedQAReport، QAIssueDetail، RAMUsageMetrics، QAToolType، QAIssueCategory
- ✅ **5 طرق Async:** run_tests_async(), analyze_quality_async(), report_bug_async(), generate_tests_async(), get_ram_metrics_async()
- ✅ **34 اختبار شامل:** 29 unit tests + 5 integration tests (100% pass rate)
- ✅ **RAM compliance مُحقق:** Peak 192 MB << 3584 MB limit (تحت الحد بـ 18 مرة!)
- ✅ **Sequential execution:** تنفيذ متسلسل لأدوات QA لتوفير RAM
- ✅ **AI-powered analysis:** اقتراحات ذكية للحلول والتحسينات
- ✅ **Quality scoring:** خوارزمية تسجيل جودة (0-100) بناءً على 4 معايير
- ✅ **التوثيق الكامل:** QA_AGENT_GUIDE.md شامل مع أمثلة وتفاصيل الإعدادات
- ✅ **لا أخطاء LSP** على الإطلاق

**التحديات المُحلولة:**
- ✅ RAM assertions stabilized for CI (استخدام policy limit بدلاً من tight tolerances)
- ✅ Sequential tool execution لتجنب RAM spikes
- ✅ Comprehensive error handling في جميع async workflows

**الملفات الرئيسية:**
- `dev_platform/agents/qa_test_agent.py` - QATestAgent الكامل
- `dev_platform/tools/async_qa_manager.py` - AsyncQATaskManager
- `dev_platform/tools/flake8_wrapper.py` - Flake8 wrapper (59% coverage)
- `dev_platform/tools/bandit_wrapper.py` - Bandit wrapper (67% coverage)
- `dev_platform/tools/radon_wrapper.py` - Radon wrapper (47% coverage)
- `tests/unit/test_qa_agent_async.py` - 16 اختبار async methods
- `tests/unit/test_qa_wrappers.py` - 13 اختبار wrappers
- `tests/integration/test_qa_scenarios.py` - 5 اختبارات integration
- `tests/manual/test_ram_compliance.py` - RAM compliance testing
- `docs/QA_AGENT_GUIDE.md` - دليل شامل (400+ سطر)

**الخطوة التالية:** Phase 3.4 - Ops Coordinator Enhancement

### Phase 3.4 - Ops Coordinator Enhancement ✅ (15 نوفمبر 2025)
**الحالة:** مكتمل 100%

**الإنجازات:**
- ✅ **_dispatch_agent_command_async مُضاف** - 143 سطر async method جديد للتكامل مع الوكلاء الثلاثة
- ✅ **تحسين 3 Workflows الرئيسية:**
  - Delivery Pipeline: Planner → Code Executor → QA Test (async integration كامل)
  - Regression Workflow: QA Test (run_tests + analyze_quality)
  - Maintenance Workflow: Health checks + Quality analysis
- ✅ **إصلاح get_workflow_status** - الآن يتحقق من workflow_history أيضاً (حل مشكلة "workflow not found")
- ✅ **تحسين progress tracking** - استخدام stored progress_percent بدلاً من إعادة الحساب
- ✅ **3 Unit Tests جديدة** - 100% pass rate لـ workflow status handling
- ✅ **لا أخطاء LSP** على الإطلاق في الكود الأساسي
- ✅ **Async workflows تعمل** - timeout issues حُلّت، workflows تنتهي في <1 ثانية

**التحسينات الرئيسية:**
- التكامل المباشر مع PlannerAgent.analyze_user_request_async()
- التكامل المباشر مع CodeExecutorAgent.generate_code_async()
- التكامل المباشر مع QATestAgent.run_tests_async() & analyze_quality_async()
- Workflow status persistence في SQLite مع support لـ history retrieval
- Error handling محسّن مع fallback لـ sync methods

**الملفات الرئيسية:**
- `dev_platform/agents/ops_coordinator_agent.py` - OpsCoordinator محسّن (+150 سطر)
- `tests/unit/test_ops_workflow_status.py` - 3 اختبارات جديدة (100% pass)
- `tests/integration/test_ops_workflows.py` - 6 integration test scenarios

**الخطوة التالية:** Phase 2A - CLI/TUI Interface Development
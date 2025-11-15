# لوحة تحكم بالذكاء الاصطناعي (AI Control Dashboard)

**النسخة الأصلية:** AI Multi-Agent Development Platform

## نظرة عامة

هذا المشروع عبارة عن **لوحة تحكم بالذكاء الاصطناعي** مصممة لتطوير التطبيقات الكاملة بشكل تلقائي، مشابهة لـ Replit Agent. تدمج المنصة وكلاء البنية التحتية ووكلاء التطوير لإنشاء بيئة تطوير شاملة ذاتية الإدارة. تهدف المنصة إلى توفير حل قوي وفعال وفعّال من حيث التكلفة للتطوير التلقائي للبرمجيات.

**القدرات الرئيسية:**
- **6 وكلاء للبنية التحتية:** المراقبة والأمان والنسخ الاحتياطي
- **4 وكلاء للتطوير:** التخطيط والتنفيذ والاختبار والتنسيق
- أتمتة كاملة لدورة حياة تطوير التطبيقات
- تصميم محسّن للموارد، قادر على العمل على أجهزة منخفضة المواصفات

**التعريب الكامل:**
- ✅ جميع واجهات المستخدم معربة بالكامل (CLI/TUI + لوحة التحكم الويب)
- ✅ نظام الإشعارات معرب (Telegram + Email)
- ✅ رسائل الحالة والتقدم بالعربية
- ✅ تغيير الاسم الرسمي إلى "لوحة تحكم بالذكاء الاصطناعي"

## تفضيلات المستخدم

- لغة بسيطة وشرح مفصل
- سير عمل تطوير تكراري
- الاستئذان قبل إجراء تغييرات كبيرة
- **اللغة:** جميع الواجهات يجب أن تكون بالعربية
- **الاسم:** "لوحة تحكم بالذكاء الاصطناعي"

## System Architecture

The platform combines a **Development Platform Layer** (Planner, Code Executor, QA/Test, Ops Coordinator) with a **Core Infrastructure Layer** (Secrets Management, Cache/State, Model Routing, Tool Registry, Execution Sandbox) and a **Monitoring Layer** (AI Manager and 5 infrastructure agents).

**UI/UX Decisions:**
- **CLI/TUI Interface:** Utilizes Textual/Rich for a lightweight, interactive command-line interface. Provides real-time workflow execution with progress streaming.
- **Web Dashboard (Phase 2C - Completed):** Implemented using FastAPI and HTMX/Bootstrap for a lightweight web interface. Features:
  - Real-time system metrics (CPU, RAM, Disk) with 10-second auto-refresh
  - Workflow history display (active + recent workflows)
  - Agent registry and status monitoring
  - Token-based API authentication
  - Dependency injection architecture
  - XSS-safe Jinja2 templates
  - Resource footprint: ~150-200 MB RAM

**Technical Implementations & Feature Specifications:**
- **Secrets Management:** `python-dotenv` and `Fernet` encryption for secure handling of API keys and sensitive information.
- **Cache & State Management:** `SQLite` and `diskcache` for persistent workflow history and efficient data caching.
- **Model Router:** `LiteLLM` for routing and utilizing various free AI models (Groq, Gemini, Mistral, HuggingFace).
- **Execution Sandbox:** Provides a secure and resource-isolated environment for code execution.
- **Tool Registry:** A collection of 12 essential tools for file operations, code execution, package management, code analysis, database interaction, and workflow management.
- **Agent Base Class:** A foundational class for all agents, promoting reusability and consistent structure.
- **Async Workflows:** Implemented with `asyncio` for non-blocking operations, real-time progress streaming via `AsyncGenerator`, and cooperative cancellation.
- **Workflow Orchestration:** `Ops Coordinator` manages 4 core workflows: Delivery, Regression, Maintenance, and Custom user-defined workflows.
- **Persistent State:** `SQLite` database layer for storing workflow history.

**System Design Choices:**
- **Resource Optimization:** Designed to run efficiently on minimal RAM. Web dashboard adds only ~150-200 MB overhead.
- **Modularity:** Clear separation of concerns with distinct agents for infrastructure and development tasks. Web layer uses dependency injection pattern.
- **Extensibility:** A well-defined agent base class and tool registry facilitate easy addition of new functionalities.
- **100% Open Source:** All components are open-source and leverage free AI models to ensure zero operational cost.

## Recent Changes

**Post-Phase 2E: توحيد واجهة العمل والتخزين الدائم (15 نوفمبر 2025) ✅ مكتمل**
- ✅ **المهمة 1: الانتقال الكامل لـ SQLite** - SQLite هو المصدر الوحيد للحقيقة
  - إزالة جميع استدعاءات cache-based persistence
  - WorkflowStorage يدير جميع البيانات المستمرة
  - 49/49 اختبار ناجح بعد الانتقال
- ✅ **المهمة 2: إزالة الطرق المهملة** - تنظيف الكود القديم
  - حذف `_load_ops_state()` و `_save_ops_state()` methods
  - تحديث الاختبارات للعمل مع SQLite مباشرة
  - 49/49 اختبار ناجح بعد الإزالة
- ✅ **المهمة 3: تحسين الاختبارات والاستقرار** - regression testing
  - إصلاح `_ensure_storage_initialized()` لاستخدام `_safe_async_run()`
  - إضافة `TestAsyncContextRegression` لضمان استقرار thread-bridging
  - إصلاح event loop conflicts عند استدعاء sync methods من async context
  - 50/50 اختبار ناجح (100% pass rate)
- ✅ **حالة النظام:**
  - لا أخطاء LSP
  - جميع workflows تعمل بنجاح (ai-multi-agent-system + web-dashboard)
  - جميع الأسرار مشفرة وآمنة
  - الكود نظيف ومنظم

**📊 الوضع الحالي:**
- **Phase 2A/2B:** ✅ مكتمل 100% - **SQLite هو المصدر الوحيد للحقيقة**
  - ✅ Async workflow methods موجودة (`execute_workflow_async`, `_workflow_runner`)
  - ✅ Persistent storage (WorkflowStorage/SQLite) موجود ومُستخدم بالكامل
  - ✅ جميع workflows/alerts/snapshots تُحفظ في SQLite فقط
  - ✅ Safe async-from-sync bridge للطرق القديمة
  - ✅ 50/50 اختبار ناجح (تم إضافة regression test)
  - ✅ إزالة deprecated cache methods (_load_ops_state, _save_ops_state)
  - ✅ Thread-safe async initialization من أي context
- **Phase 2D/2E:** ✅ مكتملة بالكامل
  - ✅ نظام الأسرار المشفر
  - ✅ التعريب الكامل
  - ✅ نظام الإشعارات (Telegram + Email)
- **Phase 3.1:** ⚠️ قيد الإكمال (85% مكتمل) - Planner Agent Development
- **الخطوة التالية:** إكمال Phase 3.1 (المتبقي 15%)، ثم Phase 3.2 (Code Executor Agent)
- **📋 التوثيق:** راجع `PHASE_3_ROADMAP.md` و `NEXT_AGENT_HANDOFF.md`

**Phase 3.1 - Planner Agent Development (15 نوفمبر 2025) ⚠️ 85% مكتمل**
- ✅ **Schemas محسّنة:** `ProjectPlan`, `ResourceEstimate`, `ProjectStructure`, `TaskMetadata`
- ✅ **Async API Methods (Phase 3.1 Compliance):**
  - `async analyze_user_request(request: str) -> Dict` - إرجاع ProjectPlan كامل
  - `async create_task_breakdown(project_plan: Dict) -> List[Dict]` - استخراج المهام
  - `async estimate_resources_async(tasks: List[Task]) -> ResourceEstimate` - تقدير الموارد
  - `async generate_project_structure_async(type, techs) -> ProjectStructure` - توليد الهيكل
- ✅ **PlannerAgent Features:**
  - `estimate_resources()` - تقدير الموارد مع complexity breakdown
  - `_calculate_critical_path()` - حساب المسار الحرج (أطول سلسلة dependencies)
  - `generate_project_structure()` - دعم 7 أنواع مشاريع (web, api, cli, script, data, mobile, desktop)
  - `_estimate_task_hours()` - تقدير ساعات العمل بناءً على النص
  - `_infer_task_complexity()` - استنتاج مستوى التعقيد (trivial → very_complex)
  - `_assign_agent_type()` - تحديد الوكيل المسؤول (planner/executor/qa)
- ✅ **التكامل مع OpsCoordinator:**
  - `_execute_delivery_pipeline()` و `_execute_delivery_pipeline_async()` محدّثة
  - OpsCoordinator الآن يحفظ `ProjectPlan` الكامل في `workflow["project_plan"]`
  - تسجيل تلقائي: "✓ Saved ProjectPlan: X tasks, Y.Zh estimated"
- ✅ **Unit Tests:** 43/43 نجح (100% pass rate)
  - 26 اختبار أصلي
  - 10 اختبارات لهياكل المشاريع (web, api, cli, script, data, mobile, desktop, other)
  - 7 اختبارات للطرق async الجديدة
- ✅ **التغطية:** 75% للـ PlannerAgent (ارتفع من 73%)
- ⚠️ **Integration Tests:** 5 اختبارات مكتوبة (`test_planner_ops_integration.py`)
- ⏳ **المتبقي (15%):**
  - إصلاح اختبار Integration (تم إصلاح خطأ import)
  - التوثيق: `docs/PLANNER_AGENT_GUIDE.md`
  - تحديث `PHASE_3_ROADMAP.md` بالخطة المحدثة
  - الاختبار الشامل النهائي
  - المراجعة النهائية من architect
- 📋 **للوكيل القادم:** راجع `NEXT_AGENT_HANDOFF.md` لمتابعة العمل

**Phase 2E - التعريب الكامل (15 نوفمبر 2025) ✅ مكتمل**
- ✅ **تعريب واجهة لوحة التحكم الويب:** جميع العناصر والقوائم والرسائل بالعربية
- ✅ **تعريب واجهة CLI/TUI:** القوائم والأوامر والرسائل بالعربية
- ✅ **تعريب نظام الإشعارات:** جميع رسائل التنبيهات والأخطاء بالعربية
- ✅ **تغيير اسم المشروع:** من "منصة الوكلاء المتعددة" إلى "لوحة تحكم بالذكاء الاصطناعي"
- ✅ **قوالب HTML معربة بالكامل:** دعم RTL + Bootstrap RTL
- ✅ **رسائل الحالة والتقدم:** جميعها بالعربية في الوقت الفعلي

**Phase 2D - Operational Hardening (15 نوفمبر 2025) ✅ مكتمل بالكامل**
- ✅ **إصلاح أمني (حرج):** استبدال توكن لوحة التحكم غير الآمن بإدارة أسرار مشفرة
- ✅ دمج SecretsManager مع تشفير Fernet لتوكن API لوحة التحكم
- ✅ توليد تلقائي للتوكنات الآمنة (256-bit) باستخدام وحدة `secrets` في Python
- ✅ أداة CLI شاملة للأسرار (`dev_platform/tools/secrets_cli.py`)
- ✅ توثيق أمني مفصل (`docs/SECURITY_SETUP.md`)
- ✅ دوران التوكنات مختبر ويعمل
- ✅ **مصادقة واجهة لوحة التحكم مصلحة:** لا مزيد من أخطاء 401
- ✅ **بيانات اعتماد الإشعارات موثقة:** جميع متغيرات Telegram و Email مخزنة في SecretsManager
- ✅ تحديث `configs/config.yaml` للإشارة إلى متغيرات البيئة من SecretsManager
- ✅ الإشعارات مفعّلة: كلا قناتي Telegram و Email مكونة
- ✅ **تحسين NotificationSystem (v2.3.0):**
  - دمج SecretsManager لتحميل بيانات الاعتماد تلقائياً
  - منطق إعادة المحاولة مع تأخير أسّي (1s → 2s → 4s)
  - التحقق من صحة الإعدادات مع التعطيل التلقائي
  - واجهة `health_check()` لمراقبة حالة القنوات
  - واجهة `dispatch()` موحدة للإشعارات
  - متوافق مع الكود الموجود
  - توثيق شامل في `docs/NOTIFICATION_SYSTEM_GUIDE.md`
- ✅ **اختبارات التكامل للإشعارات (23/23 ناجح):**
  - `tests/integration/test_notifications.py`
  - اختبارات شاملة لـ Telegram (نجاح، فشل، retry، HTTP errors)
  - اختبارات Email (نجاح، فشل، SMTP exceptions)
  - اختبارات التكامل مع SecretsManager
  - اختبارات Health Checks الشاملة
  - اختبارات Dispatch Interface و Alert Methods
  - اختبارات Exponential Backoff و Edge Cases
- ✅ **تحسينات Event Bus (نظام ناقل الأحداث):**
  - إضافة `health_check()` مع نظام تقييم صحة شامل (0-100)
  - إضافة `_calculate_health_score()` لحساب نقاط الصحة التلقائية
  - إضافة `is_agent_responsive()` للفحص الفردي للوكلاء
  - إضافة `get_statistics()` للإحصائيات التفصيلية
  - توليد تحذيرات تلقائية للطوابير الممتلئة والوكلاء غير النشطين
  - دعم مراقبة استهلاك الموارد وتحديد الاختناقات
- ✅ **التوثيق الشامل:**
  - `docs/EVENT_BUS_GUIDE.md` (17K) - دليل كامل لاستخدام Event Bus مع أمثلة عملية
  - `docs/OPERATIONAL_RUNBOOKS.md` (19K) - كتيبات تشغيلية شاملة
  - تغطية كاملة: الاستجابة للحوادث، إدارة الإشعارات، استعادة النظام، الصيانة، المراقبة
  - أمثلة تطبيقية وقوائم تحقق للإنتاج

**Phase 2A/2B - Workflow Orchestration (15 نوفمبر 2025) ✅ مكتمل**
- ✅ **Async Workflow Execution:**
  - تحويل OpsCoordinator إلى async/await pattern
  - Real-time progress streaming عبر AsyncGenerator
  - Background task queue مع cooperative cancellation
  - 14 async workflow tests (100% pass rate)
- ✅ **Persistent Workflow Storage:**
  - SQLite database layer (aiosqlite)
  - Workflow state persistence عبر restarts
  - Migration من cache إلى database
  - CRUD operations شاملة
- ✅ **CLI/TUI Integration:**
  - WorkflowScreen محدّثة لدعم async
  - HistoryScreen تقرأ من persistent storage
  - ProgressBar مع real-time updates
  - 26/26 CLI tests (100% pass rate)

**Phase 2C - Web Dashboard MVP (November 15, 2025) ✅ COMPLETED**
- ✅ Implemented FastAPI-based web dashboard on port 5000
- ✅ Added MetricsProvider service for system telemetry with caching
- ✅ Created HTMX-powered real-time UI with 10-second polling
- ✅ Added get_agent_registry() method to OpsCoordinator
- ✅ Implemented token-based API authentication with warnings
- ✅ Created Jinja2 templates with XSS protection
- ✅ Fixed TestClient compatibility: migrated to httpx.AsyncClient + ASGITransport
- ✅ All 16/16 API tests passing with 85% coverage
- ✅ No LSP errors
- ✅ Resource usage validated: ~150-200 MB RAM for web server
- ✅ Dashboard fully operational with real-time metrics display

**Phase 2A & 2B - Core Platform (Completed)**
- ✅ 167/167 unit tests passing
- ✅ 26/26 CLI tests passing
- ✅ Async workflow execution with progress streaming
- ✅ SQLite-based persistent workflow storage
- ✅ CLI/TUI interface fully operational

## External Dependencies

-   **AI Models:** Groq, Gemini, Mistral, HuggingFace (accessed via LiteLLM).
-   **Database:** SQLite (for cache and state management), PostgreSQL, MongoDB (monitored by Database Manager).
-   **Python Libraries:**
    -   `python-dotenv`, `cryptography` (for secrets management).
    -   `diskcache` (for caching).
    -   `litellm` (for model routing).
    -   `textual`, `rich` (for TUI).
    -   `psutil`, `PyYAML`, `requests`, `watchdog`, `colorama`, `tabulate` (core utilities).
    -   `psycopg2-binary`, `pymongo` (for database interaction).
    -   `tree-sitter` (for code analysis).
-   **Web Dashboard (Phase 2C - Completed):** FastAPI, Uvicorn, Jinja2, HTMX, Bootstrap.
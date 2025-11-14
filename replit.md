# AI Multi-Agent Server Automation System

## نظرة عامة

نظام ذكاء اصطناعي متعدد الوكلاء لإدارة السيرفرات بشكل تلقائي. يتكون من 6 وكلاء متخصصين يعملون معاً لمراقبة وإدارة وحماية البنية التحتية.

## حالة المشروع

**الحالة**: ✅ نشط ويعمل  
**الإصدار**: 1.0.0  
**آخر تحديث**: 2025-11-14

## الوكلاء النشطون

### 1. AI Manager (المدير المركزي)
- يدير ويراقب جميع الوكلاء الآخرين
- يجمع التنبيهات ويتخذ القرارات على مستوى النظام
- يوفر إعادة التشغيل التلقائي للوكلاء

### 2. Performance Monitor (مراقبة الأداء)
- يراقب CPU, RAM, Disk, Network
- تنبيهات تلقائية عند تجاوز الحدود
- يحتفظ بسجل المقاييس (آخر 100 عينة)

### 3. Log Analyzer (محلل السجلات)
- يحلل ملفات السجلات تلقائياً
- يكتشف الأخطاء والتحذيرات والمشاكل الأمنية
- يدعم أنماط متعددة قابلة للتخصيص

### 4. Security Monitor (مراقب الأمان)
- يكتشف محاولات تسجيل الدخول الفاشلة
- يراقب العمليات المشبوهة
- يفحص أذونات الملفات

### 5. Database Manager (مدير قواعد البيانات)
- يراقب صحة PostgreSQL و MongoDB
- يتتبع الاتصالات وحجم قاعدة البيانات
- يدعم التحسين التلقائي

### 6. Backup & Recovery (النسخ الاحتياطي)
- نسخ احتياطي تلقائي للبيانات والإعدادات
- دعم الضغط
- إدارة الاحتفاظ (30 يوم افتراضياً)

## البنية المعمارية

```
AI Manager (Central Hub)
    │
    ├── Performance Monitor
    ├── Log Analyzer  
    ├── Security Monitor
    ├── Database Manager
    └── Backup & Recovery

Communication: Queue-based messaging
Logging: Unified rotating logs
Notifications: Telegram + Email
```

## التشغيل السريع

```bash
# تشغيل النظام
python main.py start

# فحص حالة الوكلاء
python main.py status

# عرض المساعدة
python main.py help
```

## التكوين

جميع الإعدادات في `configs/config.yaml`:
- إعدادات قواعد البيانات
- قنوات الإشعارات (Telegram/Email)
- حدود التنبيه
- فترات الفحص
- إعدادات النسخ الاحتياطي

## الملفات الرئيسية

- `main.py` - نقطة الدخول الرئيسية
- `agent_manager.py` - مدير دورة حياة الوكلاء
- `configs/config.yaml` - التكوين المركزي
- `agents/` - جميع الوكلاء الستة
- `tools/` - الأدوات المساعدة

## السجلات

جميع السجلات في `logs/`:
- `ai_manager.log`
- `performance_monitor.log`
- `security_monitor.log`
- `database_manager.log`
- `backup_recovery.log`
- `log_analyzer.log`

## النسخ الاحتياطية

النسخ الاحتياطية التلقائية في `backups/`:
- نسخ احتياطية للإعدادات
- نسخ احتياطية للسجلات
- نسخ احتياطية لقواعد البيانات (إذا تم تفعيلها)

## المتطلبات

- Python 3.9+
- psutil, PyYAML, requests
- psycopg2-binary (اختياري - PostgreSQL)
- pymongo (اختياري - MongoDB)

## الخطوات التالية

راجع `PROGRESS.md` للحصول على:
- دليل التكوين الكامل
- تفاصيل الميزات
- خطط التوسع المستقبلية
- معلومات الوكيل التالي

## الملاحظات

- النظام مصمم ليعمل على السيرفر الخاص بك
- جميع الوكلاء يعملون بشكل مستقل
- دعم التوسع السهل
- معماري معياري قابل للتمديد

---

**مطور النظام**: Bootstrap Agent  
**الترخيص**: AI Multi-Agent Server Automation System  
**الدعم**: راجع README.md و PROGRESS.md

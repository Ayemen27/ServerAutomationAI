# 🌉 Bridge Tool

أداة CLI متكاملة للربط بين بيئة التطوير على Replit والسيرفر الإنتاجي.

## 🚀 البداية السريعة

```bash
# 1. التهيئة
python3 bridge_tool/cli.py init

# 2. تحرير الإعدادات
nano bridge.config.yaml

# 3. اختبار الاتصال
python3 bridge_tool/cli.py test

# 4. النشر
python3 bridge_tool/cli.py push --dry-run  # اختبار
python3 bridge_tool/cli.py push            # فعلي
```

## 📋 الأوامر

| الأمر | الوصف |
|-------|-------|
| `init` | إنشاء ملف الإعداد |
| `push` | نشر على السيرفر |
| `pull <what>` | جلب logs/backups/configs |
| `status` | فحص حالة النظام |
| `exec <cmd>` | تنفيذ أمر |
| `rollback` | التراجع لإصدار سابق |
| `test` | اختبار الاتصال |

## 📚 الوثائق

- [دليل الاستخدام الكامل](../docs/BRIDGE_TOOL_GUIDE.md)
- [قائمة التحقق للنشر](../docs/DEPLOY_CHECKLIST.md)
- [متطلبات السيرفر](../docs/SERVER_REQUIREMENTS.md)

## ⚙️ المتطلبات

```bash
pip install paramiko pyyaml
```

## 🔒 الأمان

- استخدم SSH keys بدلاً من كلمات المرور
- احفظ المعلومات الحساسة في Replit Secrets
- راجع ملف `.bridgeignore` بانتظام

## 📞 المساعدة

```bash
python3 bridge_tool/cli.py --help
python3 bridge_tool/cli.py <command> --help
```

---

**الإصدار:** 1.0.0  
**الترخيص:** MIT

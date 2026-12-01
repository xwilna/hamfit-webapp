# حام فیت | HamFit — Frontend (Django Templates)

نسخه فرانت‌اند آماده اتصال به بک‌اند Django.

## ساختار

```
hamfit_project/
├── accounts/templates/accounts/   # ورود، ثبت‌نام، پروفایل، بازیابی رمز
├── core/templates/core/           # خانه، درباره، حریم خصوصی، شرایط، کوکی، آفلاین
├── workouts/templates/workouts/   # داشبورد، صفحه تمرین
├── templates/
│   ├── base.html
│   └── partials/member_header.html
├── static/
│   ├── css/                       # استایل‌ها + سیستم تم
│   ├── js/                        # اسکریپت‌ها + theme.js
│   ├── images/                    # لوگو
│   ├── icons/                     # آیکون‌های PWA (باید اضافه شوند)
│   ├── manifest.json
│   └── sw.js
├── FRONTEND_BACKEND_INTEGRATION.md  # قرارداد اتصال به بک‌اند
└── AUDIT_AND_STATUS.md
```

## ویژگی‌های پیاده‌شده

- معماری Django Template (extends / block / url / static / csrf)
- تم روشن (پیش‌فرض) و تاریک با ذخیره در localStorage
- PWA: manifest + service worker + صفحه آفلاین
- صفحات حساب: login, register, profile, password reset (۴ قالب)
- داشبورد و صفحه تمرین آماده دریافت داده از context
- صفحات حقوقی: حریم خصوصی، شرایط استفاده، کوکی
- هدر عضو مشترک (partial)
- RTL و فونت وزیرمتن
- عدم ذخیره رمز در localStorage

## اتصال به بک‌اند

فایل **FRONTEND_BACKEND_INTEGRATION.md** را کامل بخوانید.

خلاصه URLهای لازم:
- `core:home`, `core:about`, `core:privacy`, `core:terms`, `core:cookies`, `core:offline`
- `accounts:login`, `accounts:logout`, `accounts:register`, `accounts:profile`
- `accounts:password_reset`, `password_reset_done`, `password_reset_confirm`, `password_reset_complete`
- `workouts:dashboard`, `workouts:workout`, `workouts:complete`

## نکات برای توسعه‌دهنده بک‌اند

1. پروژه Django بسازید و اپ‌های `accounts`, `core`, `workouts` را اضافه کنید.
2. `TEMPLATES['DIRS']` را به پوشه `templates/` این پروژه اشاره دهید.
3. `STATICFILES_DIRS` را به پوشه `static/` اشاره دهید.
4. URL nameها را دقیقاً مطابق جدول داخل فایل integration تعریف کنید.
5. فرم‌ها از قبل `{% csrf_token %}` دارند.
6. پس از اتصال auth واقعی، منطق demo مربوط به localStorage را حذف کنید (دیگر در auth.js وجود ندارد).

## آیکون PWA

فایل‌های `icon-192.png` و `icon-512.png` را از روی لوگو بسازید و در `static/icons/` قرار دهید.

## اجرای موقت بدون بک‌اند

این ساختار برای کار با Django طراحی شده. برای پیش‌نمایش بصری می‌توانید فایل‌های داخل `reference_original/` را با Live Server باز کنید (نسخه قدیمی استاتیک).

---
نسخه فرانت: آماده یکپارچه‌سازی · ۱۴۰۴

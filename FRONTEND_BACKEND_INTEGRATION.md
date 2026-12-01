# FRONTEND ↔ BACKEND INTEGRATION CONTRACT
**HamFit (حام فیت) Frontend v8.5+ — Django Integration Guide**

This document describes everything the backend developer needs to wire the frontend to a real Django backend.

---

## 1. Project Structure (Frontend)

```
hamfit_project/
├── accounts/                  # Auth app
│   ├── templates/accounts/    # login, register, password_*, profile
│   └── static/accounts/
├── core/                      # Public pages
│   ├── templates/core/        # home, about, privacy, terms, cookies, offline
│   └── static/core/
├── workouts/                  # Workout features
│   ├── templates/workouts/    # dashboard, workout, history, exercise_detail
│   └── static/workouts/
├── templates/                 # base.html + shared partials
├── static/                    # Shared CSS, JS, images, icons, manifest, sw.js
├── config/                    # Django settings / urls (to be created by backend)
└── FRONTEND_BACKEND_INTEGRATION.md
```

---

## 2. Required URL Names

Use these exact names so templates continue to work:

| URL name                    | Suggested path                      | App       | Notes |
|----------------------------|-------------------------------------|-----------|-------|
| `core:home`                | `/`                                 | core      | Landing |
| `core:about`               | `/about/`                           | core      | About page |
| `core:privacy`             | `/privacy/`                         | core      | Privacy Policy |
| `core:terms`               | `/terms/`                           | core      | Terms of Service |
| `core:cookies`             | `/cookies/`                         | core      | Cookie Policy |
| `core:offline`             | `/offline/`                         | core      | PWA offline fallback |
| `accounts:login`           | `/accounts/login/`                  | accounts  | LoginView |
| `accounts:logout`          | `/accounts/logout/`                 | accounts  | LogoutView |
| `accounts:register`        | `/accounts/register/`               | accounts  | Registration |
| `accounts:password_reset`  | `/accounts/password-reset/`         | accounts  | PasswordResetView |
| `accounts:password_reset_done` | `/accounts/password-reset/done/` | accounts | PasswordResetDoneView |
| `accounts:password_reset_confirm` | `/accounts/reset/<uidb64>/<token>/` | accounts | PasswordResetConfirmView |
| `accounts:password_reset_complete` | `/accounts/reset/done/`       | accounts | PasswordResetCompleteView |
| `accounts:profile`         | `/accounts/profile/`                | accounts  | User profile / body info |
| `accounts:profile_edit`    | `/accounts/profile/edit/`           | accounts  | Edit profile |
| `workouts:dashboard`       | `/dashboard/`                       | workouts  | Main dashboard |
| `workouts:workout`         | `/workout/` or `/workout/<pk>/`     | workouts  | Active workout / plan |
| `workouts:history`         | `/workout/history/`                 | workouts  | Completion history |
| `workouts:exercise_detail` | `/exercise/<pk>/`                   | workouts  | Single exercise |

**Important:** Do not rename these URL names without updating every template that uses `{% url %}`.

---

## 3. Template Context Variables

### Dashboard (`workouts/dashboard.html`)
```python
{
    "user": request.user,                    # Django User
    "profile": user.profile,                 # Custom Profile model
    "current_weight": float,                 # kg
    "height": float,                         # cm
    "bmi": float,
    "bmi_category": str,                     # e.g. "نرمال", "اضافه وزن"
    "bmi_is_adult": bool,                    # age >= 18
    "weekly_completed": int,
    "weekly_target": int,
    "total_workouts": int,
    "streak_days": int,
    "current_goal": str,
    "upcoming_workout": WorkoutPlanDay | None,
    "recent_activity": list[WorkoutSession],
    "training_place": str,                   # "home" | "gym"
}
```

### Workout Page
```python
{
    "plan": WorkoutPlan,
    "current_day": WorkoutPlanDay,
    "exercises": list[Exercise],             # ordered
    "progress_percent": float,
    "completed_sets": dict,                  # optional
}
```

### Exercise Detail
```python
{
    "exercise": Exercise,
    "primary_muscles": list[str],
    "secondary_muscles": list[str],
    "sets": int,
    "reps": str,                             # e.g. "8-12"
    "rest_seconds": int,
    "instructions": str,
    "common_mistakes": str,
    "media_url": str | None,                 # image or video
}
```

### Profile
```python
{
    "profile": Profile,
    "form": ProfileForm,                     # if editing
}
```

---

## 4. Expected Form Fields

### Login (`accounts:login`)
- `username` (email or phone)
- `password`
- `remember_me` (optional checkbox)
- CSRF token required

### Registration
- `full_name` / `first_name` + `last_name`
- `phone` (optional if email used)
- `email`
- `password1`
- `password2`
- CSRF token required

### Profile / Body Info
- `height_cm`
- `weight_kg`
- `age` or `birth_date`
- `gender` (optional)
- `training_days_per_week`
- `goal` (choices: strength, hypertrophy, fat_loss, general)
- `training_place` (`home` | `gym`)
- `experience_level` (beginner / intermediate / advanced)

### Password Reset
Standard Django PasswordResetForm fields:
- `email`

---

## 5. Authentication Requirements

- Use Django’s built-in auth system (session-based preferred for templates).
- Login should accept **email or phone number** as identifier.
- After successful login:
  - If profile incomplete → redirect to profile completion.
  - Else → redirect to `workouts:dashboard`.
- Logout must clear session and redirect to home.
- Protect dashboard, workout, profile with `@login_required`.
- Do **not** store passwords in localStorage. Current JS demo auth must be removed once backend is live.

---

## 6. Password Recovery

Frontend templates are prepared for Django’s standard views:

- `PasswordResetView`
- `PasswordResetDoneView`
- `PasswordResetConfirmView`
- `PasswordResetCompleteView`

Email templates should be provided by backend. Frontend does not simulate email delivery.

---

## 7. PWA-Related Server Requirements

- Serve `manifest.json` and `sw.js` with correct MIME types.
- Service Worker is registered from base template.
- Offline fallback page: `core:offline`.
- **Never** cache authenticated responses in a public cache.
- Use network-first for dynamic pages; cache-first only for static assets.
- Versioned cache name is already used (`hamfit-v8.5.0`).

Recommended headers:
```
Cache-Control: no-store for /accounts/* and authenticated API responses
```

---

## 8. Offline Synchronization Requirements

- Frontend may queue workout completion events while offline.
- Backend must provide an idempotent endpoint to sync sessions, e.g.:
  - `POST /api/workouts/sessions/`
- Frontend will **not** claim that progress is saved on the server while offline.
- Show clear offline indicators.

---

## 9. Missing Backend Dependencies (to be implemented)

1. Custom User model or Profile model with phone, height, weight, goal, training_place, etc.
2. WorkoutPlan / WorkoutPlanDay / Exercise models.
3. BMI calculation utility (frontend currently computes for demo).
4. Muscle group mapping for anatomy highlights.
5. Session / completion tracking.
6. Email or SMS backend for password reset and verification.
7. Rate limiting / django-axes for login protection.
8. Proper media storage for exercise images/videos.
9. Jalali date utilities if server-side formatting is desired (frontend can also handle with a small JS lib).

---

## 10. Security Notes for Backend

- Always include `{% csrf_token %}` (already present in forms).
- Escape all user-generated content.
- Do not expose API keys in frontend.
- Prefer HttpOnly session cookies over localStorage tokens for auth.
- Validate all body metrics server-side.

---

## 11. Demo Data Policy

Until the backend is connected:

- Frontend may show clearly labeled demonstration data.
- Any “save” action that only hits localStorage must be replaced by real form posts / API calls.
- Remove or disable the localStorage-based auth guard in `static/js/auth.js` once Django auth is active.

---

## 12. Recommended Next Steps for Backend Developer

1. Create Django project + apps (`accounts`, `core`, `workouts`).
2. Wire `urls.py` with the names listed above.
3. Point `TEMPLATES['DIRS']` to `templates/` and enable app directories.
4. Configure `STATICFILES_DIRS` to include `static/`.
5. Implement models and forms matching the context variables.
6. Replace demo JS auth with real login/logout redirects.
7. Test password reset flow end-to-end.
8. Verify PWA installability and offline page.

---

*Document version: 1.0 — generated for HamFit frontend redesign (v8.5 structure)*

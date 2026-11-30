from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

from training import views

api_patterns = [
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("auth/csrf/", views.CsrfView.as_view(), name="csrf"),
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/me/", views.AccountView.as_view(), name="account"),
    path("auth/verify-email/", views.VerifyEmailView.as_view(), name="verify-email"),
    path("auth/resend-verification/", views.ResendVerificationView.as_view(), name="resend-verification"),
    path("auth/password-reset/", views.PasswordResetView.as_view(), name="password-reset"),
    path("auth/password-reset/confirm/", views.PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("plan/", views.PlanView.as_view(), name="plan"),
    path("sessions/", views.StartSessionView.as_view(), name="start-session"),
    path("sessions/history/", views.HistoryView.as_view(), name="history"),
    path("sessions/<int:session_id>/", views.SessionDetailView.as_view(), name="session"),
    path("sessions/<int:session_id>/finish/", views.FinishSessionView.as_view(), name="finish-session"),
    path(
        "sessions/<int:session_id>/exercises/<int:exercise_position>/sets/<int:set_number>/",
        views.SetLogView.as_view(), name="session-set",
    ),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_patterns)),
]

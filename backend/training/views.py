import logging
from smtplib import SMTPException
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .auth import verification_token
from .models import Plan, Profile, User, WorkoutSession, normalize_email
from .plans import select_template, snapshot_days
from .serializers import (
    AccountSerializer, ApiErrorSerializer, CsrfSerializer, EmailSerializer, LoginSerializer, PlanSerializer,
    ProfileSerializer, RegisterSerializer, ResetPasswordSerializer, SessionSerializer,
    SetConflictSerializer, SetLogSerializer, SetWriteSerializer, StartSessionSerializer, TokenSerializer,
    check_password_strength,
)

logger = logging.getLogger(__name__)


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "CSRF check failed.", "code": "csrf_failed"}, status=403)
    from django.views.csrf import csrf_failure as default_failure
    return default_failure(request, reason=reason)


def conflict(code, detail, **extra):
    return Response({"code": code, "detail": detail, **extra}, status=status.HTTP_409_CONFLICT)


def send_account_link(user, generator, path, subject):
    query = urlencode({
        "uid": urlsafe_base64_encode(force_bytes(user.pk)),
        "token": generator.make_token(user),
    })
    try:
        send_mail(subject, f"{settings.FRONTEND_URL}/{path}?{query}", None, [user.email])
    except (OSError, SMTPException):
        logger.warning("HamFit could not deliver an account email.")


def get_token_user(uid):
    try:
        user_id = int(force_str(urlsafe_base64_decode(uid)))
        if 0 < user_id <= 2**63 - 1:
            return User.objects.select_for_update().filter(pk=user_id, is_active=True).first()
    except (ValueError, OverflowError):
        pass
    return None


@method_decorator(never_cache, name="dispatch")
class CsrfView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses=CsrfSerializer)
    def get(self, request):
        return Response({"csrf_token": get_token(request)})


@method_decorator(csrf_protect, name="dispatch")
class PublicAccountView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "account"


class RegisterView(PublicAccountView):
    @extend_schema(request=RegisterSerializer, responses={201: AccountSerializer, 409: ApiErrorSerializer})
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = User.objects.create_user(**serializer.validated_data)
        except IntegrityError:
            return conflict("account_exists", "An account already uses this email or mobile number.")
        send_account_link(user, verification_token, "verify-email.html", "Verify your HamFit email")
        return Response(AccountSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(PublicAccountView):
    @extend_schema(
        request=LoginSerializer, responses={200: AccountSerializer, 401: ApiErrorSerializer, 403: ApiErrorSerializer}
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request, username=serializer.validated_data["identifier"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response({"detail": "Invalid sign-in credentials."}, status=status.HTTP_401_UNAUTHORIZED)
        if not user.email_verified:
            return Response(
                {"code": "email_unverified", "detail": "Verify your email before signing in."},
                status=status.HTTP_403_FORBIDDEN,
            )
        login(request, user)
        return Response(AccountSerializer(user).data)


class LogoutView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AccountView(APIView):
    @extend_schema(responses=AccountSerializer)
    def get(self, request):
        return Response(AccountSerializer(request.user).data)


class ResendVerificationView(PublicAccountView):
    @extend_schema(request=EmailSerializer, responses={204: None})
    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email=normalize_email(serializer.validated_data["email"]), is_active=True, email_verified=False
        ).first()
        if user:
            send_account_link(user, verification_token, "verify-email.html", "Verify your HamFit email")
        return Response(status=status.HTTP_204_NO_CONTENT)


class VerifyEmailView(PublicAccountView):
    @extend_schema(request=TokenSerializer, responses={204: None})
    @transaction.atomic
    def post(self, request):
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = get_token_user(serializer.validated_data["uid"])
        if user is None or user.email_verified or not verification_token.check_token(user, serializer.validated_data["token"]):
            raise serializers.ValidationError({"token": "The link is invalid or expired."})
        user.email_verified = True
        user.save(update_fields=["email_verified"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetView(PublicAccountView):
    @extend_schema(request=EmailSerializer, responses={204: None})
    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email=normalize_email(serializer.validated_data["email"]), is_active=True, email_verified=True
        ).first()
        if user and user.has_usable_password():
            send_account_link(user, default_token_generator, "reset-password.html", "Reset your HamFit password")
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetConfirmView(PublicAccountView):
    @extend_schema(request=ResetPasswordSerializer, responses={204: None})
    @transaction.atomic
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = get_token_user(serializer.validated_data["uid"])
        if user is None or not user.email_verified or not default_token_generator.check_token(
            user, serializer.validated_data["token"]
        ):
            raise serializers.ValidationError({"token": "The link is invalid or expired."})
        password = serializer.validated_data["password"]
        check_password_strength(password, user)
        user.set_password(password)
        user.save(update_fields=["password"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(APIView):
    @extend_schema(responses=ProfileSerializer)
    def get(self, request):
        return Response(ProfileSerializer(get_object_or_404(Profile, user=request.user)).data)

    @extend_schema(request=ProfileSerializer, responses=ProfileSerializer)
    def put(self, request):
        serializer = ProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile, _ = Profile.objects.update_or_create(user=request.user, defaults=serializer.validated_data)
        return Response(ProfileSerializer(profile).data)


class PlanView(APIView):
    @extend_schema(responses=PlanSerializer)
    def get(self, request):
        return Response(PlanSerializer(get_object_or_404(Plan, user=request.user)).data)

    @extend_schema(request=None, responses={200: PlanSerializer, 201: PlanSerializer, 409: ApiErrorSerializer})
    @transaction.atomic
    def post(self, request):
        user = User.objects.select_for_update().get(pk=request.user.pk)
        plan = Plan.objects.filter(user=user).first()
        if plan:
            return Response(PlanSerializer(plan).data)
        profile = Profile.objects.filter(user=user).first()
        if profile is None:
            return conflict("profile_required", "Complete your profile before requesting a plan.")
        selection = select_template(profile)
        if selection is None:
            return conflict("no_matching_plan", "No approved workout plan matches this profile.")
        template, days = selection
        plan = Plan.objects.create(
            user=user, template_name=template.name, template_version=template.version,
            start_date=timezone.localdate(), days=snapshot_days(days),
        )
        return Response(PlanSerializer(plan).data, status=status.HTTP_201_CREATED)


class StartSessionView(APIView):
    @extend_schema(request=StartSessionSerializer, responses={200: SessionSerializer, 201: SessionSerializer})
    def post(self, request):
        serializer = StartSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        scheduled_date = serializer.validated_data["scheduled_date"]
        plan = get_object_or_404(Plan, user=request.user)
        elapsed_days = (scheduled_date - plan.start_date).days
        if elapsed_days < 0 or scheduled_date > timezone.localdate():
            raise serializers.ValidationError({"scheduled_date": "Choose a date from your plan up to today."})
        day = next((day for day in plan.days if day["day_offset"] == elapsed_days % 7), None)
        if day is None:
            raise serializers.ValidationError({"scheduled_date": "No workout is scheduled for this date."})
        session, created = WorkoutSession.objects.get_or_create(
            plan=plan, scheduled_date=scheduled_date, defaults={"day": day}
        )
        return Response(
            SessionSerializer(session).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class SessionDetailView(APIView):
    @extend_schema(responses=SessionSerializer)
    def get(self, request, session_id):
        session = get_object_or_404(
            WorkoutSession.objects.filter(plan__user=request.user).prefetch_related("sets"), pk=session_id
        )
        return Response(SessionSerializer(session).data)


def lock_session(user, session_id):
    return get_object_or_404(
        WorkoutSession.objects.select_for_update(of=("self",)).filter(plan__user=user), pk=session_id
    )


class SetLogView(APIView):
    @extend_schema(
        request=SetWriteSerializer, responses={200: SetLogSerializer, 201: SetLogSerializer, 409: SetConflictSerializer}
    )
    @transaction.atomic
    def put(self, request, session_id, exercise_position, set_number):
        session = lock_session(request.user, session_id)
        exercise = next(
            (item for item in session.day["exercises"] if item["position"] == exercise_position), None
        )
        if exercise is None or not 1 <= set_number <= exercise["sets"]:
            return Response({"detail": "Set not found in this session."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SetWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        expected_revision = values.pop("expected_revision")
        slot = {"exercise_position": exercise_position, "set_number": set_number}
        record = session.sets.filter(**slot).first()
        current_revision = record.revision if record else 0
        if record and expected_revision in {current_revision, current_revision - 1} and all(
            getattr(record, field) == value for field, value in values.items()
        ):
            return Response(SetLogSerializer(record).data)
        if expected_revision != current_revision:
            return conflict(
                "stale_set", "The set has changed. Reload it before saving.",
                current_set=SetLogSerializer(record).data if record else None,
            )
        if session.completed_at:
            return conflict("session_finished", "A completed session cannot be edited.")
        if record is None:
            record = session.sets.create(**slot, **values)
            return Response(SetLogSerializer(record).data, status=status.HTTP_201_CREATED)
        for field, value in values.items():
            setattr(record, field, value)
        record.revision += 1
        record.save(update_fields=[*values, "revision"])
        return Response(SetLogSerializer(record).data)


class FinishSessionView(APIView):
    @extend_schema(request=None, responses={200: SessionSerializer, 409: ApiErrorSerializer})
    @transaction.atomic
    def post(self, request, session_id):
        session = lock_session(request.user, session_id)
        if session.completed_at is None:
            required_sets = sum(item["sets"] for item in session.day["exercises"])
            if session.sets.filter(completed=True).count() != required_sets:
                return conflict("sets_incomplete", "Save all required sets before finishing this session.")
            session.completed_at = timezone.now()
            session.save(update_fields=["completed_at"])
        return Response(SessionSerializer(session).data)


class HistoryView(generics.ListAPIView):
    serializer_class = SessionSerializer

    def get_queryset(self):
        return WorkoutSession.objects.filter(
            plan__user=self.request.user, completed_at__isnull=False
        ).prefetch_related("sets")

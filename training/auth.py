from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.exceptions import ValidationError

from .models import normalize_email, normalize_phone


class EmailOrPhoneBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        identity = username or kwargs.get("email")
        if identity is None or password is None:
            return None

        user_model = get_user_model()
        try:
            if "@" in identity:
                user = user_model.objects.get(email=normalize_email(identity))
            else:
                user = user_model.objects.get(phone=normalize_phone(identity))
        except (user_model.DoesNotExist, ValidationError):
            user_model().set_password(password)
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    key_salt = "hamfit.EmailVerificationTokenGenerator"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}:{user.email}:{user.password}:{user.email_verified}:{timestamp}"


verification_token = EmailVerificationTokenGenerator()

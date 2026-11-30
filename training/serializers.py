from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Plan, Profile, SetLog, User, WorkoutSession, normalize_email, normalize_phone


def check_password_strength(password, user):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": exc.messages}) from exc


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "full_name", "email", "phone", "email_verified"]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    phone = serializers.CharField(max_length=32)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    def validate_email(self, value):
        return normalize_email(value)

    def validate_phone(self, value):
        try:
            return normalize_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc

    def validate(self, attrs):
        user = User(email=attrs["email"], phone=attrs["phone"], full_name=attrs["full_name"])
        check_password_strength(attrs["password"], user)
        return attrs


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class TokenSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128, write_only=True)


class ResetPasswordSerializer(TokenSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class CsrfSerializer(serializers.Serializer):
    csrf_token = serializers.CharField()


class ApiErrorSerializer(serializers.Serializer):
    detail = serializers.CharField()
    code = serializers.CharField(required=False)


class ProfileSerializer(serializers.ModelSerializer):
    equipment = serializers.ListField(child=serializers.SlugField(max_length=80), max_length=100)
    limitations = serializers.ListField(child=serializers.SlugField(max_length=80), max_length=100)

    class Meta:
        model = Profile
        fields = [
            "age", "height_cm", "weight_kg", "goal", "training_level", "training_days",
            "session_minutes", "training_place", "equipment", "limitations",
        ]

    def validate_equipment(self, value):
        return list(dict.fromkeys(value))

    def validate_limitations(self, value):
        return list(dict.fromkeys(value))


class PlannedExerciseSerializer(serializers.Serializer):
    position = serializers.IntegerField()
    slug = serializers.SlugField()
    name = serializers.CharField()
    instructions = serializers.CharField()
    target_muscles = serializers.ListField(child=serializers.CharField())
    equipment = serializers.ListField(child=serializers.CharField())
    media_url = serializers.URLField(allow_blank=True)
    sets = serializers.IntegerField()
    reps = serializers.IntegerField()
    rest_seconds = serializers.IntegerField()


class PlanDaySerializer(serializers.Serializer):
    day_offset = serializers.IntegerField()
    title = serializers.CharField()
    estimated_minutes = serializers.IntegerField()
    exercises = PlannedExerciseSerializer(many=True)


class PlanSerializer(serializers.ModelSerializer):
    days = PlanDaySerializer(many=True)

    class Meta:
        model = Plan
        fields = ["id", "template_name", "template_version", "start_date", "days"]


class StartSessionSerializer(serializers.Serializer):
    scheduled_date = serializers.DateField()


class SetWriteSerializer(serializers.Serializer):
    reps = serializers.IntegerField(min_value=0, max_value=32767)
    load_kg = serializers.DecimalField(max_digits=6, decimal_places=2, min_value=0, allow_null=True)
    completed = serializers.BooleanField()
    expected_revision = serializers.IntegerField(min_value=0, max_value=2147483646)


class SetLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = SetLog
        fields = ["exercise_position", "set_number", "reps", "load_kg", "completed", "revision"]


class SetConflictSerializer(ApiErrorSerializer):
    current_set = SetLogSerializer(required=False, allow_null=True)


class SessionSerializer(serializers.ModelSerializer):
    day = PlanDaySerializer()
    sets = SetLogSerializer(many=True)

    class Meta:
        model = WorkoutSession
        fields = ["id", "scheduled_date", "day", "started_at", "completed_at", "sets"]

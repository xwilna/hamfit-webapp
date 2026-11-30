import re
from decimal import Decimal

import phonenumbers
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def normalize_email(email):
    return email.strip().lower()


def normalize_phone(phone):
    if not re.fullmatch(r"\+?[\d\s().-]+", phone.strip()):
        raise ValidationError("Enter a valid Iranian mobile number.")
    try:
        number = phonenumbers.parse(phone, "IR")
    except phonenumbers.NumberParseException as exc:
        raise ValidationError("Enter a valid Iranian mobile number.") from exc
    if (
        number.country_code != 98
        or number.extension
        or not phonenumbers.is_valid_number(number)
        or phonenumbers.number_type(number) != phonenumbers.PhoneNumberType.MOBILE
    ):
        raise ValidationError("Enter a valid Iranian mobile number.")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, phone, password=None, **extra_fields):
        if not email or not phone:
            raise ValueError("Email and phone are required.")
        user = self.model(email=normalize_email(email), phone=normalize_phone(phone), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, phone, password=None, **extra_fields):
        extra_fields.update(is_staff=True, is_superuser=True, email_verified=True)
        return self.create_user(email, phone, password, **extra_fields)


class User(AbstractUser):
    username = None
    first_name = None
    last_name = None
    full_name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=16, unique=True)
    email_verified = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name", "phone"]
    objects = UserManager()

    def clean(self):
        super().clean()
        self.email = normalize_email(self.email)
        if self.phone:
            self.phone = normalize_phone(self.phone)

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.full_name.split(maxsplit=1)[0] if self.full_name else self.email


class Goal(models.TextChoices):
    MUSCLE_GAIN = "muscle_gain", "Muscle gain"
    FAT_LOSS = "fat_loss", "Fat loss"
    FITNESS = "fitness", "General fitness"
    STRENGTH = "strength", "Strength"


class Level(models.TextChoices):
    BEGINNER = "beginner", "Beginner"
    INTERMEDIATE = "intermediate", "Intermediate"
    ADVANCED = "advanced", "Advanced"


class Place(models.TextChoices):
    HOME = "home", "Home"
    GYM = "gym", "Gym"


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="training_profile")
    age = models.PositiveSmallIntegerField()
    height_cm = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    weight_kg = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    goal = models.CharField(max_length=16, choices=Goal.choices)
    training_level = models.CharField(max_length=16, choices=Level.choices)
    training_days = models.PositiveSmallIntegerField(validators=[MinValueValidator(2), MaxValueValidator(6)])
    session_minutes = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    training_place = models.CharField(max_length=4, choices=Place.choices)
    equipment = models.JSONField(default=list, blank=True)
    limitations = models.JSONField(default=list, blank=True)


class Exercise(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    instructions = models.TextField()
    target_muscles = models.JSONField(default=list, blank=True)
    equipment = models.JSONField(default=list, blank=True)
    media_url = models.URLField(blank=True)

    def clean(self):
        errors = {}
        for field in ("target_muscles", "equipment"):
            value = getattr(self, field)
            if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
                errors[field] = "Enter a JSON list of strings."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.name


class PlanTemplate(models.Model):
    name = models.CharField(max_length=120)
    version = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    goal = models.CharField(max_length=16, choices=Goal.choices, blank=True)
    level = models.CharField(max_length=16, choices=Level.choices, blank=True)
    place = models.CharField(max_length=4, choices=Place.choices, blank=True)
    min_age = models.PositiveSmallIntegerField(null=True, blank=True)
    max_age = models.PositiveSmallIntegerField(null=True, blank=True)
    supported_limitations = models.JSONField(default=list, blank=True)
    priority = models.PositiveSmallIntegerField(default=0)
    approved = models.BooleanField(default=False)
    demo = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "version"], name="unique_template_version")]

    def clean(self):
        if self.min_age is not None and self.max_age is not None and self.max_age < self.min_age:
            raise ValidationError({"max_age": "Maximum age must be at least the minimum age."})
        if not isinstance(self.supported_limitations, list) or any(
            not isinstance(item, str) for item in self.supported_limitations
        ):
            raise ValidationError({"supported_limitations": "Enter a JSON list of limitation codes."})

    def __str__(self):
        return f"{self.name} v{self.version}"


class TemplateDay(models.Model):
    template = models.ForeignKey(PlanTemplate, on_delete=models.CASCADE, related_name="days")
    day_offset = models.PositiveSmallIntegerField(validators=[MaxValueValidator(6)])
    title = models.CharField(max_length=120)
    estimated_minutes = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["day_offset"]
        constraints = [models.UniqueConstraint(fields=["template", "day_offset"], name="unique_template_day")]

    def __str__(self):
        return self.title


class Prescription(models.Model):
    day = models.ForeignKey(TemplateDay, on_delete=models.CASCADE, related_name="prescriptions")
    exercise = models.ForeignKey(Exercise, on_delete=models.PROTECT)
    position = models.PositiveSmallIntegerField()
    sets = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    reps = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    rest_seconds = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["day", "position"], name="unique_day_exercise_position")]


class Plan(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="training_plan")
    template_name = models.CharField(max_length=120)
    template_version = models.PositiveIntegerField()
    start_date = models.DateField()
    days = models.JSONField()


class WorkoutSession(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="sessions")
    scheduled_date = models.DateField()
    day = models.JSONField()
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-completed_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["plan", "scheduled_date"], name="unique_workout_occurrence")
        ]


class SetLog(models.Model):
    session = models.ForeignKey(WorkoutSession, on_delete=models.CASCADE, related_name="sets")
    exercise_position = models.PositiveSmallIntegerField()
    set_number = models.PositiveSmallIntegerField()
    reps = models.PositiveSmallIntegerField()
    load_kg = models.DecimalField(max_digits=6, decimal_places=2, null=True)
    completed = models.BooleanField()
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["exercise_position", "set_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "exercise_position", "set_number"], name="unique_session_set"
            )
        ]

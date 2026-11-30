from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction
from django.utils.crypto import get_random_string

from training.models import Exercise, PlanTemplate, Prescription, TemplateDay, User, normalize_email, normalize_phone

WEEKLY_OFFSETS = {
    2: [0, 3],
    3: [0, 2, 4],
    4: [0, 2, 4, 6],
    5: [0, 1, 3, 4, 6],
    6: [0, 1, 2, 3, 4, 5],
}


class Command(BaseCommand):
    help = "Create synthetic workout templates for API integration testing."

    def add_arguments(self, parser):
        parser.add_argument("--email", help="Optional .test address for a verified demo account.")
        parser.add_argument("--phone", help="Test Iranian mobile number to assign to the demo account.")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.ENABLE_DEMO_TEMPLATES:
            raise CommandError("Use HAMFIT_ENVIRONMENT=development and HAMFIT_ENABLE_DEMO_TEMPLATES=1.")

        email, phone = options["email"], options["phone"]
        if bool(email) != bool(phone):
            raise CommandError("Provide both --email and --phone to create a demo account.")
        if email and phone:
            self.create_demo_account(email, phone)

        exercise, _ = Exercise.objects.get_or_create(
            slug="hamfit-demo-movement",
            defaults={
                "name": "Sample movement",
                "instructions": "Placeholder exercise instructions for integration testing.",
                "target_muscles": ["sample-muscle"],
            },
        )
        for frequency, offsets in WEEKLY_OFFSETS.items():
            template, _ = PlanTemplate.objects.get_or_create(
                name=f"HamFit integration demo ({frequency} days)",
                version=1,
                defaults={"demo": True, "approved": True},
            )
            if not template.demo:
                raise CommandError("The demo template name is already used by a real template.")
            for offset in offsets:
                day, _ = TemplateDay.objects.get_or_create(
                    template=template,
                    day_offset=offset,
                    defaults={"title": f"Sample session {offset + 1}", "estimated_minutes": 15},
                )
                Prescription.objects.get_or_create(
                    day=day,
                    position=0,
                    defaults={"exercise": exercise, "sets": 2, "reps": 8, "rest_seconds": 60},
                )
        self.stdout.write(self.style.SUCCESS("Synthetic workout templates are ready."))

    def create_demo_account(self, email, phone):
        email = normalize_email(email)
        try:
            validate_email(email)
            phone = normalize_phone(phone)
        except ValidationError as exc:
            raise CommandError("Use a valid test email and Iranian mobile number.") from exc
        if not email.endswith(".test"):
            raise CommandError("Demo account email addresses must use a .test domain.")
        if User.objects.filter(email=email).exists() or User.objects.filter(phone=phone).exists():
            raise CommandError("A user already has this email or mobile number.")
        password = get_random_string(24)
        User.objects.create_user(email, phone, password, full_name="HamFit Demo", email_verified=True)
        self.stdout.write(f"Demo account {email} password (shown once): {password}")

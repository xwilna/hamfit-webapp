from io import StringIO
from urllib.parse import parse_qs, urlsplit

from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from .models import Exercise, PlanTemplate, SetLog, User, WorkoutSession

PASSWORD = "hamfit-only-example-Sea82"
PROFILE = {
    "age": 25,
    "height_cm": "175.00",
    "weight_kg": "70.00",
    "goal": "fitness",
    "training_level": "beginner",
    "training_days": 3,
    "session_minutes": 30,
    "training_place": "home",
    "equipment": [],
    "limitations": [],
}


class AccountTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.account = {
            "full_name": "Test Trainee",
            "email": "Trainee@EXAMPLE.test",
            "phone": "۰۹۱۲ ۳۴۵ ۶۷۸۹",
            "password": PASSWORD,
        }

    def post(self, name, data=None):
        token = self.client.get(reverse("csrf")).data["csrf_token"]
        return self.client.post(reverse(name), data, format="json", HTTP_X_CSRFTOKEN=token)

    def mail_token(self):
        query = parse_qs(urlsplit(mail.outbox[-1].body).query)
        return {key: values[0] for key, values in query.items()}

    def test_register_verify_and_log_in_with_both_identifiers(self):
        self.assertEqual(self.client.post(reverse("register"), self.account, format="json").status_code, 403)
        register = self.post("register", self.account)
        self.assertEqual(register.status_code, 201, register.data)
        self.assertEqual(register.data["email"], "trainee@example.test")
        self.assertEqual(register.data["phone"], "+989123456789")
        self.assertNotIn("password", register.data)
        self.assertNotEqual(User.objects.get().password, PASSWORD)

        login_data = {"identifier": self.account["email"], "password": PASSWORD}
        self.assertEqual(self.post("login", login_data).data["code"], "email_unverified")
        token = self.mail_token()
        self.assertEqual(self.post("verify-email", token).status_code, 204)
        self.assertEqual(self.post("verify-email", token).status_code, 400)
        self.assertEqual(self.post("login", login_data).status_code, 200)
        self.assertEqual(self.client.get(reverse("account")).status_code, 200)
        self.assertEqual(self.post("logout").status_code, 204)
        self.assertEqual(self.client.get(reverse("account")).status_code, 403)
        self.assertEqual(
            self.post("login", {"identifier": "09123456789", "password": PASSWORD}).status_code, 200
        )

    def test_duplicate_identifiers_and_foreign_phone(self):
        self.assertEqual(self.post("register", self.account).status_code, 201)
        duplicate = {**self.account, "phone": "+98 912 345 6789", "email": "other@example.test"}
        self.assertEqual(self.post("register", duplicate).status_code, 409)
        self.assertEqual(self.post("register", {**duplicate, "phone": "+1 202 555 0148"}).status_code, 400)

    def test_password_reset_link_is_single_use(self):
        self.post("register", self.account)
        self.post("verify-email", self.mail_token())
        self.assertEqual(self.post("password-reset", {"email": self.account["email"]}).status_code, 204)
        reset = {**self.mail_token(), "password": "changed-example-Boat376"}
        self.assertEqual(self.post("password-reset-confirm", reset).status_code, 204)
        self.assertEqual(self.post("password-reset-confirm", reset).status_code, 400)
        self.assertEqual(
            self.post("login", {"identifier": self.account["email"], "password": PASSWORD}).status_code, 401
        )
        self.assertEqual(
            self.post("login", {"identifier": self.account["email"], "password": reset["password"]}).status_code,
            200,
        )

    def test_password_attempts_are_throttled(self):
        for _ in range(15):
            response = self.post("login", {"identifier": "wrong@example.test", "password": PASSWORD})
            self.assertEqual(response.status_code, 401)
        self.assertEqual(
            self.post("login", {"identifier": "wrong@example.test", "password": PASSWORD}).status_code, 429
        )


@override_settings(ENABLE_DEMO_TEMPLATES=True)
class WorkoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.user = User.objects.create_user("trainee@example.test", "09123456789", PASSWORD, email_verified=True)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def generate_plan(self, **profile):
        self.assertEqual(self.client.put(reverse("profile"), {**PROFILE, **profile}, format="json").status_code, 200)
        return self.client.post(reverse("plan"))

    def start(self, plan):
        return self.client.post(
            reverse("start-session"), {"scheduled_date": plan.data["start_date"]}, format="json"
        )

    def test_development_seed_creates_verified_non_staff_account(self):
        result = StringIO()
        call_command("seed_demo", email="demo@example.test", phone="09121112233", stdout=result)
        user = User.objects.get(email="demo@example.test")
        password_line = result.getvalue().splitlines()[0]
        password = password_line.rsplit(" ", 1)[-1]
        self.assertTrue(user.check_password(password))
        self.assertTrue(user.email_verified)
        self.assertFalse(user.is_staff)

    def test_age_profile_and_unmatched_limitations(self):
        self.assertEqual(self.client.post(reverse("plan")).data["code"], "profile_required")
        self.assertEqual(self.generate_plan(age=5, limitations=["missing-rule"]).data["code"], "no_matching_plan")
        plan = self.generate_plan(age=5)
        self.assertEqual(plan.status_code, 201, plan.data)
        self.assertEqual([day["day_offset"] for day in plan.data["days"]], [0, 2, 4])
        self.assertEqual(self.client.post(reverse("plan")).status_code, 200)

    @override_settings(ENABLE_DEMO_TEMPLATES=False)
    def test_demo_template_requires_development_flag(self):
        self.assertEqual(self.generate_plan().data["code"], "no_matching_plan")
        PlanTemplate.objects.update(demo=False)
        self.assertEqual(self.generate_plan(age=105).status_code, 201)

    def test_set_retry_completion_and_history_snapshot(self):
        plan = self.generate_plan()
        first = self.start(plan)
        self.assertEqual(first.status_code, 201, first.data)
        session_id = first.data["id"]
        self.assertEqual(self.start(plan).data["id"], session_id)
        first_set = reverse("session-set", args=[session_id, 0, 1])
        second_set = reverse("session-set", args=[session_id, 0, 2])
        finish_url = reverse("finish-session", args=[session_id])
        save = {"reps": 8, "load_kg": "12.50", "completed": True, "expected_revision": 0}
        self.assertEqual(self.client.put(first_set, save, format="json").status_code, 201)
        retry = self.client.put(first_set, save, format="json")
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.data["revision"], 1)
        edit = self.client.put(first_set, {**save, "reps": 9, "expected_revision": 1}, format="json")
        self.assertEqual(edit.data["revision"], 2)
        stale = self.client.put(first_set, save, format="json")
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.data["current_set"]["reps"], 9)
        self.assertEqual(self.client.post(finish_url).data["code"], "sets_incomplete")

        self.client.put(second_set, {**save, "load_kg": None}, format="json")
        complete = self.client.post(finish_url)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(self.client.post(finish_url).data["completed_at"], complete.data["completed_at"])
        self.assertEqual(
            self.client.put(first_set, {**save, "expected_revision": 2}, format="json").data["code"],
            "session_finished",
        )
        Exercise.objects.update(instructions="Updated instructions")
        history = self.client.get(reverse("history")).data["results"]
        old_exercise = history[0]["day"]["exercises"][0]
        self.assertEqual(old_exercise, plan.data["days"][0]["exercises"][0])
        self.assertEqual(history[0]["sets"][0]["reps"], 9)
        self.assertEqual(SetLog.objects.count(), 2)
        self.assertEqual(WorkoutSession.objects.count(), 1)

    def test_users_can_only_access_their_own_workouts(self):
        session_id = self.start(self.generate_plan()).data["id"]
        other = User.objects.create_user("other@example.test", "09121112233", PASSWORD, email_verified=True)
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 404)
        self.assertEqual(self.client.get(reverse("plan")).status_code, 404)
        self.assertEqual(self.client.get(reverse("session", args=[session_id])).status_code, 404)
        self.assertEqual(self.client.post(reverse("finish-session", args=[session_id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("history")).data["count"], 0)

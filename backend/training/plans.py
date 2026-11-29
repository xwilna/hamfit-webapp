from django.conf import settings

from .models import PlanTemplate


def select_template(profile):
    templates = (
        PlanTemplate.objects.filter(approved=True)
        .prefetch_related("days__prescriptions__exercise")
        .order_by("demo", "-priority", "-version", "pk")
    )
    if not settings.ENABLE_DEMO_TEMPLATES:
        templates = templates.filter(demo=False)
    for template in templates:
        if template.goal and template.goal != profile.goal:
            continue
        if template.level and template.level != profile.training_level:
            continue
        if template.place and template.place != profile.training_place:
            continue
        if template.min_age is not None and profile.age < template.min_age:
            continue
        if template.max_age is not None and profile.age > template.max_age:
            continue
        if not set(profile.limitations).issubset(template.supported_limitations):
            continue

        days = list(template.days.all())
        if len(days) != profile.training_days or days[0].day_offset != 0:
            continue
        if any(day.estimated_minutes > profile.session_minutes for day in days):
            continue
        if any(not day.prescriptions.all() for day in days):
            continue
        if any(
            not set(item.exercise.equipment).issubset(profile.equipment)
            for day in days for item in day.prescriptions.all()
        ):
            continue
        return template, days
    return None


def snapshot_days(days):
    return [
        {
            "day_offset": day.day_offset,
            "title": day.title,
            "estimated_minutes": day.estimated_minutes,
            "exercises": [
                {
                    "position": item.position,
                    "slug": item.exercise.slug,
                    "name": item.exercise.name,
                    "instructions": item.exercise.instructions,
                    "target_muscles": item.exercise.target_muscles,
                    "equipment": item.exercise.equipment,
                    "media_url": item.exercise.media_url,
                    "sets": item.sets,
                    "reps": item.reps,
                    "rest_seconds": item.rest_seconds,
                }
                for item in day.prescriptions.all()
            ],
        }
        for day in days
    ]

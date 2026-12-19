"""Example scheduling records for a fresh group of demo accounts."""

from datetime import datetime, time, timedelta

from django.utils import timezone

from scheduling.models import (
    Attestation, Branch, MedicalCheckup, Notice, Shift, ShiftHistory,
    ShiftSwapRequest, ShiftVisit, ShiftWish, User,
)
from scheduling.views import shift_snapshot


# Login suffix, surname, first name, role, home café.
STAFF = (
    ("manager", "Громова", "Мария", User.Role.MANAGER, 0),
    ("anna", "Петрова", "Анна", User.Role.BARISTA, 0),
    ("ivan", "Иванов", "Иван", User.Role.COOK, 0),
    ("olga", "Орлова", "Ольга", User.Role.BARISTA, 1),
    ("max", "Соколов", "Максим", User.Role.EMPLOYEE, 0),
    ("lena", "Смирнова", "Елена", User.Role.INTERN, 1),
)


def seed_accounts(prefix, password, today):
    branches = [
        Branch.objects.create(name=f"Центр ({prefix})", address="Кофейная ул., 1"),
        Branch.objects.create(name=f"Парк ({prefix})", address="Парковая ул., 2"),
    ]
    staff = {}
    for key, surname, name, role, home in STAFF:
        staff[key] = User.objects.create_user(
            login=f"{prefix}_{key}", fam=surname, name=name, role=role,
            branch=branches[home], password=password,
            dbegin=timezone.make_aware(datetime.combine(today - timedelta(days=90), time.min)),
        )
    for user in staff.values():
        MedicalCheckup.objects.create(
            user=user, date_med=today - timedelta(days=30), status=MedicalCheckup.Status.PASSED,
        )
        Attestation.objects.create(
            user=user, date_attest=today - timedelta(days=14), status=Attestation.Status.PASSED,
        )
    return staff


def seed_schedule(staff, today):
    manager = staff["manager"]
    now = timezone.now()
    shifts = {}

    def add(key, offset, start, end, *, draft=False, branch=None):
        day = today + timedelta(days=offset)
        employee = staff[key]
        shift = Shift(
            user=employee, create_user=manager, date_shift=day,
            branch=branch or employee.branch,
            dbegin=timezone.make_aware(datetime.combine(day, start)),
            dend=timezone.make_aware(datetime.combine(day, end)),
            is_published=not draft, published_at=None if draft else now,
            check_user=offset < 0,
        )
        shift.full_clean()
        shift.save()
        ShiftHistory.objects.create(
            shift=shift, changed_by=manager, action=ShiftHistory.ActionType.CREATED,
            new_data=shift_snapshot(shift),
        )
        shifts[key, offset] = shift
        return shift

    # Completed visits for the hours report. Leave today open for a real check-in.
    for key, offset, status, late in (
        ("anna", -3, ShiftVisit.Status.ON_TIME, 0),
        ("anna", -1, ShiftVisit.Status.LATE, 10),
        ("ivan", -1, ShiftVisit.Status.ON_TIME, 0),
        ("olga", -2, ShiftVisit.Status.ABSENT, 0),
    ):
        shift = add(key, offset, time(9), time(15))
        ShiftVisit.objects.create(
            shift=shift, user=shift.user, status=status, late_minutes=late,
            dbegin=shift.dbegin + timedelta(minutes=late),
            dend=None if status == ShiftVisit.Status.ABSENT else shift.dend,
        )

    for offset in (0, 2, 5, 7):
        add("anna", offset, time(12), time(18))
        add("ivan", offset, time(15), time(20))
        add("olga", offset, time(10), time(16, 30))
    for offset in (0, 2, 4):
        add("manager", offset, time(9), time(17))
    ShiftWish.objects.create(
        user=manager, leave_date=today + timedelta(days=3), comment="Нужен выходной",
    )

    add("lena", 0, time(13), time(17))
    add("max", 1, time(8), time(12))
    add("max", 2, time(10), time(16), branch=staff["olga"].branch)
    add("anna", 1, time(12), time(17), draft=True)
    add("lena", 3, time(10), time(14), draft=True)

    ShiftWish.objects.create(
        user=staff["anna"], leave_date=today + timedelta(days=1), comment="Могу после 12",
    )
    ShiftWish.objects.create(
        user=staff["ivan"], leave_date=today + timedelta(days=2),
        comment="Удобнее во второй половине дня", check_manager=True,
    )
    Notice.objects.create(
        user=staff["anna"], create_user=manager, shift=shifts["anna", 0],
        heading="Новая смена", text=f"{today:%d.%m.%Y} вы работаете в кофейне «Центр» с 12:00 до 18:00.",
    )

    for key, offset, recipient, accepted in (
        ("anna", 5, "ivan", False),
        ("max", 1, "anna", True),
    ):
        shift = shifts[key, offset]
        colleague = staff[recipient]
        ShiftSwapRequest.objects.create(
            shift=shift, requested_by=shift.user, offered_to=colleague,
            reason="Нужна замена", colleague_accepted=accepted,
            status=(ShiftSwapRequest.Status.PENDING_MANAGER if accepted
                    else ShiftSwapRequest.Status.PENDING_COLLEAGUE),
        )
        Notice.objects.create(
            user=manager if accepted else colleague, create_user=shift.user, shift=shift,
            heading="Запрос на обмен смены",
            text=f"{shift.user} предлагает обмен смены {shift.date_shift} с {colleague}.",
        )
    return len(shifts)

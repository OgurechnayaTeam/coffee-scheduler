"""Scheduling side effects shared by the REST API and Django admin."""

from django.utils import timezone

from .models import Notice, ShiftHistory, ShiftSwapRequest


def notify(user, heading, text, shift=None, create_user=None):
    if not user:
        return
    Notice.objects.create(
        heading=heading,
        text=text,
        shift=shift,
        user=user,
        create_user=create_user,
    )


def shift_snapshot(shift):
    return {
        "id": shift.pk,
        "user": shift.user_id,
        "branch": shift.branch_id,
        "date_shift": str(shift.date_shift),
        "dbegin": shift.dbegin.isoformat() if shift.dbegin else None,
        "dend": shift.dend.isoformat() if shift.dend else None,
        "is_published": shift.is_published,
        "version": shift.version,
    }


def cancel_pending_swaps(shift_ids):
    ShiftSwapRequest.objects.filter(
        shift_id__in=shift_ids,
        status__in=[
            ShiftSwapRequest.Status.PENDING, ShiftSwapRequest.Status.PENDING_COLLEAGUE,
            ShiftSwapRequest.Status.PENDING_MANAGER,
        ],
    ).update(status=ShiftSwapRequest.Status.REJECTED)


def describe_shift(shift):
    start = timezone.localtime(shift.dbegin)
    end = timezone.localtime(shift.dend)
    location = f", {shift.branch.name}" if shift.branch_id else ""
    return f"{shift.date_shift} {start:%H:%M}–{end:%H:%M}{location}"


def record_shift_change(shift, actor, previous=None):
    """Called in the same transaction as the save, with the original row locked for edits."""
    was_published = previous is not None and previous.is_published
    changed = previous is not None and any(
        getattr(previous, field) != getattr(shift, field)
        for field in ("user_id", "branch_id", "date_shift", "dbegin", "dend")
    )
    if previous:
        shift.version = previous.version + 1
        if changed or not shift.is_published:
            cancel_pending_swaps([shift.pk])
            shift.check_user = False
    if shift.is_published and not was_published:
        shift.published_at = timezone.now()
        shift.modified_after_publish = False
    elif was_published and changed:
        shift.modified_after_publish = True
    shift.save(update_fields=["version", "published_at", "modified_after_publish", "check_user"])

    ShiftHistory.objects.create(
        shift=shift,
        action=ShiftHistory.ActionType.UPDATED if previous else ShiftHistory.ActionType.CREATED,
        changed_by=actor,
        old_data=shift_snapshot(previous) if previous else None,
        new_data=shift_snapshot(shift),
    )
    if was_published and (previous.user_id != shift.user_id or not shift.is_published):
        notify(
            previous.user, "Смена отменена",
            f"Ваша смена отменена. Прежнее назначение — {describe_shift(previous)}.",
            shift=shift, create_user=actor,
        )
    if shift.is_published and (changed or not was_published):
        new_assignment = not was_published or previous.user_id != shift.user_id
        if new_assignment:
            heading = "Новая смена"
            message = f"Вам назначена смена {describe_shift(shift)}."
        else:
            heading = "Изменение смены"
            message = f"Было — {describe_shift(previous)}. Теперь — {describe_shift(shift)}."
        notify(shift.user, heading, message, shift=shift, create_user=actor)

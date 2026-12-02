"""
Task timeline endpoints (HTMX fragment shown at the top of the task detail modal).

A timeline entry is a regular ``TimeSheet`` row. Project, task and employee are
derived from the open task and the logged-in user, so the form only asks for
date, hours spent, status and description.

Visibility:
* superusers, users with ``project.view_timesheet``, project managers and the
  task's managers see every member's entries;
* plain task members see only their own.
"""

from django.core.exceptions import ValidationError
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_http_methods

from attendance.methods.utils import validate_time_format
from horilla.decorators import login_required
from project.comments import _can_access
from project.models import Task, TimeSheet


def _sees_all(request, task, employee):
    user = request.user
    if user.is_superuser or user.has_perm("project.view_timesheet"):
        return True
    if employee is None:
        return False
    return (
        task.project.managers.filter(pk=employee.pk).exists()
        or task.task_managers.filter(pk=employee.pk).exists()
    )


def _render(request, task, errors=None, values=None, show_form=False):
    employee = getattr(request.user, "employee_get", None)
    sees_all = _sees_all(request, task, employee)
    entries = TimeSheet.objects.filter(task_id=task).select_related("employee_id")
    if not sees_all:
        entries = entries.filter(employee_id=employee)
    return render(
        request,
        "cbv/tasks/task_timeline.html",
        {
            "task": task,
            "entries": entries.order_by("-date", "-id"),
            "sees_all": sees_all,
            "statuses": TimeSheet.TIME_SHEET_STATUS,
            "today": timezone.localdate(),
            "errors": errors or [],
            "values": values or {},
            "show_form": show_form or bool(errors),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def task_timeline(request, task_id):
    task = get_object_or_404(Task, pk=task_id)
    if not _can_access(request, task):
        return HttpResponseForbidden("You do not have access to this task.")
    if request.method == "GET":
        return _render(request, task)

    employee = getattr(request.user, "employee_get", None)
    if employee is None:
        return _render(request, task, errors=["No employee profile for this user."])

    values = {
        "date": (request.POST.get("date") or "").strip(),
        "time_spent": (request.POST.get("time_spent") or "").strip(),
        "status": (request.POST.get("status") or "").strip(),
        "description": (request.POST.get("description") or "").strip(),
    }
    date = parse_date(values["date"]) if values["date"] else None
    if date is None:
        return _render(request, task, errors=["Please choose a valid date."], values=values)
    if values["status"] not in dict(TimeSheet.TIME_SHEET_STATUS):
        return _render(request, task, errors=["Please choose a status."], values=values)

    try:
        validate_time_format(values["time_spent"] or "00:00")
    except ValidationError as exc:
        return _render(request, task, errors=exc.messages, values=values)

    entry = TimeSheet(
        project_id=task.project,
        task_id=task,
        employee_id=employee,  # always the logged-in user, never from the form
        date=date,
        time_spent=values["time_spent"] or "00:00",
        status=values["status"],
        description=values["description"],
    )
    try:
        entry.full_clean()
    except ValidationError as exc:
        return _render(request, task, errors=exc.messages, values=values)
    entry.save()
    return _render(request, task)

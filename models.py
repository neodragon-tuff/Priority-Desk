"""
models.py
---------
This file does not touch the database at all. It takes a task
(a plain dictionary, as returned by db.py) and works out things
about it: how urgent it is, which quadrant it belongs in, when its
next occurrence should be if it repeats, and so on.

Keeping this separate from db.py means the urgency formula can be
tested completely on its own, using sample dictionaries, without a
real database being involved.
"""

from datetime import datetime, date, timedelta
import calendar

# Priority weighting used in the urgency score formula.
# A lower weight makes High priority tasks become urgent sooner.
PRIORITY_WEIGHT = {
    "High": 1,
    "Medium": 2,
    "Low": 3
}

# Each effort level is converted to an estimated number of hours,
# which is used to nudge the urgency score (see urgency_score below).
EFFORT_HOURS = {
    "Quick (15 min)": 0.25,
    "Medium (1 hr)": 1,
    "Long (3+ hrs)": 3
}

RECURRING_OPTIONS = ["None", "Daily", "Weekly", "Monthly"]


def days_remaining(task):
    """
    Returns the number of whole days between today and the task's
    deadline. A negative number means the task is overdue.
    """
    deadline = datetime.strptime(task["deadline"], "%Y-%m-%d").date()
    return (deadline - date.today()).days


def urgency_score(task):
    """
    Calculates the urgency score:

        urgency score = (days remaining x priority weight) - (effort hours x 0.5)

    A LOWER score means a task is MORE urgent.

    The first part is the same idea as a simple to-do list: sooner
    deadlines and higher priority both push the score down. The
    second part is what makes the score effort-aware: a task that
    will take longer to finish needs to be STARTED sooner, even if
    its deadline is not the closest one, so its estimated effort in
    hours is subtracted (scaled down by 0.5 so effort nudges the
    order without overpowering the deadline itself). For example,
    two Medium priority tasks both due in 4 days score 8 if they are
    both "Quick", but the one marked "Long (3+ hours)" scores 6.5,
    so it is placed higher in the list because it needs to be
    started first to be finished in time.
    """
    weight = PRIORITY_WEIGHT[task["priority"]]
    effort_hours = EFFORT_HOURS[task["effort"]]
    return (days_remaining(task) * weight) - (effort_hours * 0.5)


def is_due_soon(task):
    """True if the task is due within 24 hours, or already overdue."""
    return days_remaining(task) <= 1


def is_blocked(task, all_tasks_by_id):
    """
    Returns True if this task depends on another task (blocked_by)
    that has not been completed yet. Blocked tasks are still shown,
    but flagged, rather than hidden, so nothing is lost track of.
    """
    if not task.get("blocked_by"):
        return False
    blocking_task = all_tasks_by_id.get(task["blocked_by"])
    return blocking_task is not None and blocking_task["status"] != "complete"


def eisenhower_quadrant(task):
    """
    Classifies a task into one of the four Eisenhower Matrix quadrants,
    used for the matrix view:

        Do First   - urgent and important   (due soon, High priority)
        Schedule   - important, not urgent  (High priority, more time left)
        Delegate   - urgent, not important  (due soon, lower priority)
        Eliminate  - neither                (plenty of time, lower priority)
    """
    urgent = days_remaining(task) <= 2
    important = task["priority"] == "High"

    if urgent and important:
        return "Do First"
    if important and not urgent:
        return "Schedule"
    if urgent and not important:
        return "Delegate"
    return "Eliminate"


def next_recurrence_date(current_deadline, rule):
    """
    Given a deadline string ("YYYY-MM-DD") and a recurring rule
    ("Daily", "Weekly", "Monthly"), returns the next deadline as a
    string in the same format. Used when a recurring task is marked
    complete, so its next occurrence can be created automatically.
    """
    current = datetime.strptime(current_deadline, "%Y-%m-%d").date()

    if rule == "Daily":
        next_date = current + timedelta(days=1)
    elif rule == "Weekly":
        next_date = current + timedelta(weeks=1)
    elif rule == "Monthly":
        # Move to the same day next month, clamped to that month's length
        # (e.g. 31 Jan -> 28/29 Feb) so an invalid date is never produced.
        year = current.year + (1 if current.month == 12 else 0)
        month = 1 if current.month == 12 else current.month + 1
        last_day_of_month = calendar.monthrange(year, month)[1]
        day = min(current.day, last_day_of_month)
        next_date = date(year, month, day)
    else:
        return None

    return next_date.strftime("%Y-%m-%d")


def subtask_completion(subtasks):
    """Returns (done_count, total_count) for a list of subtask dictionaries."""
    total = len(subtasks)
    done = len([s for s in subtasks if s["done"]])
    return done, total

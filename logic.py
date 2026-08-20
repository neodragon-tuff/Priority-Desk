"""
logic.py
--------
Sorting, filtering and searching rules for the task list. Kept
separate from app.py (the Streamlit interface) and models.py (facts
about a single task), so that "which tasks should I show, and in
what order" is one clear, testable place.
"""

from models import urgency_score, eisenhower_quadrant


def sort_by_urgency(tasks):
    """Returns a NEW list ordered from most urgent to least urgent."""
    return sorted(tasks, key=urgency_score)


def filter_by_priority(tasks, priority):
    if priority == "All":
        return tasks
    return [t for t in tasks if t["priority"] == priority]


def filter_by_category(tasks, category):
    if category == "All":
        return tasks
    return [t for t in tasks if t["category"] == category]


def search_tasks(tasks, query):
    """
    Returns tasks whose title, description or category contains the
    search text (case-insensitive). An empty query returns everything.
    """
    query = query.strip().lower()
    if query == "":
        return tasks

    def matches(task):
        haystack = f"{task['title']} {task['description']} {task['category']}".lower()
        return query in haystack

    return [t for t in tasks if matches(t)]


def group_by_quadrant(tasks):
    """
    Returns a dictionary mapping each Eisenhower quadrant name to the
    list of tasks that belong in it, used by the matrix view.
    """
    quadrants = {"Do First": [], "Schedule": [], "Delegate": [], "Eliminate": []}
    for task in tasks:
        quadrants[eisenhower_quadrant(task)].append(task)
    return quadrants


def unique_categories(tasks):
    """Returns a sorted list of every distinct category currently in use."""
    return sorted({t["category"] for t in tasks})

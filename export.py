"""
export.py
---------
Turns the task list into files the user can download: a CSV file for
opening in a spreadsheet, and an .ics calendar file so deadlines can
be imported into Google Calendar, Outlook, or Apple Calendar.

Both functions return plain text/bytes rather than writing to disk,
since Streamlit's download button needs the file's contents directly.
"""

import pandas as pd
from datetime import datetime


def tasks_to_csv(tasks):
    """Returns the task list as CSV text (bytes), ready for download."""
    if not tasks:
        columns = ["id", "title", "description", "deadline", "priority",
                   "effort", "category", "status"]
        df = pd.DataFrame(columns=columns)
    else:
        df = pd.DataFrame(tasks)
        keep = ["id", "title", "description", "deadline", "priority",
                "effort", "category", "status"]
        df = df[[c for c in keep if c in df.columns]]

    return df.to_csv(index=False).encode("utf-8")


def _escape_ics_text(text):
    """Escapes characters that have special meaning in the .ics format."""
    return (text or "").replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def tasks_to_ics(tasks):
    """
    Builds a minimal but valid .ics calendar file containing one
    all-day event per active task, using its deadline as the event
    date. This follows the iCalendar format (RFC 5545) at the level
    a single calendar app needs to import it correctly.
    """
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Priority Desk//Task Export//EN",
        "CALSCALE:GREGORIAN",
    ]

    now_stamp = datetime.now().strftime("%Y%m%dT%H%M%SZ")

    for task in tasks:
        deadline_compact = task["deadline"].replace("-", "")
        description = f"Priority: {task['priority']} | Category: {task['category']}"
        lines += [
            "BEGIN:VEVENT",
            f"UID:task-{task['id']}@priority-desk",
            f"DTSTAMP:{now_stamp}",
            f"DTSTART;VALUE=DATE:{deadline_compact}",
            f"SUMMARY:{_escape_ics_text(task['title'])}",
            f"DESCRIPTION:{_escape_ics_text(description)}",
            "END:VEVENT",
        ]

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines).encode("utf-8")

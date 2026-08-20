"""
db.py
-----
All database code lives here. Nothing else in the project talks to
SQLite directly — every other file goes through the functions below.
This keeps the storage details (table names, SQL syntax) in one place,
so the rest of the program only ever deals with plain Python
dictionaries.

Two tables are used:
  tasks      - one row per task
  subtasks   - one row per checklist item, linked to a task by task_id
"""

import sqlite3
from datetime import datetime, timedelta

DB_NAME = "priority_desk.db"

TRASH_RETENTION_DAYS = 7  # deleted tasks are kept this long before being purged for good


def get_connection():
    connection = sqlite3.connect(DB_NAME)
    connection.row_factory = sqlite3.Row  # lets us read rows like dictionaries
    return connection


def create_tables():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            deadline TEXT NOT NULL,
            priority TEXT NOT NULL,
            effort TEXT NOT NULL DEFAULT 'Medium (1 hr)',
            category TEXT DEFAULT 'General',
            recurring TEXT DEFAULT 'None',
            blocked_by INTEGER,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            completed_at TEXT,
            deleted_at TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subtasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (task_id) REFERENCES tasks (id)
        )
    """)

    connection.commit()
    connection.close()


# ----------------------------------------------------------------------
# TASKS
# ----------------------------------------------------------------------

def add_task(title, description, deadline, priority, effort, category, recurring, blocked_by=None):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        INSERT INTO tasks (title, description, deadline, priority, effort, category,
                            recurring, blocked_by, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
    """, (title, description, deadline, priority, effort, category, recurring,
          blocked_by, datetime.now().isoformat()))
    connection.commit()
    new_id = cursor.lastrowid
    connection.close()
    return new_id


def get_tasks(status="active"):
    """Returns tasks with the given status as a list of dictionaries."""
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM tasks WHERE status = ? ORDER BY id", (status,))
    rows = [dict(row) for row in cursor.fetchall()]
    connection.close()
    return rows


def get_all_tasks():
    """Returns every task regardless of status. Used for analytics."""
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM tasks ORDER BY id")
    rows = [dict(row) for row in cursor.fetchall()]
    connection.close()
    return rows


def get_task(task_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    connection.close()
    return dict(row) if row else None


def complete_task(task_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE tasks SET status = 'complete', completed_at = ? WHERE id = ?",
        (datetime.now().isoformat(), task_id)
    )
    connection.commit()
    connection.close()


def soft_delete_task(task_id):
    """Moves a task to the trash instead of erasing it immediately."""
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE tasks SET status = 'trash', deleted_at = ? WHERE id = ?",
        (datetime.now().isoformat(), task_id)
    )
    connection.commit()
    connection.close()


def restore_task(task_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE tasks SET status = 'active', deleted_at = NULL WHERE id = ?",
        (task_id,)
    )
    connection.commit()
    connection.close()


def permanently_delete_task(task_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("DELETE FROM subtasks WHERE task_id = ?", (task_id,))
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    connection.commit()
    connection.close()


def purge_expired_trash():
    """
    Permanently deletes any task that has been sitting in the trash for
    longer than TRASH_RETENTION_DAYS. Called once whenever the app loads.
    """
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT id, deleted_at FROM tasks WHERE status = 'trash'")
    trashed = cursor.fetchall()

    cutoff = datetime.now() - timedelta(days=TRASH_RETENTION_DAYS)
    expired_ids = [
        row["id"] for row in trashed
        if row["deleted_at"] and datetime.fromisoformat(row["deleted_at"]) < cutoff
    ]

    for task_id in expired_ids:
        cursor.execute("DELETE FROM subtasks WHERE task_id = ?", (task_id,))
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

    connection.commit()
    connection.close()
    return expired_ids


# ----------------------------------------------------------------------
# SUBTASKS
# ----------------------------------------------------------------------

def add_subtask(task_id, title):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("INSERT INTO subtasks (task_id, title, done) VALUES (?, ?, 0)", (task_id, title))
    connection.commit()
    connection.close()


def get_subtasks(task_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM subtasks WHERE task_id = ? ORDER BY id", (task_id,))
    rows = [dict(row) for row in cursor.fetchall()]
    connection.close()
    return rows


def toggle_subtask(subtask_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT done FROM subtasks WHERE id = ?", (subtask_id,))
    current = cursor.fetchone()["done"]
    cursor.execute("UPDATE subtasks SET done = ? WHERE id = ?", (0 if current else 1, subtask_id))
    connection.commit()
    connection.close()


def delete_subtask(subtask_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("DELETE FROM subtasks WHERE id = ?", (subtask_id,))
    connection.commit()
    connection.close()

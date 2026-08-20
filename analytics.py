"""
analytics.py
------------
Turns the raw task history into charts and summary numbers using
pandas and matplotlib. This is what separates the project from a
simple to-do list: instead of only storing and displaying tasks, the
app also processes the history of tasks to find patterns.

Every function here takes a list of task dictionaries (usually every
task ever created, active or not) and returns either a small pandas
DataFrame or a matplotlib Figure, ready to hand to Streamlit.
"""

from datetime import datetime, date, timedelta
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib

matplotlib.rcParams["font.size"] = 9

INK = "#1c2127"
HIGH = "#c7402c"
MEDIUM = "#b9791f"
LOW = "#2f7a6e"
MUTED = "#9aa1a8"


def tasks_to_dataframe(tasks):
    """Converts the raw list of task dictionaries into a pandas DataFrame."""
    df = pd.DataFrame(tasks)
    if df.empty:
        return df
    df["created_at"] = pd.to_datetime(df["created_at"])
    df["completed_at"] = pd.to_datetime(df["completed_at"])
    df["deadline"] = pd.to_datetime(df["deadline"])
    return df


def completion_rate(df):
    """Returns (completed_count, total_count, percentage)."""
    if df.empty:
        return 0, 0, 0
    total = len(df[df["status"] != "trash"])
    completed = len(df[df["status"] == "complete"])
    percentage = round((completed / total) * 100, 1) if total else 0
    return completed, total, percentage


def completions_over_time_chart(df):
    """Line chart: number of tasks completed per day, last 14 days."""
    fig, ax = plt.subplots(figsize=(6, 3))

    window_start = pd.Timestamp(date.today() - timedelta(days=13))
    date_range = pd.date_range(window_start, pd.Timestamp(date.today()))

    if df.empty or df["completed_at"].isna().all():
        counts = pd.Series(0, index=date_range)
    else:
        completed = df.dropna(subset=["completed_at"]).copy()
        completed["day"] = completed["completed_at"].dt.floor("D")
        daily = completed.groupby("day").size()
        counts = daily.reindex(date_range, fill_value=0)

    ax.plot(counts.index, counts.values, color=INK, linewidth=2, marker="o", markersize=3)
    ax.fill_between(counts.index, counts.values, color=INK, alpha=0.08)
    ax.set_title("Tasks completed per day (last 14 days)", loc="left", fontweight="bold", color=INK)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    return fig


def priority_breakdown_chart(df):
    """Bar chart: active tasks vs overdue tasks, split by priority."""
    fig, ax = plt.subplots(figsize=(6, 3))

    priorities = ["High", "Medium", "Low"]
    colors = [HIGH, MEDIUM, LOW]

    if df.empty:
        active_counts = [0, 0, 0]
        overdue_counts = [0, 0, 0]
    else:
        active_df = df[df["status"] == "active"]
        today_ts = pd.Timestamp(date.today())
        overdue_df = active_df[active_df["deadline"] < today_ts]

        active_counts = [len(active_df[active_df["priority"] == p]) for p in priorities]
        overdue_counts = [len(overdue_df[overdue_df["priority"] == p]) for p in priorities]

    x = range(len(priorities))
    ax.bar([i - 0.18 for i in x], active_counts, width=0.36, label="Active", color=colors, alpha=0.55)
    ax.bar([i + 0.18 for i in x], overdue_counts, width=0.36, label="Overdue", color=colors)

    ax.set_xticks(list(x))
    ax.set_xticklabels(priorities)
    ax.set_title("Active vs overdue tasks by priority", loc="left", fontweight="bold", color=INK)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    return fig


def avg_completion_time_by_category(df):
    """Returns a small DataFrame: average days-to-complete per category."""
    if df.empty:
        return pd.DataFrame(columns=["category", "avg_days_to_complete"])

    completed = df.dropna(subset=["completed_at"]).copy()
    if completed.empty:
        return pd.DataFrame(columns=["category", "avg_days_to_complete"])

    completed["days_to_complete"] = (completed["completed_at"] - completed["created_at"]).dt.total_seconds() / 86400
    summary = (
        completed.groupby("category")["days_to_complete"]
        .mean()
        .round(1)
        .reset_index()
        .rename(columns={"days_to_complete": "avg_days_to_complete"})
        .sort_values("avg_days_to_complete")
    )
    return summary


def productivity_streak(df):
    """
    Returns the current streak: the number of consecutive days up to
    and including today (or ending yesterday, if nothing is done yet
    today) in which at least one task was completed.
    """
    if df.empty or df["completed_at"].isna().all():
        return 0

    completed_days = set(df.dropna(subset=["completed_at"])["completed_at"].dt.floor("D").dt.date)

    streak = 0
    cursor = date.today()

    # If nothing was completed today yet, the streak can still count
    # from yesterday backwards.
    if cursor not in completed_days:
        cursor -= timedelta(days=1)

    while cursor in completed_days:
        streak += 1
        cursor -= timedelta(days=1)

    return streak

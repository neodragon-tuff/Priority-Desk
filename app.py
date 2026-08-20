"""
app.py
------
The Streamlit interface. This is the only file that draws anything on
screen — every other file (db, models, logic, analytics, export) is
plain Python with no knowledge of the UI at all. Streamlit turns this
one Python script into a website; every widget below (st.text_input,
st.button, etc.) becomes an element on the page.

Run locally with:   streamlit run app.py
"""

import streamlit as st
from datetime import date, datetime

import db
import models
import logic
import analytics
import export

st.set_page_config(page_title="Priority Desk", page_icon="🗂️", layout="centered")

db.create_tables()
db.purge_expired_trash()  # quietly clean out anything older than 7 days in the trash


# ----------------------------------------------------------------------
# SMALL HELPERS
# ----------------------------------------------------------------------

QUADRANT_HELP = {
    "Do First": "Urgent and important — deal with these today.",
    "Schedule": "Important but not urgent yet — plan time for these.",
    "Delegate": "Urgent but lower priority — hand off if possible.",
    "Eliminate": "Neither urgent nor important right now.",
}

PRIORITY_COLOR = {"High": "#c7402c", "Medium": "#b9791f", "Low": "#2f7a6e"}


def priority_badge(priority):
    color = PRIORITY_COLOR[priority]
    st.markdown(
        f"<span style='background:{color}22;color:{color};padding:2px 8px;"
        f"border-radius:999px;font-size:0.75rem;font-weight:600;'>{priority}</span>",
        unsafe_allow_html=True,
    )


def render_task_card(task, all_tasks_by_id):
    score = models.urgency_score(task)
    due_soon = models.is_due_soon(task)
    blocked = models.is_blocked(task, all_tasks_by_id)
    days = models.days_remaining(task)

    with st.container(border=True):
        if due_soon and not blocked:
            label = "OVERDUE" if days < 0 else "DUE SOON"
            st.markdown(
                f"<div style='background:#c7402c;color:#fff;display:inline-block;"
                f"padding:1px 8px;border-radius:4px;font-size:0.68rem;font-weight:700;"
                f"letter-spacing:0.04em;margin-bottom:6px;'>{label}</div>",
                unsafe_allow_html=True,
            )

        top_col1, top_col2 = st.columns([5, 2])
        with top_col1:
            title_text = f"**{task['title']}**"
            if blocked:
                title_text += "  🔒"
            st.markdown(title_text)
        with top_col2:
            priority_badge(task["priority"])

        deadline_label = task["deadline"]
        if days < 0:
            deadline_label += " (overdue)"
        elif days == 0:
            deadline_label += " (today)"
        elif days == 1:
            deadline_label += " (tomorrow)"

        meta = f"`{deadline_label}` · {task['category']} · {task['effort']} · urgency score `{score:.1f}`"
        st.caption(meta)

        if task["description"]:
            st.write(task["description"])

        if blocked:
            blocker_title = all_tasks_by_id[task["blocked_by"]]["title"]
            st.warning(f"Blocked by: {blocker_title}", icon="🔒")

        if task["recurring"] != "None":
            st.caption(f"🔁 Repeats {task['recurring'].lower()}")

        # --- subtasks ---
        subtasks = db.get_subtasks(task["id"])
        done, total = models.subtask_completion(subtasks)
        expander_label = "Checklist" if total == 0 else f"Checklist ({done}/{total})"
        with st.expander(expander_label):
            for sub in subtasks:
                checked = st.checkbox(sub["title"], value=bool(sub["done"]), key=f"sub_{sub['id']}")
                if checked != bool(sub["done"]):
                    db.toggle_subtask(sub["id"])
                    st.rerun()

            new_sub = st.text_input("Add checklist item", key=f"new_sub_{task['id']}", label_visibility="collapsed",
                                     placeholder="Add a checklist item and press Enter")
            if new_sub:
                db.add_subtask(task["id"], new_sub)
                st.rerun()

        # --- actions ---
        action_col1, action_col2 = st.columns(2)
        with action_col1:
            if st.button("✓ Complete", key=f"complete_{task['id']}", use_container_width=True, disabled=blocked):
                db.complete_task(task["id"])
                if task["recurring"] != "None":
                    next_date = models.next_recurrence_date(task["deadline"], task["recurring"])
                    db.add_task(task["title"], task["description"], next_date, task["priority"],
                                task["effort"], task["category"], task["recurring"])
                st.rerun()
        with action_col2:
            if st.button("🗑 Delete", key=f"delete_{task['id']}", use_container_width=True):
                db.soft_delete_task(task["id"])
                st.rerun()


# ----------------------------------------------------------------------
# SIDEBAR NAVIGATION
# ----------------------------------------------------------------------

st.sidebar.title("🗂️ Priority Desk")
page = st.sidebar.radio("Go to", ["Tasks", "Analytics", "Trash"], label_visibility="collapsed")

st.sidebar.divider()
st.sidebar.caption(
    "Urgency score = (days remaining × priority weight) − (effort hours × 0.5). "
    "Lower score = more urgent."
)


# ----------------------------------------------------------------------
# PAGE: TASKS
# ----------------------------------------------------------------------

if page == "Tasks":
    st.title("Priority Desk")
    st.caption("Every task, automatically triaged by urgency — not just deadline.")

    with st.expander("➕ Add a new task", expanded=False):
        with st.form("add_task_form", clear_on_submit=True):
            title = st.text_input("Title")
            description = st.text_area("Description (optional)", height=70)

            col1, col2 = st.columns(2)
            with col1:
                deadline = st.date_input("Deadline", value=date.today())
                priority = st.selectbox("Priority", ["High", "Medium", "Low"], index=1)
            with col2:
                effort = st.selectbox("Estimated effort", list(models.EFFORT_HOURS.keys()), index=1)
                category = st.text_input("Category", value="General")

            recurring = st.selectbox("Repeats", models.RECURRING_OPTIONS)

            active_tasks = db.get_tasks("active")
            blocker_options = {"None": None}
            blocker_options.update({f"#{t['id']} – {t['title']}": t["id"] for t in active_tasks})
            blocker_label = st.selectbox("Blocked by (optional)", list(blocker_options.keys()))

            submitted = st.form_submit_button("Add task", use_container_width=True)

            if submitted:
                if title.strip() == "":
                    st.error("Title cannot be blank.")
                else:
                    db.add_task(
                        title.strip(), description.strip(), deadline.strftime("%Y-%m-%d"),
                        priority, effort, category.strip() or "General", recurring,
                        blocker_options[blocker_label]
                    )
                    st.success(f"Added \u201c{title}\u201d.")
                    st.rerun()

    st.divider()

    active_tasks = db.get_tasks("active")
    all_tasks_by_id = {t["id"]: t for t in db.get_all_tasks()}

    filter_col1, filter_col2, filter_col3 = st.columns([2, 2, 3])
    with filter_col1:
        priority_filter = st.selectbox("Priority", ["All", "High", "Medium", "Low"])
    with filter_col2:
        categories = ["All"] + logic.unique_categories(active_tasks)
        category_filter = st.selectbox("Category", categories)
    with filter_col3:
        search_query = st.text_input("Search", placeholder="Search title, notes, category…")

    view_mode = st.radio("View", ["Priority list", "Eisenhower matrix"], horizontal=True)

    filtered = logic.filter_by_priority(active_tasks, priority_filter)
    filtered = logic.filter_by_category(filtered, category_filter)
    filtered = logic.search_tasks(filtered, search_query)

    if not filtered:
        st.info("No tasks match — add one above, or clear your filters.")
    elif view_mode == "Priority list":
        sorted_tasks = logic.sort_by_urgency(filtered)
        for task in sorted_tasks:
            render_task_card(task, all_tasks_by_id)
    else:
        quadrants = logic.group_by_quadrant(filtered)
        quad_order = ["Do First", "Schedule", "Delegate", "Eliminate"]
        cols = st.columns(2)
        for i, quadrant in enumerate(quad_order):
            with cols[i % 2]:
                st.markdown(f"**{quadrant}**")
                st.caption(QUADRANT_HELP[quadrant])
                tasks_here = logic.sort_by_urgency(quadrants[quadrant])
                if not tasks_here:
                    st.caption("— empty —")
                for task in tasks_here:
                    render_task_card(task, all_tasks_by_id)
                st.write("")


# ----------------------------------------------------------------------
# PAGE: ANALYTICS
# ----------------------------------------------------------------------

elif page == "Analytics":
    st.title("Analytics")
    st.caption("What the task history says about how work actually gets done.")

    all_tasks = db.get_all_tasks()
    df = analytics.tasks_to_dataframe(all_tasks)

    completed, total, pct = analytics.completion_rate(df)
    streak = analytics.productivity_streak(df)

    stat_col1, stat_col2, stat_col3 = st.columns(3)
    stat_col1.metric("Completion rate", f"{pct}%", help=f"{completed} of {total} tasks completed")
    stat_col2.metric("Current streak", f"{streak} day{'s' if streak != 1 else ''}")
    stat_col3.metric("Total tasks logged", total)

    st.divider()
    st.pyplot(analytics.completions_over_time_chart(df))
    st.pyplot(analytics.priority_breakdown_chart(df))

    st.subheader("Average time to complete, by category")
    avg_df = analytics.avg_completion_time_by_category(df)
    if avg_df.empty:
        st.caption("Complete a few tasks in different categories to see this breakdown.")
    else:
        st.dataframe(avg_df.rename(columns={
            "category": "Category", "avg_days_to_complete": "Avg. days to complete"
        }), use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Export")
    export_col1, export_col2 = st.columns(2)
    with export_col1:
        st.download_button(
            "⬇ Download tasks as CSV",
            data=export.tasks_to_csv(all_tasks),
            file_name="priority_desk_tasks.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with export_col2:
        active_tasks = db.get_tasks("active")
        st.download_button(
            "⬇ Download deadlines as calendar (.ics)",
            data=export.tasks_to_ics(active_tasks),
            file_name="priority_desk_deadlines.ics",
            mime="text/calendar",
            use_container_width=True,
        )


# ----------------------------------------------------------------------
# PAGE: TRASH
# ----------------------------------------------------------------------

elif page == "Trash":
    st.title("Trash")
    st.caption(f"Deleted tasks are kept for {db.TRASH_RETENTION_DAYS} days before being removed for good.")

    trashed_tasks = db.get_tasks("trash")

    if not trashed_tasks:
        st.info("Trash is empty.")
    else:
        for task in trashed_tasks:
            with st.container(border=True):
                col1, col2 = st.columns([4, 2])
                with col1:
                    st.markdown(f"**{task['title']}**")
                    deleted_at = datetime.fromisoformat(task["deleted_at"])
                    days_left = db.TRASH_RETENTION_DAYS - (datetime.now() - deleted_at).days
                    st.caption(f"Deleted on {deleted_at.strftime('%d %b %Y')} · "
                               f"removed permanently in {max(days_left, 0)} day(s)")
                with col2:
                    if st.button("↺ Restore", key=f"restore_{task['id']}", use_container_width=True):
                        db.restore_task(task["id"])
                        st.rerun()
                    if st.button("Delete forever", key=f"purge_{task['id']}", use_container_width=True):
                        db.permanently_delete_task(task["id"])
                        st.rerun()

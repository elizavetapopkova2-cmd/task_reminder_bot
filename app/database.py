import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from app.utils import normalize_tags


ACTIVE = "active"
DONE = "done"


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _init_schema(self) -> None:
        with self._connect() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    telegram_id INTEGER PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    tags TEXT,
                    priority TEXT NOT NULL DEFAULT 'normal',
                    status TEXT NOT NULL DEFAULT 'active',
                    deadline_at TEXT,
                    remind_at TEXT,
                    reminder_sent INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    completed_at TEXT,
                    FOREIGN KEY (user_id) REFERENCES users (telegram_id)
                );

                CREATE TABLE IF NOT EXISTS comments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (task_id) REFERENCES tasks (id)
                );
                """
            )

    def add_user(self, telegram_id: int, username: str | None, full_name: str) -> None:
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO users (telegram_id, username, full_name, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    username = excluded.username,
                    full_name = excluded.full_name
                """,
                (telegram_id, username, full_name, _now()),
            )

    def add_task(
        self,
        user_id: int,
        title: str,
        description: str | None,
        deadline_at: str | None,
        tags: str | None,
    ) -> int:
        now = _now()
        with self._connect() as con:
            cursor = con.execute(
                """
                INSERT INTO tasks (
                    user_id, title, description, tags, deadline_at,
                    remind_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    title,
                    description,
                    normalize_tags(tags) if tags else None,
                    deadline_at,
                    deadline_at,
                    now,
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def _all_tasks(self, user_id: int) -> list[sqlite3.Row]:
        with self._connect() as con:
            return list(
                con.execute(
                    """
                    SELECT *
                    FROM tasks
                    WHERE user_id = ?
                    ORDER BY
                        CASE WHEN deadline_at IS NULL THEN 1 ELSE 0 END,
                        deadline_at ASC,
                        created_at DESC
                    """,
                    (user_id,),
                )
            )

    def list_tasks(self, user_id: int, status: str | None = ACTIVE, limit: int = 20) -> list[sqlite3.Row]:
        tasks = self._all_tasks(user_id)
        if status is not None:
            tasks = [task for task in tasks if task["status"] == status]
        return tasks[:limit]

    def list_tasks_by_tag(
        self,
        user_id: int,
        tag: str,
        status: str | None = None,
    ) -> list[sqlite3.Row]:
        tag = tag.strip().lower()
        filtered = []
        for task in self._all_tasks(user_id):
            task_tags = _split_tags(task["tags"])
            if tag in task_tags and (status is None or task["status"] == status):
                filtered.append(task)
        return filtered

    def list_tags(self, user_id: int) -> list[str]:
        tags = set()
        for task in self._all_tasks(user_id):
            tags.update(_split_tags(task["tags"]))
        return sorted(tags)

    def get_task(self, task_id: int, user_id: int) -> sqlite3.Row | None:
        with self._connect() as con:
            return con.execute(
                "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, user_id),
            ).fetchone()

    def complete_task(self, task_id: int, user_id: int) -> bool:
        now = _now()
        with self._connect() as con:
            cursor = con.execute(
                """
                UPDATE tasks
                SET status = ?, completed_at = ?, updated_at = ?
                WHERE id = ? AND user_id = ? AND status = ?
                """,
                (DONE, now, now, task_id, user_id, ACTIVE),
            )
            return cursor.rowcount > 0

    def update_task_field(self, task_id: int, user_id: int, field: str, value: str | None) -> bool:
        allowed_fields = {"title", "description", "deadline_at", "tags"}
        if field not in allowed_fields:
            return False

        if field == "tags":
            value = normalize_tags(value) if value else None

        now = _now()
        with self._connect() as con:
            cursor = con.execute(
                f"""
                UPDATE tasks
                SET {field} = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (value, now, task_id, user_id),
            )
            if field == "deadline_at" and cursor.rowcount > 0:
                con.execute(
                    """
                    UPDATE tasks
                    SET remind_at = ?, reminder_sent = 0
                    WHERE id = ? AND user_id = ?
                    """,
                    (value, task_id, user_id),
                )
            return cursor.rowcount > 0

    def delete_task(self, task_id: int, user_id: int) -> bool:
        if self.get_task(task_id, user_id) is None:
            return False

        with self._connect() as con:
            con.execute("DELETE FROM comments WHERE task_id = ?", (task_id,))
            con.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
        return True

    def add_comment(self, task_id: int, user_id: int, text: str) -> bool:
        if self.get_task(task_id, user_id) is None:
            return False

        with self._connect() as con:
            con.execute(
                """
                INSERT INTO comments (task_id, user_id, text, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (task_id, user_id, text, _now()),
            )
            con.execute(
                "UPDATE tasks SET updated_at = ? WHERE id = ? AND user_id = ?",
                (_now(), task_id, user_id),
            )
        return True

    def list_comments(self, task_id: int, user_id: int) -> list[sqlite3.Row]:
        if self.get_task(task_id, user_id) is None:
            return []

        with self._connect() as con:
            return list(
                con.execute(
                    """
                    SELECT *
                    FROM comments
                    WHERE task_id = ?
                    ORDER BY created_at DESC
                    LIMIT 5
                    """,
                    (task_id,),
                )
            )

    def get_stats(self, user_id: int, start_at: str, end_at: str) -> dict[str, int | float]:
        with self._connect() as con:
            total = con.execute(
                """
                SELECT COUNT(*)
                FROM tasks
                WHERE user_id = ? AND created_at >= ? AND created_at < ?
                """,
                (user_id, start_at, end_at),
            ).fetchone()[0]
            done = con.execute(
                """
                SELECT COUNT(*)
                FROM tasks
                WHERE user_id = ? AND status = ? AND created_at >= ? AND created_at < ?
                """,
                (user_id, DONE, start_at, end_at),
            ).fetchone()[0]
            active = con.execute(
                """
                SELECT COUNT(*)
                FROM tasks
                WHERE user_id = ? AND status = ? AND created_at >= ? AND created_at < ?
                """,
                (user_id, ACTIVE, start_at, end_at),
            ).fetchone()[0]

        percent = round((done / total) * 100, 1) if total else 0
        return {"total": total, "done": done, "active": active, "percent": percent}

    def get_pending_reminders(self, now: str) -> list[sqlite3.Row]:
        with self._connect() as con:
            return list(
                con.execute(
                    """
                    SELECT *
                    FROM tasks
                    WHERE status = ?
                        AND remind_at IS NOT NULL
                        AND remind_at <= ?
                        AND reminder_sent = 0
                    """,
                    (ACTIVE, now),
                )
            )

    def mark_reminder_sent(self, task_id: int) -> None:
        with self._connect() as con:
            con.execute(
                "UPDATE tasks SET reminder_sent = 1, updated_at = ? WHERE id = ?",
                (_now(), task_id),
            )


def _split_tags(value: str | None) -> list[str]:
    if not value:
        return []
    return [tag.strip().lower() for tag in value.split(",") if tag.strip()]


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")

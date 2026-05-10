"""SQLite-backed storage. All queries are scoped by telegram_id,
so each user only ever sees their own URLs and notifications."""
import os
import sqlite3
from contextlib import contextmanager
from typing import List, Optional, Tuple


class Database:
    def __init__(self, path: str):
        self.path = path
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path)
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as c:
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    telegram_id INTEGER PRIMARY KEY,
                    joined_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS urls (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id  INTEGER NOT NULL,
                    url          TEXT NOT NULL,
                    last_hash    TEXT,
                    last_checked TIMESTAMP,
                    added_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (telegram_id) REFERENCES users(telegram_id) ON DELETE CASCADE,
                    UNIQUE (telegram_id, url)
                )
                """
            )
            c.execute("CREATE INDEX IF NOT EXISTS idx_urls_user ON urls(telegram_id)")

    # --- user lifecycle -------------------------------------------------

    def add_user(self, telegram_id: int) -> bool:
        """Returns True if the user was newly created, False if they already existed."""
        with self._conn() as c:
            cur = c.execute(
                "INSERT OR IGNORE INTO users (telegram_id) VALUES (?)",
                (telegram_id,),
            )
            return cur.rowcount > 0

    def remove_user(self, telegram_id: int) -> bool:
        """Cascades and deletes the user's URLs as well. Returns True if a user was removed."""
        with self._conn() as c:
            cur = c.execute("DELETE FROM users WHERE telegram_id = ?", (telegram_id,))
            return cur.rowcount > 0

    def user_exists(self, telegram_id: int) -> bool:
        with self._conn() as c:
            cur = c.execute(
                "SELECT 1 FROM users WHERE telegram_id = ?", (telegram_id,)
            )
            return cur.fetchone() is not None

    # --- urls -----------------------------------------------------------

    def add_url(self, telegram_id: int, url: str) -> bool:
        """Returns True if added, False if it was already in the user's list."""
        with self._conn() as c:
            try:
                c.execute(
                    "INSERT INTO urls (telegram_id, url) VALUES (?, ?)",
                    (telegram_id, url),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def get_urls(self, telegram_id: int) -> List[Tuple[int, str]]:
        """Returns [(url_id, url), ...] in insertion order."""
        with self._conn() as c:
            cur = c.execute(
                "SELECT id, url FROM urls WHERE telegram_id = ? ORDER BY added_at, id",
                (telegram_id,),
            )
            return cur.fetchall()

    def delete_url_by_position(self, telegram_id: int, position: int) -> Optional[str]:
        """Position is 1-indexed, matching what the user sees from /showurl.
        Returns the deleted URL or None if the position was invalid."""
        urls = self.get_urls(telegram_id)
        if 1 <= position <= len(urls):
            url_id, url = urls[position - 1]
            with self._conn() as c:
                c.execute(
                    "DELETE FROM urls WHERE id = ? AND telegram_id = ?",
                    (url_id, telegram_id),
                )
            return url
        return None

    # --- monitoring -----------------------------------------------------

    def get_all_urls_for_check(self) -> List[Tuple[int, int, str, Optional[str]]]:
        """Returns [(url_id, telegram_id, url, last_hash), ...] across all users."""
        with self._conn() as c:
            cur = c.execute(
                "SELECT id, telegram_id, url, last_hash FROM urls"
            )
            return cur.fetchall()

    def update_url_hash(self, url_id: int, new_hash: str) -> None:
        with self._conn() as c:
            c.execute(
                "UPDATE urls SET last_hash = ?, last_checked = CURRENT_TIMESTAMP "
                "WHERE id = ?",
                (new_hash, url_id),
            )

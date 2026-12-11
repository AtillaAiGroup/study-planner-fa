"""SQLite storage for subjects, flashcards, reviews and study sessions."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .core import PlanBlock, Sm2State, SubjectLoad, build_daily_plan, sm2_update

_SCHEMA = """
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    exam_date TEXT,
    color TEXT NOT NULL DEFAULT '#f97316',
    created_at TEXT NOT NULL DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    front TEXT NOT NULL,
    back TEXT NOT NULL,
    ease REAL NOT NULL DEFAULT 2.5,
    interval_days INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    due_date TEXT NOT NULL DEFAULT (date('now')),
    created_at TEXT NOT NULL DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
    quality INTEGER NOT NULL CHECK (quality BETWEEN 0 AND 5),
    reviewed_on TEXT NOT NULL DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    minutes INTEGER NOT NULL CHECK (minutes > 0),
    studied_on TEXT NOT NULL DEFAULT (date('now'))
);
"""


@dataclass(frozen=True)
class Subject:
    id: int
    name: str
    exam_date: date | None
    color: str

    def days_to_exam(self, today: date) -> int | None:
        return (self.exam_date - today).days if self.exam_date else None


@dataclass(frozen=True)
class Card:
    id: int
    subject_id: int
    subject_name: str
    front: str
    back: str
    ease: float
    interval_days: int
    repetitions: int
    due_date: date


@dataclass(frozen=True)
class Stats:
    subjects: int
    cards: int
    due_today: int
    reviews_total: int
    retention_pct: float | None  # share of reviews with quality >= 3
    minutes_last_7_days: int
    study_streak_days: int
    next_exam: Subject | None


class Store:
    """Thin, typed wrapper around a SQLite database file (or ``:memory:``)."""

    def __init__(self, db_path: str | Path = "study-planner.db") -> None:
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- subjects ---------------------------------------------------------
    def add_subject(
        self, name: str, exam_date: date | None = None, color: str = "#f97316"
    ) -> int:
        name = name.strip()
        if not name:
            raise ValueError("نام درس نمی‌تواند خالی باشد")
        cur = self._conn.execute(
            "INSERT INTO subjects(name, exam_date, color) VALUES (?, ?, ?)",
            (name, exam_date.isoformat() if exam_date else None, color),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def list_subjects(self) -> list[Subject]:
        rows = self._conn.execute(
            "SELECT * FROM subjects ORDER BY exam_date IS NULL, exam_date, id"
        ).fetchall()
        return [self._subject(row) for row in rows]

    def delete_subject(self, subject_id: int) -> bool:
        cur = self._conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        self._conn.commit()
        return cur.rowcount > 0

    @staticmethod
    def _subject(row: sqlite3.Row) -> Subject:
        return Subject(
            id=row["id"],
            name=row["name"],
            exam_date=date.fromisoformat(row["exam_date"]) if row["exam_date"] else None,
            color=row["color"],
        )

    # -- cards & reviews ----------------------------------------------------
    def add_card(self, subject_id: int, front: str, back: str) -> int:
        if not front.strip() or not back.strip():
            raise ValueError("روی کارت و پشت کارت نمی‌توانند خالی باشند")
        if not self._conn.execute(
            "SELECT 1 FROM subjects WHERE id = ?", (subject_id,)
        ).fetchone():
            raise ValueError("درس انتخاب‌شده وجود ندارد")
        cur = self._conn.execute(
            "INSERT INTO cards(subject_id, front, back) VALUES (?, ?, ?)",
            (subject_id, front.strip(), back.strip()),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def list_cards(self, subject_id: int | None = None) -> list[Card]:
        sql = (
            "SELECT c.*, s.name AS subject_name FROM cards c "
            "JOIN subjects s ON s.id = c.subject_id "
        )
        params: tuple[object, ...] = ()
        if subject_id is not None:
            sql += "WHERE c.subject_id = ? "
            params = (subject_id,)
        sql += "ORDER BY c.due_date, c.id"
        return [self._card(r) for r in self._conn.execute(sql, params).fetchall()]

    def due_cards(self, today: date | None = None, limit: int = 100) -> list[Card]:
        today = today or date.today()
        rows = self._conn.execute(
            "SELECT c.*, s.name AS subject_name FROM cards c "
            "JOIN subjects s ON s.id = c.subject_id "
            "WHERE c.due_date <= ? ORDER BY c.due_date, c.id LIMIT ?",
            (today.isoformat(), limit),
        ).fetchall()
        return [self._card(r) for r in rows]

    @staticmethod
    def _card(row: sqlite3.Row) -> Card:
        return Card(
            id=row["id"],
            subject_id=row["subject_id"],
            subject_name=row["subject_name"],
            front=row["front"],
            back=row["back"],
            ease=row["ease"],
            interval_days=row["interval_days"],
            repetitions=row["repetitions"],
            due_date=date.fromisoformat(row["due_date"]),
        )

    def record_review(
        self, card_id: int, quality: int, reviewed_on: date | None = None
    ) -> Card:
        """Grade a card with SM-2 and schedule its next review."""
        reviewed_on = reviewed_on or date.today()
        row = self._conn.execute(
            "SELECT c.*, s.name AS subject_name FROM cards c "
            "JOIN subjects s ON s.id = c.subject_id WHERE c.id = ?",
            (card_id,),
        ).fetchone()
        if row is None:
            raise ValueError("کارت وجود ندارد")
        state = sm2_update(
            Sm2State(row["ease"], row["interval_days"], row["repetitions"]), quality
        )
        self._conn.execute(
            "UPDATE cards SET ease = ?, interval_days = ?, repetitions = ?, "
            "due_date = ? WHERE id = ?",
            (
                state.ease,
                state.interval_days,
                state.repetitions,
                state.due_date(reviewed_on).isoformat(),
                card_id,
            ),
        )
        self._conn.execute(
            "INSERT INTO reviews(card_id, quality, reviewed_on) VALUES (?, ?, ?)",
            (card_id, quality, reviewed_on.isoformat()),
        )
        self._conn.commit()
        return self._card(
            self._conn.execute(
                "SELECT c.*, s.name AS subject_name FROM cards c "
                "JOIN subjects s ON s.id = c.subject_id WHERE c.id = ?",
                (card_id,),
            ).fetchone()
        )

    # -- sessions, plan, stats ---------------------------------------------
    def log_session(
        self, minutes: int, subject_id: int | None = None, studied_on: date | None = None
    ) -> int:
        if minutes <= 0:
            raise ValueError("مدت مطالعه باید مثبت باشد")
        cur = self._conn.execute(
            "INSERT INTO sessions(subject_id, minutes, studied_on) VALUES (?, ?, ?)",
            (subject_id, minutes, (studied_on or date.today()).isoformat()),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def daily_plan(
        self, available_minutes: int = 120, today: date | None = None
    ) -> list[PlanBlock]:
        today = today or date.today()
        loads: list[SubjectLoad] = []
        for subject in self.list_subjects():
            due = self._conn.execute(
                "SELECT COUNT(*) FROM cards WHERE subject_id = ? AND due_date <= ?",
                (subject.id, today.isoformat()),
            ).fetchone()[0]
            total = self._conn.execute(
                "SELECT COUNT(*) FROM cards WHERE subject_id = ?", (subject.id,)
            ).fetchone()[0]
            loads.append(
                SubjectLoad(subject.id, subject.name, subject.exam_date, due, total)
            )
        return build_daily_plan(loads, today, available_minutes)

    def stats(self, today: date | None = None) -> Stats:
        today = today or date.today()
        one = lambda sql, p=(): self._conn.execute(sql, p).fetchone()[0]  # noqa: E731
        reviews = one("SELECT COUNT(*) FROM reviews")
        remembered = one("SELECT COUNT(*) FROM reviews WHERE quality >= 3")
        week_ago = (today - timedelta(days=6)).isoformat()
        minutes = one(
            "SELECT COALESCE(SUM(minutes), 0) FROM sessions WHERE studied_on >= ?",
            (week_ago,),
        )
        days = {
            date.fromisoformat(r[0])
            for r in self._conn.execute("SELECT DISTINCT studied_on FROM sessions")
        }
        streak, cursor = 0, today
        if cursor not in days:
            cursor -= timedelta(days=1)  # streak survives until end of today
        while cursor in days:
            streak += 1
            cursor -= timedelta(days=1)
        upcoming = [
            s for s in self.list_subjects() if s.exam_date and s.exam_date >= today
        ]
        return Stats(
            subjects=one("SELECT COUNT(*) FROM subjects"),
            cards=one("SELECT COUNT(*) FROM cards"),
            due_today=one(
                "SELECT COUNT(*) FROM cards WHERE due_date <= ?", (today.isoformat(),)
            ),
            reviews_total=reviews,
            retention_pct=round(100.0 * remembered / reviews, 1) if reviews else None,
            minutes_last_7_days=int(minutes),
            study_streak_days=streak,
            next_exam=upcoming[0] if upcoming else None,
        )

    def seed_demo(self, today: date | None = None) -> None:
        """Insert sample subjects/cards/sessions (only into an empty database)."""
        today = today or date.today()
        if self.list_subjects():
            return
        math = self.add_subject("ریاضی", today + timedelta(days=9), "#f97316")
        bio = self.add_subject("زیست‌شناسی", today + timedelta(days=21), "#16a34a")
        eng = self.add_subject("زبان انگلیسی", today + timedelta(days=4), "#2563eb")
        samples = [
            (math, "مشتق sin(x) چیست؟", "cos(x)"),
            (math, "فرمول حل معادله درجه دو؟", "x = (−b ± √(b²−4ac)) / 2a"),
            (bio, "وظیفه میتوکندری چیست؟", "تولید انرژی (ATP) در سلول"),
            (bio, "DNA از چه واحدهایی ساخته شده؟", "نوکلئوتیدها: A، T، C، G"),
            (eng, "معنی واژه «inevitable»؟", "اجتناب‌ناپذیر"),
            (eng, "گذشته فعل «go»؟", "went"),
        ]
        for subject_id, front, back in samples:
            self.add_card(subject_id, front, back)
        for offset, minutes in [(2, 45), (1, 60), (0, 30)]:
            self.log_session(minutes, math, today - timedelta(days=offset))

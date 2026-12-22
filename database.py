"""SQLite persistence for analyzed customer reviews."""

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal, Sequence, TypedDict


DB_FILE = Path(__file__).with_name("feedback.db")


class ReviewRecord(TypedDict):
    review: str
    label: Literal["positive", "negative", "neutral"]
    score: int
    theme: str


HistoryRow = tuple[str, str, int, str]


def init_db() -> None:
    """Create the feedback table if it does not exist."""
    with closing(sqlite3.connect(DB_FILE)) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY,
                    review TEXT NOT NULL,
                    label TEXT NOT NULL
                        CHECK (label IN ('positive', 'negative', 'neutral')),
                    score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
                    theme TEXT NOT NULL
                )
                """
            )


def save_results(results: Sequence[ReviewRecord]) -> None:
    """Save analyzed reviews as one transaction."""
    if not results:
        raise ValueError("There are no successful review results to save.")

    values = [
        (result["review"], result["label"], result["score"], result["theme"])
        for result in results
    ]
    with closing(sqlite3.connect(DB_FILE)) as connection:
        with connection:
            connection.executemany(
                """
                INSERT INTO feedback (review, label, score, theme)
                VALUES (?, ?, ?, ?)
                """,
                values,
            )


def load_history() -> list[HistoryRow]:
    """Return saved reviews, newest first."""
    with closing(sqlite3.connect(DB_FILE)) as connection:
        rows: list[HistoryRow] = connection.execute(
            """
            SELECT review, label, score, theme
            FROM feedback
            ORDER BY id DESC
            """
        ).fetchall()
    return rows

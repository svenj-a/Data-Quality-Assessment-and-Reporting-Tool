import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = "results/assessment_results.db"


def initialize_database():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS evaluation_run (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                source_name TEXT,
                reference_name TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS check_result (
                result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                check_name TEXT NOT NULL,
                scope TEXT NOT NULL,
                status TEXT NOT NULL,
                items_checked INTEGER,
                issues_found INTEGER,
                message TEXT,
                empty_details_message TEXT,
                details_heading TEXT,
                score_percent REAL,
                details_json TEXT NOT NULL DEFAULT '[]',
                FOREIGN KEY (run_id)
                    REFERENCES evaluation_run(run_id)
            )
        """)

        # Migrate existing databases
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(evaluation_run)"
            ).fetchall()
        }

        if "reference_name" not in columns:
            conn.execute("""
                ALTER TABLE evaluation_run
                ADD COLUMN reference_name TEXT
            """)


def save_evaluation(
    results,
    source_name=None,
    reference_name=None
):
    initialize_database()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO evaluation_run
                (started_at, source_name, reference_name)
            VALUES (?, ?, ?)
            """,
            (
                datetime.now(timezone.utc).isoformat(),
                source_name,
                reference_name
            ),
        )

        run_id = cursor.lastrowid

        for result in results:
            conn.execute(
                """
                INSERT INTO check_result (
                    run_id,
                    check_name,
                    scope,
                    status,
                    items_checked,
                    issues_found,
                    message,
                    score_percent,
                    empty_details_message,
                    details_heading,
                    details_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    result["check_name"],
                    result["scope"],
                    result["status"],
                    result.get("items_checked"),
                    result.get("issues_found"),
                    result.get("message"),
                    result.get("score_percent"),
                    result.get("empty_details_message"),
                    result.get("details_heading"),
                    json.dumps(
                        result.get("details", []),
                        ensure_ascii=False,
                    ),
                ),
            )

    return run_id

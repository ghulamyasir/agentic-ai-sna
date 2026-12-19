import json
import os
from contextlib import contextmanager
from typing import Any, Dict, List

import psycopg2
from psycopg2.extras import RealDictCursor


def _get_db_params() -> Dict[str, Any]:
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "agentic_db"),
        "user": os.getenv("DB_USER", "agentic_user"),
        "password": os.getenv("DB_PASSWORD", ""),
    }


@contextmanager
def get_conn():
    conn = psycopg2.connect(**_get_db_params())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create required tables if they do not already exist."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_logs (
                    id SERIAL PRIMARY KEY,
                    user_prompt TEXT NOT NULL,
                    tool_used VARCHAR(100) NOT NULL,
                    tool_result JSONB,
                    ai_response TEXT NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS notes (
                    id SERIAL PRIMARY KEY,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                """
            )


def check_db_health() -> bool:
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                return cur.fetchone()[0] == 1
    except Exception:
        return False


def save_note(content: str) -> Dict[str, Any]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "INSERT INTO notes (content) VALUES (%s) RETURNING id, content, created_at;",
                (content,),
            )
            row = dict(cur.fetchone())
            row["created_at"] = row["created_at"].isoformat()
            return row


def list_notes(limit: int = 5) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT id, content, created_at FROM notes ORDER BY id DESC LIMIT %s;",
                (limit,),
            )
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                d["created_at"] = d["created_at"].isoformat()
                rows.append(d)
            return rows


def log_execution(
    user_prompt: str,
    tool_used: str,
    tool_result: Dict[str, Any],
    ai_response: str,
) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO agent_logs (user_prompt, tool_used, tool_result, ai_response)
                VALUES (%s, %s, %s, %s)
                RETURNING id;
                """,
                (user_prompt, tool_used, json.dumps(tool_result), ai_response),
            )
            return cur.fetchone()[0]


def get_recent_logs(limit: int = 10) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, user_prompt, tool_used, tool_result, ai_response, created_at
                FROM agent_logs
                ORDER BY id DESC
                LIMIT %s;
                """,
                (limit,),
            )
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                d["created_at"] = d["created_at"].isoformat()
                rows.append(d)
            return rows

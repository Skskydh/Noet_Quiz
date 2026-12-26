"""SQLite database schema & CRUD layer for Noet Adaptive NLP Chatbot."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from ml.personalization import LEVEL_MASCOT, classify_mastery_label

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "app.db"


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    conn = get_conn()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                avatar_color TEXT NOT NULL DEFAULT '#7253FF',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS chat_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                topic TEXT,
                mode TEXT NOT NULL DEFAULT 'adaptive',
                current_difficulty TEXT NOT NULL DEFAULT 'mudah',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                msg_type TEXT NOT NULL DEFAULT 'text',
                metadata_json TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS quiz_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_id INTEGER,
                question_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                question_text TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                bloom_level TEXT NOT NULL DEFAULT 'C1-Mengingat',
                wh_type TEXT NOT NULL DEFAULT 'Apa',
                user_answer TEXT NOT NULL,
                correct_answer TEXT NOT NULL,
                is_correct INTEGER NOT NULL,
                exact_match REAL NOT NULL DEFAULT 0.0,
                token_f1 REAL NOT NULL DEFAULT 0.0,
                semantic_sim REAL NOT NULL DEFAULT 0.0,
                score_combined REAL NOT NULL DEFAULT 0.0,
                response_time_ms INTEGER NOT NULL DEFAULT 0,
                hint_used INTEGER NOT NULL DEFAULT 0,
                theta_after REAL NOT NULL DEFAULT 0.0,
                next_difficulty TEXT NOT NULL DEFAULT 'mudah',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS personalization_matrix (
                user_id INTEGER NOT NULL,
                topic TEXT NOT NULL,
                ability_theta REAL NOT NULL DEFAULT -0.45,
                mastery_score REAL NOT NULL DEFAULT 0.15,
                attempts INTEGER NOT NULL DEFAULT 0,
                correct_count INTEGER NOT NULL DEFAULT 0,
                streak INTEGER NOT NULL DEFAULT 0,
                easy_attempts INTEGER NOT NULL DEFAULT 0,
                easy_correct INTEGER NOT NULL DEFAULT 0,
                medium_attempts INTEGER NOT NULL DEFAULT 0,
                medium_correct INTEGER NOT NULL DEFAULT 0,
                hard_attempts INTEGER NOT NULL DEFAULT 0,
                hard_correct INTEGER NOT NULL DEFAULT 0,
                current_difficulty TEXT NOT NULL DEFAULT 'mudah',
                avg_f1 REAL NOT NULL DEFAULT 0.0,
                avg_response_ms REAL NOT NULL DEFAULT 0.0,
                last_studied_at TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (user_id, topic),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS user_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                file_kind TEXT NOT NULL,
                topic_label TEXT NOT NULL,
                char_count INTEGER NOT NULL,
                extracted_preview TEXT NOT NULL,
                total_concepts INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS document_concepts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                session_id INTEGER NOT NULL,
                concept_label TEXT NOT NULL,
                topic_label TEXT NOT NULL,
                source_sentence TEXT NOT NULL,
                context_window TEXT NOT NULL,
                target_answer TEXT NOT NULL,
                variants_json TEXT NOT NULL,
                wh_type TEXT NOT NULL DEFAULT 'Apa',
                bloom_level TEXT NOT NULL DEFAULT 'C1-Mengingat',
                base_difficulty TEXT NOT NULL DEFAULT 'mudah',
                current_difficulty TEXT NOT NULL DEFAULT 'mudah',
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                wrong_count INTEGER NOT NULL DEFAULT 0,
                correct_count INTEGER NOT NULL DEFAULT 0,
                last_variant_idx INTEGER NOT NULL DEFAULT -1,
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (document_id) REFERENCES user_documents(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS remedial_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_id INTEGER NOT NULL,
                question_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                topic_label TEXT NOT NULL,
                original_question TEXT NOT NULL,
                answer TEXT NOT NULL,
                all_answers_json TEXT NOT NULL,
                distractors_json TEXT NOT NULL,
                context TEXT NOT NULL,
                ans_sentence TEXT NOT NULL,
                wh_type TEXT NOT NULL DEFAULT 'Apa',
                bloom_level TEXT NOT NULL DEFAULT 'C1-Mengingat',
                current_difficulty TEXT NOT NULL DEFAULT 'mudah',
                wrong_count INTEGER NOT NULL DEFAULT 1,
                retry_count INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'active',
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(user_id, session_id, question_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS quiz_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_id INTEGER NOT NULL,
                source_type TEXT NOT NULL,
                source_ref TEXT NOT NULL,
                topic_label TEXT NOT NULL,
                difficulty TEXT NOT NULL DEFAULT 'mudah',
                total_questions INTEGER NOT NULL DEFAULT 10,
                current_index INTEGER NOT NULL DEFAULT 0,
                correct_count INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'active',
                score_100 INTEGER NOT NULL DEFAULT 0,
                questions_json TEXT NOT NULL,
                answers_json TEXT NOT NULL DEFAULT '[]',
                round_number INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                finished_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_user ON chat_sessions(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id ASC);
            CREATE INDEX IF NOT EXISTS idx_attempts_user ON quiz_attempts(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_attempts_session ON quiz_attempts(session_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_user_docs_session ON user_documents(session_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_doc_concepts_session ON document_concepts(session_id, status, id ASC);
            CREATE INDEX IF NOT EXISTS idx_remedial_session ON remedial_queue(user_id, session_id, status);
            CREATE INDEX IF NOT EXISTS idx_quiz_runs_session ON quiz_runs(session_id, id DESC);
            """
        )
        conn.commit()
        # Safe schema migration for full_text column on user_documents
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(user_documents)").fetchall()]
        if "full_text" not in cols:
            conn.execute("ALTER TABLE user_documents ADD COLUMN full_text TEXT NOT NULL DEFAULT ''")
            conn.commit()
    finally:
        conn.close()


# --- User operations ---
def create_user(name: str, email: str, password_hash: str, avatar_color: str = "#7253FF") -> dict[str, Any]:
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, avatar_color) VALUES (?, ?, ?, ?)",
            (name.strip(), email.strip().lower(), password_hash, avatar_color),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, name, email, avatar_color, created_at FROM users WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def get_user_by_email(email: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, name, email, password_hash, avatar_color, created_at FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, name, email, avatar_color, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# --- Chat session operations ---
def create_session(
    user_id: int,
    title: str = "Sesi Belajar Baru",
    topic: str | None = None,
    mode: str = "adaptive",
    difficulty: str = "mudah",
) -> dict[str, Any]:
    conn = get_conn()
    try:
        cur = conn.execute(
            """INSERT INTO chat_sessions (user_id, title, topic, mode, current_difficulty)
               VALUES (?, ?, ?, ?, ?)""",
            (user_id, title[:120], topic, mode, difficulty),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)
    finally:
        conn.close()


def list_sessions(user_id: int) -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT s.*,
                   (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count,
                   (SELECT COUNT(*) FROM quiz_attempts a WHERE a.session_id = s.id) AS attempt_count,
                   (SELECT SUM(a.is_correct) FROM quiz_attempts a WHERE a.session_id = s.id) AS correct_count
            FROM chat_sessions s
            WHERE s.user_id = ?
            ORDER BY s.updated_at DESC, s.id DESC
            """,
            (user_id,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["correct_count"] = d["correct_count"] or 0
            out.append(d)
        return out
    finally:
        conn.close()


def get_session(session_id: int, user_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM chat_sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_session(
    session_id: int,
    user_id: int,
    title: str | None = None,
    topic: str | None = None,
    current_difficulty: str | None = None,
) -> None:
    conn = get_conn()
    try:
        fields = ["updated_at = datetime('now')"]
        params: list[Any] = []
        if title is not None:
            fields.append("title = ?")
            params.append(title[:120])
        if topic is not None:
            fields.append("topic = ?")
            params.append(topic)
        if current_difficulty is not None:
            fields.append("current_difficulty = ?")
            params.append(current_difficulty)
        params.extend([session_id, user_id])
        conn.execute(
            f"UPDATE chat_sessions SET {', '.join(fields)} WHERE id = ? AND user_id = ?",
            params,
        )
        conn.commit()
    finally:
        conn.close()


def delete_session(session_id: int, user_id: int) -> bool:
    conn = get_conn()
    try:
        cur = conn.execute(
            "DELETE FROM chat_sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def add_message(
    session_id: int,
    role: str,
    content: str,
    msg_type: str = "text",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    conn = get_conn()
    try:
        meta_str = json.dumps(metadata, ensure_ascii=False) if metadata is not None else None
        cur = conn.execute(
            "INSERT INTO messages (session_id, role, content, msg_type, metadata_json) VALUES (?, ?, ?, ?, ?)",
            (session_id, role, content, msg_type, meta_str),
        )
        conn.execute(
            "UPDATE chat_sessions SET updated_at = datetime('now') WHERE id = ?",
            (session_id,),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _format_message(row)
    finally:
        conn.close()


def get_messages(session_id: int) -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
        return [_format_message(r) for r in rows]
    finally:
        conn.close()


def _format_message(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    raw_meta = d.pop("metadata_json", None)
    d["metadata"] = json.loads(raw_meta) if raw_meta else None
    return d


# --- Personalization Matrix & Attempt operations ---
def get_matrix_row(user_id: int, topic: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM personalization_matrix WHERE user_id = ? AND topic = ?",
            (user_id, topic),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def upsert_matrix_row(user_id: int, topic: str, data: dict[str, Any]) -> None:
    conn = get_conn()
    try:
        conn.execute(
            """
            INSERT INTO personalization_matrix (
                user_id, topic, ability_theta, mastery_score, attempts, correct_count,
                streak, easy_attempts, easy_correct, medium_attempts, medium_correct,
                hard_attempts, hard_correct, current_difficulty, avg_f1, avg_response_ms, last_studied_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(user_id, topic) DO UPDATE SET
                ability_theta = excluded.ability_theta,
                mastery_score = excluded.mastery_score,
                attempts = excluded.attempts,
                correct_count = excluded.correct_count,
                streak = excluded.streak,
                easy_attempts = excluded.easy_attempts,
                easy_correct = excluded.easy_correct,
                medium_attempts = excluded.medium_attempts,
                medium_correct = excluded.medium_correct,
                hard_attempts = excluded.hard_attempts,
                hard_correct = excluded.hard_correct,
                current_difficulty = excluded.current_difficulty,
                avg_f1 = excluded.avg_f1,
                avg_response_ms = excluded.avg_response_ms,
                last_studied_at = datetime('now')
            """,
            (
                user_id,
                topic,
                data["ability_theta"],
                data["mastery_score"],
                data["attempts"],
                data["correct_count"],
                data["streak"],
                data["easy_attempts"],
                data["easy_correct"],
                data["medium_attempts"],
                data["medium_correct"],
                data["hard_attempts"],
                data["hard_correct"],
                data["current_difficulty"],
                data["avg_f1"],
                data["avg_response_ms"],
            ),
        )
        conn.commit()
    finally:
        conn.close()


def record_attempt(payload: dict[str, Any]) -> int:
    conn = get_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO quiz_attempts (
                user_id, session_id, question_id, topic, question_text, difficulty,
                bloom_level, wh_type, user_answer, correct_answer, is_correct,
                exact_match, token_f1, semantic_sim, score_combined,
                response_time_ms, hint_used, theta_after, next_difficulty
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["user_id"],
                payload.get("session_id"),
                payload["question_id"],
                payload["topic"],
                payload["question_text"],
                payload["difficulty"],
                payload.get("bloom_level", "C1-Mengingat"),
                payload.get("wh_type", "Apa"),
                payload["user_answer"],
                payload["correct_answer"],
                1 if payload["is_correct"] else 0,
                payload["exact_match"],
                payload["token_f1"],
                payload["semantic_sim"],
                payload["score_combined"],
                payload.get("response_time_ms", 0),
                1 if payload.get("hint_used") else 0,
                payload["theta_after"],
                payload["next_difficulty"],
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def get_answered_question_ids(user_id: int, topic: str | None = None) -> set[str]:
    conn = get_conn()
    try:
        if topic:
            rows = conn.execute(
                "SELECT DISTINCT question_id FROM quiz_attempts WHERE user_id = ? AND topic = ?",
                (user_id, topic),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT DISTINCT question_id FROM quiz_attempts WHERE user_id = ?",
                (user_id,),
            ).fetchall()
        return {r["question_id"] for r in rows}
    finally:
        conn.close()


def get_user_progress(user_id: int) -> dict[str, Any]:
    conn = get_conn()
    try:
        matrix_rows = conn.execute(
            """
            SELECT * FROM personalization_matrix
            WHERE user_id = ?
            ORDER BY last_studied_at DESC, mastery_score DESC
            """,
            (user_id,),
        ).fetchall()

        matrix = []
        total_attempts = 0
        total_correct = 0
        theta_sum = 0.0
        for r in matrix_rows:
            d = dict(r)
            total_attempts += d["attempts"]
            total_correct += d["correct_count"]
            theta_sum += d["ability_theta"]
            d["accuracy"] = round(d["correct_count"] / max(1, d["attempts"]), 4)
            d["easy_accuracy"] = (
                round(d["easy_correct"] / d["easy_attempts"], 4) if d["easy_attempts"] else None
            )
            d["medium_accuracy"] = (
                round(d["medium_correct"] / d["medium_attempts"], 4) if d["medium_attempts"] else None
            )
            d["hard_accuracy"] = (
                round(d["hard_correct"] / d["hard_attempts"], 4) if d["hard_attempts"] else None
            )
            d["status_label"] = classify_mastery_label(d["mastery_score"], d["attempts"])
            d["mascot"] = LEVEL_MASCOT.get(d["current_difficulty"], LEVEL_MASCOT["mudah"])
            matrix.append(d)

        recent_attempts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, session_id, topic, question_text, difficulty, bloom_level,
                       wh_type, user_answer, correct_answer, is_correct, token_f1,
                       score_combined, theta_after, next_difficulty, created_at
                FROM quiz_attempts
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT 30
                """,
                (user_id,),
            ).fetchall()
        ]

        # Chronological trend curve for charts
        trend = list(reversed(recent_attempts))
        for idx, item in enumerate(trend, start=1):
            item["step"] = idx

        # Distribution by WH-type and difficulty
        diff_dist = [
            dict(r)
            for r in conn.execute(
                """
                SELECT difficulty, COUNT(*) AS total, SUM(is_correct) AS correct
                FROM quiz_attempts WHERE user_id = ? GROUP BY difficulty
                """,
                (user_id,),
            ).fetchall()
        ]
        bloom_dist = [
            dict(r)
            for r in conn.execute(
                """
                SELECT bloom_level, COUNT(*) AS total, SUM(is_correct) AS correct
                FROM quiz_attempts WHERE user_id = ? GROUP BY bloom_level
                """,
                (user_id,),
            ).fetchall()
        ]
        wh_dist = [
            dict(r)
            for r in conn.execute(
                """
                SELECT wh_type, COUNT(*) AS total, SUM(is_correct) AS correct
                FROM quiz_attempts WHERE user_id = ? GROUP BY wh_type
                """,
                (user_id,),
            ).fetchall()
        ]

        sessions_count = conn.execute(
            "SELECT COUNT(*) AS c FROM chat_sessions WHERE user_id = ?",
            (user_id,),
        ).fetchone()["c"]

        avg_theta = round(theta_sum / len(matrix), 3) if matrix else 0.0
        overall_accuracy = round(total_correct / total_attempts, 4) if total_attempts else 0.0

        # Weakest and strongest topics for smart recommendations
        weakest = sorted(
            [m for m in matrix if m["attempts"] >= 1],
            key=lambda x: (x["mastery_score"], x["accuracy"]),
        )[:3]
        strongest = sorted(
            [m for m in matrix if m["attempts"] >= 1],
            key=lambda x: (x["mastery_score"], x["accuracy"]),
            reverse=True,
        )[:3]

        return {
            "summary": {
                "topics_studied": len(matrix),
                "total_attempts": total_attempts,
                "total_correct": total_correct,
                "overall_accuracy": overall_accuracy,
                "avg_theta": avg_theta,
                "sessions_count": sessions_count,
                "mastered_topics": sum(1 for m in matrix if m["mastery_score"] >= 0.75),
                "current_level_label": (
                    "Mahir" if avg_theta >= 0.7 else ("Berkembang" if avg_theta >= -0.15 else "Pemula")
                ),
            },
            "personalization_matrix": matrix,
            "trend": trend,
            "difficulty_breakdown": diff_dist,
            "bloom_breakdown": bloom_dist,
            "wh_breakdown": wh_dist,
            "recent_attempts": recent_attempts[:15],
            "recommendations": {
                "review_topics": [w["topic"] for w in weakest],
                "strong_topics": [s["topic"] for s in strongest],
            },
        }
    finally:
        conn.close()


# --- Uploaded Document & Concept Mastery Queue operations ---
def create_user_document_with_concepts(
    user_id: int,
    session_id: int,
    filename: str,
    file_kind: str,
    topic_label: str,
    full_text: str,
    concepts: list[dict[str, Any]],
) -> dict[str, Any]:
    conn = get_conn()
    try:
        preview = full_text[:450] + ("..." if len(full_text) > 450 else "")
        cur = conn.execute(
            """INSERT INTO user_documents (user_id, session_id, filename, file_kind, topic_label, char_count, extracted_preview, full_text, total_concepts)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, session_id, filename, file_kind, topic_label, len(full_text), preview, full_text[:60000], len(concepts)),
        )
        doc_id = int(cur.lastrowid)
        for c in concepts:
            conn.execute(
                """INSERT INTO document_concepts (
                    document_id, user_id, session_id, concept_label, topic_label,
                    source_sentence, context_window, target_answer, variants_json,
                    wh_type, bloom_level, base_difficulty, current_difficulty, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
                (
                    doc_id, user_id, session_id, c["concept_label"], c["topic_label"],
                    c["source_sentence"], c["context_window"], c["target_answer"],
                    json.dumps(c["variants"], ensure_ascii=False),
                    c["wh_type"], c["bloom_level"], c["base_difficulty"], c["base_difficulty"],
                ),
            )
        conn.commit()
        return get_session_document_status(session_id, user_id) or {}
    finally:
        conn.close()


def get_session_document_status(session_id: int, user_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        doc = conn.execute(
            "SELECT * FROM user_documents WHERE session_id = ? AND user_id = ? ORDER BY id DESC LIMIT 1",
            (session_id, user_id),
        ).fetchone()
        if not doc:
            return None
        d = dict(doc)
        rows = conn.execute(
            """SELECT id, concept_label, status, attempts, wrong_count, correct_count, current_difficulty
               FROM document_concepts WHERE document_id = ? ORDER BY id ASC""",
            (d["id"],),
        ).fetchall()
        concepts = [dict(r) for r in rows]
        mastered = sum(1 for c in concepts if c["status"] == "mastered")
        remedial = sum(1 for c in concepts if c["status"] == "remedial")
        pending = sum(1 for c in concepts if c["status"] == "pending")
        d["concepts"] = concepts
        d["mastered_count"] = mastered
        d["remedial_count"] = remedial
        d["pending_count"] = pending
        d["mastery_pct"] = round((mastered / max(1, len(concepts))) * 100)
        return d
    finally:
        conn.close()


def pick_next_document_concept(session_id: int, user_id: int, prefer_remedial: bool = True) -> dict[str, Any] | None:
    """
    Always prioritize REMEDIAL concepts (wrong previously) so the user MUST master
    missed concepts with varied paraphrased questions before moving on!
    """
    conn = get_conn()
    try:
        doc = conn.execute(
            "SELECT id FROM user_documents WHERE session_id = ? AND user_id = ? ORDER BY id DESC LIMIT 1",
            (session_id, user_id),
        ).fetchone()
        if not doc:
            return None
        doc_id = doc["id"]
        row = None
        if prefer_remedial:
            row = conn.execute(
                """SELECT * FROM document_concepts
                   WHERE document_id = ? AND status = 'remedial'
                   ORDER BY wrong_count DESC, updated_at ASC LIMIT 1""",
                (doc_id,),
            ).fetchone()
        if not row:
            row = conn.execute(
                """SELECT * FROM document_concepts
                   WHERE document_id = ? AND status = 'pending'
                   ORDER BY id ASC LIMIT 1""",
                (doc_id,),
            ).fetchone()
        if not row:
            row = conn.execute(
                """SELECT * FROM document_concepts
                   WHERE document_id = ? AND status = 'remedial'
                   ORDER BY updated_at ASC LIMIT 1""",
                (doc_id,),
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["variants"] = json.loads(d.pop("variants_json") or "[]")
        return d
    finally:
        conn.close()


def mark_concept_variant_served(concept_id: int, variant_idx: int) -> None:
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE document_concepts SET last_variant_idx = ?, updated_at = datetime('now') WHERE id = ?",
            (variant_idx, concept_id),
        )
        conn.commit()
    finally:
        conn.close()


def update_document_concept_result(
    concept_id: int,
    is_correct: bool,
    new_difficulty: str,
) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM document_concepts WHERE id = ?", (concept_id,)).fetchone()
        if not row:
            return None
        attempts = int(row["attempts"]) + 1
        wrong_count = int(row["wrong_count"]) + (0 if is_correct else 1)
        correct_count = int(row["correct_count"]) + (1 if is_correct else 0)
        status = "mastered" if is_correct else "remedial"
        conn.execute(
            """UPDATE document_concepts
               SET attempts = ?, wrong_count = ?, correct_count = ?,
                   status = ?, current_difficulty = ?, updated_at = datetime('now')
               WHERE id = ?""",
            (attempts, wrong_count, correct_count, status, new_difficulty, concept_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM document_concepts WHERE id = ?", (concept_id,)).fetchone()
        return dict(updated) if updated else None
    finally:
        conn.close()


# --- SQuAD Bank Remedial Queue (same topic, paraphrased fresh wording on wrong!) ---
def upsert_remedial_item(payload: dict[str, Any]) -> None:
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO remedial_queue (
                user_id, session_id, question_id, topic, topic_label,
                original_question, answer, all_answers_json, distractors_json,
                context, ans_sentence, wh_type, bloom_level, current_difficulty,
                wrong_count, retry_count, status, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 'active', datetime('now'))
            ON CONFLICT(user_id, session_id, question_id) DO UPDATE SET
                wrong_count = remedial_queue.wrong_count + 1,
                current_difficulty = excluded.current_difficulty,
                status = 'active',
                updated_at = datetime('now')""",
            (
                payload["user_id"], payload["session_id"], payload["question_id"],
                payload["topic"], payload["topic_label"], payload["original_question"],
                payload["answer"], json.dumps(payload["all_answers"], ensure_ascii=False),
                json.dumps(payload["distractors"], ensure_ascii=False),
                payload["context"], payload["ans_sentence"], payload["wh_type"],
                payload["bloom_level"], payload["current_difficulty"],
            ),
        )
        conn.commit()
    finally:
        conn.close()


def resolve_remedial_item(user_id: int, session_id: int, question_id: str) -> None:
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE remedial_queue SET status = 'mastered', updated_at = datetime('now') WHERE user_id = ? AND session_id = ? AND question_id = ?",
            (user_id, session_id, question_id),
        )
        conn.commit()
    finally:
        conn.close()


def pop_active_remedial_item(user_id: int, session_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            """SELECT * FROM remedial_queue
               WHERE user_id = ? AND session_id = ? AND status = 'active'
               ORDER BY wrong_count DESC, updated_at ASC LIMIT 1""",
            (user_id, session_id),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["all_answers"] = json.loads(d.pop("all_answers_json") or "[]")
        d["distractors"] = json.loads(d.pop("distractors_json") or "[]")
        conn.execute(
            "UPDATE remedial_queue SET retry_count = retry_count + 1, updated_at = datetime('now') WHERE id = ?",
            (d["id"],),
        )
        conn.commit()
        return d
    finally:
        conn.close()


def count_active_remedial(user_id: int, session_id: int) -> int:
    conn = get_conn()
    try:
        return int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM remedial_queue WHERE user_id = ? AND session_id = ? AND status = 'active'",
                (user_id, session_id),
            ).fetchone()["c"]
        )
    finally:
        conn.close()


# --- Quizizz-style 10-Question Quiz Runs ---
def create_quiz_run(
    user_id: int,
    session_id: int,
    source_type: str,
    source_ref: str,
    topic_label: str,
    difficulty: str,
    questions: list[dict[str, Any]],
    round_number: int = 1,
) -> dict[str, Any]:
    conn = get_conn()
    try:
        cur = conn.execute(
            """INSERT INTO quiz_runs (
                user_id, session_id, source_type, source_ref, topic_label, difficulty,
                total_questions, current_index, correct_count, status, score_100,
                questions_json, answers_json, round_number
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, 'active', 0, ?, '[]', ?)""",
            (
                user_id, session_id, source_type, source_ref, topic_label, difficulty,
                len(questions), json.dumps(questions, ensure_ascii=False), round_number,
            ),
        )
        conn.commit()
        return get_quiz_run(int(cur.lastrowid), user_id) or {}
    finally:
        conn.close()


def get_quiz_run(run_id: int, user_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM quiz_runs WHERE id = ? AND user_id = ?",
            (run_id, user_id),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["questions"] = json.loads(d.pop("questions_json") or "[]")
        d["answers"] = json.loads(d.pop("answers_json") or "[]")
        return d
    finally:
        conn.close()


def get_active_quiz_run_for_session(session_id: int, user_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM quiz_runs WHERE session_id = ? AND user_id = ? ORDER BY id DESC LIMIT 1",
            (session_id, user_id),
        ).fetchone()
        if not row:
            return None
        return get_quiz_run(int(row["id"]), user_id)
    finally:
        conn.close()


def list_quiz_runs_for_session(session_id: int, user_id: int) -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT id FROM quiz_runs WHERE session_id = ? AND user_id = ? ORDER BY id ASC",
            (session_id, user_id),
        ).fetchall()
    finally:
        conn.close()
    out: list[dict[str, Any]] = []
    for r in rows:
        item = get_quiz_run(int(r["id"]), user_id)
        if item:
            out.append(item)
    return out


def update_quiz_run_state(
    run_id: int,
    user_id: int,
    current_index: int,
    correct_count: int,
    status: str,
    score_100: int,
    answers: list[dict[str, Any]],
) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        finished_sql = ", finished_at = datetime('now')" if status == "finished" else ""
        conn.execute(
            f"""UPDATE quiz_runs
                SET current_index = ?, correct_count = ?, status = ?,
                    score_100 = ?, answers_json = ? {finished_sql}
                WHERE id = ? AND user_id = ?""",
            (
                current_index, correct_count, status, score_100,
                json.dumps(answers, ensure_ascii=False), run_id, user_id,
            ),
        )
        conn.commit()
        return get_quiz_run(run_id, user_id)
    finally:
        conn.close()


def get_document_concepts_list(session_id: int, user_id: int) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    conn = get_conn()
    try:
        doc = conn.execute(
            "SELECT * FROM user_documents WHERE session_id = ? AND user_id = ? ORDER BY id DESC LIMIT 1",
            (session_id, user_id),
        ).fetchone()
        if not doc:
            return None, []
        rows = conn.execute(
            "SELECT * FROM document_concepts WHERE document_id = ? ORDER BY id ASC",
            (doc["id"],),
        ).fetchall()
        concepts = []
        for r in rows:
            d = dict(r)
            d["variants"] = json.loads(d.pop("variants_json") or "[]")
            concepts.append(d)
        return dict(doc), concepts
    finally:
        conn.close()

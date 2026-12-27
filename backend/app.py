"""
Noet Adaptive NLP Chatbot Backend (Starlette ASGI).
Serves:
  - Auth: /api/auth/register, /api/auth/login, /api/auth/me
  - Topics & Model Metrics: /api/topics, /api/model-metrics, /api/docs/{name}
  - Chat, File Upload & Quiz Runs: /api/sessions, /api/sessions/{id}/chat,
                                   /api/sessions/{id}/upload, /api/quiz-run/*
  - Personalization Matrix & Progress: /api/progress
  - Plots: /plots/{filename}
  - Static built React frontend (fallback SPA index.html)
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from backend import db
from backend.auth import create_token, hash_password, verify_password, verify_token
from ml.concept_qg import (
    build_mcq_deck_from_concepts,
    build_paraphrased_squad_variant,
    escalate_difficulty,
    extract_concepts_from_text,
)
from ml.doc_extractor import extract_text_from_file
from ml.llm_qg import (
    chat_with_guardrail,
    detect_material_language,
    explain_quiz_item,
    generate_mcq_with_llm,
)
from ml.nlp_engine import NoetNLPEngine
from ml.personalization import LEVEL_MASCOT, recommended_difficulty, update_matrix_state

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB

ROOT = Path(__file__).resolve().parent.parent
PLOTS_DIR = ROOT / "models" / "plots"
DOCS_DIR = ROOT / "docs"
FRONTEND_DIST = ROOT / "frontend" / "dist"

AVATAR_PALETTE = ["#7253FF", "#F96320", "#2563EB", "#10B981", "#EC4899", "#F59E0B"]

engine = NoetNLPEngine()
db.init_db()


def _err(msg: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=status)


def _get_current_user(request: Request) -> dict[str, Any] | None:
    auth_hdr = request.headers.get("Authorization", "")
    if not auth_hdr.startswith("Bearer "):
        return None
    token = auth_hdr[7:].strip()
    payload = verify_token(token)
    if not payload:
        return None
    return db.get_user_by_id(int(payload["sub"]))


async def _json_body(request: Request) -> dict[str, Any]:
    try:
        data = await request.json()
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


# --- Health & Metadata ---
async def health(request: Request) -> JSONResponse:
    if not engine.ready:
        engine.load()
    return JSONResponse({
        "status": "ok",
        "agent": "Noet Adaptive NLP Agent",
        "model_ready": engine.ready,
        "bank_questions": engine.metrics.get("bank", {}).get("bank_questions", 0),
        "bank_topics": engine.metrics.get("bank", {}).get("bank_topics", 0),
    })


async def model_metrics(request: Request) -> JSONResponse:
    if not engine.metrics:
        engine.load()
    if not engine.metrics:
        return _err("Model metrics belum tersedia. Jalankan training terlebih dahulu.", 404)
    return JSONResponse(engine.metrics)


async def get_doc(request: Request) -> JSONResponse:
    name = request.path_params["name"]
    allowed = {
        "prd": "PRD.md",
        "architecture": "SYSTEM_ARCHITECTURE.md",
        "mascot": "MASCOT_BRAND_GUIDE.md",
        "training": "MODEL_TRAINING_REPORT.md",
    }
    if name not in allowed:
        return _err("Dokumen tidak ditemukan", 404)
    path = DOCS_DIR / allowed[name]
    if not path.exists():
        return _err(f"File {allowed[name]} belum tersedia", 404)
    return JSONResponse({"name": name, "filename": allowed[name], "content": path.read_text(encoding="utf-8")})


# --- Auth ---
async def register(request: Request) -> JSONResponse:
    body = await _json_body(request)
    name = str(body.get("name", "")).strip()
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    if len(name) < 2:
        return _err("Nama lengkap minimal 2 karakter.")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return _err("Format email tidak valid.")
    if len(password) < 6:
        return _err("Password minimal 6 karakter.")
    if db.get_user_by_email(email):
        return _err("Email sudah terdaftar. Silakan masuk.", 409)

    color = AVATAR_PALETTE[hash(email) % len(AVATAR_PALETTE)]
    user = db.create_user(name=name, email=email, password_hash=hash_password(password), avatar_color=color)
    token = create_token(user["id"], user["email"], user["name"])

    # Create a short, natural welcome session for new users
    first_name = user["name"].split()[0]
    sess = db.create_session(user["id"], title="Obrolan Baru", topic=None, mode="adaptive", difficulty="mudah")
    db.add_message(
        sess["id"],
        role="assistant",
        content=f"Hai {first_name}! Mau belajar apa hari ini? Kirim catatanmu atau pilih topik di bawah ya.",
        msg_type="welcome",
        metadata={"mascot": LEVEL_MASCOT["mudah"], "suggested_topics": ["Oxygen", "Steam_engine", "Normans", "Solar_energy", "Classical_music"]},
    )
    return JSONResponse({"token": token, "user": user}, status_code=201)


async def login(request: Request) -> JSONResponse:
    body = await _json_body(request)
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    user_row = db.get_user_by_email(email)
    if not user_row or not verify_password(password, user_row["password_hash"]):
        return _err("Email atau password salah.", 401)
    token = create_token(user_row["id"], user_row["email"], user_row["name"])
    user = {k: user_row[k] for k in ("id", "name", "email", "avatar_color", "created_at")}
    return JSONResponse({"token": token, "user": user})


async def me(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Belum login.", 401)
    return JSONResponse({"user": user})


# --- Topics ---
async def list_topics(request: Request) -> JSONResponse:
    if not engine.ready:
        engine.load()
    q = request.query_params.get("q", "")
    limit = min(150, max(1, int(request.query_params.get("limit", "48"))))
    topics = engine.list_topics(search=q, limit=limit)
    return JSONResponse({"topics": topics, "total_returned": len(topics)})


# --- Sessions & History ---
async def sessions_list(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    return JSONResponse({"sessions": db.list_sessions(user["id"])})


async def sessions_create(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    body = await _json_body(request)
    title = str(body.get("title", "Sesi Belajar Baru")).strip() or "Sesi Belajar Baru"
    topic = body.get("topic")
    mode = str(body.get("mode", "adaptive"))
    diff = "mudah"
    if topic:
        mrow = db.get_matrix_row(user["id"], topic)
        if mrow:
            diff = mrow["current_difficulty"]
        info = engine.get_topic_info(topic)
        if info and title == "Sesi Belajar Baru":
            title = f"Belajar {info['topic_label']}"
    sess = db.create_session(user["id"], title=title, topic=topic, mode=mode, difficulty=diff)
    if topic:
        info = engine.get_topic_info(topic)
        label = info["topic_label"] if info else topic
        db.add_message(
            sess["id"],
            role="assistant",
            content=(
                f"Siap! Kita mulai sesi belajar **{label}** di level **{diff.title()}** "
                f"sesuai Personalization Matrix kamu. Klik tombol atau ketik *\"lanjut\"* untuk soal pertama!"
            ),
            msg_type="text",
            metadata={"mascot": LEVEL_MASCOT.get(diff, LEVEL_MASCOT["mudah"])},
        )
    return JSONResponse({"session": sess}, status_code=201)


async def session_detail(request: Request) -> JSONResponse:
    """Return session detail with sanitized messages, document status, and quiz runs."""
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    sid = int(request.path_params["id"])
    sess = db.get_session(sid, user["id"])
    if not sess:
        return _err("Sesi tidak ditemukan.", 404)
    msgs = [_sanitize_message_for_client(m) for m in db.get_messages(sid)]
    matrix_row = db.get_matrix_row(user["id"], sess["topic"]) if sess.get("topic") else None
    runs = [r for r in (_sanitize_quiz_run(r) for r in db.list_quiz_runs_for_session(sid, user["id"])) if r]
    return JSONResponse({
        "session": sess,
        "messages": msgs,
        "topic_matrix": matrix_row,
        "document_status": db.get_session_document_status(sid, user["id"]),
        "active_remedial_count": db.count_active_remedial(user["id"], sid),
        "quiz_runs": runs,
        "active_quiz_run": runs[-1] if runs else None,
    })


async def session_delete(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    sid = int(request.path_params["id"])
    ok = db.delete_session(sid, user["id"])
    if not ok:
        return _err("Sesi tidak ditemukan.", 404)
    return JSONResponse({"deleted": True})


# --- Helper: generate & persist a question message inside a session ---
def _issue_question(
    user_id: int,
    sess: dict[str, Any],
    topic: str,
    requested_difficulty: str | None = None,
    question_format: str = "mcq",
) -> dict[str, Any] | None:
    mrow = db.get_matrix_row(user_id, topic)
    if requested_difficulty in ("mudah", "sedang", "sulit"):
        target_diff = requested_difficulty
    elif mrow:
        target_diff = recommended_difficulty(
            theta=float(mrow["ability_theta"]),
            streak=int(mrow["streak"]),
            attempts=int(mrow["attempts"]),
        )
    else:
        target_diff = "mudah"

    excluded = db.get_answered_question_ids(user_id, topic)
    q_data = engine.pick_adaptive_question(
        topic=topic,
        target_difficulty=target_diff,
        excluded_ids=excluded,
        question_format=question_format,
    )
    if not q_data:
        return None

    # Save assistant quiz message (strip raw answer from initial client-facing quiz card metadata? Keep id & hint, evaluate server-side!)
    msg_meta = {
        "quiz": {
            "question_id": q_data["question_id"],
            "topic": q_data["topic"],
            "topic_label": q_data["topic_label"],
            "question": q_data["question"],
            "options": q_data["options"],
            "format": q_data["format"],
            "context": q_data["context"],
            "difficulty": q_data["difficulty"],
            "confidence": q_data["confidence"],
            "wh_type": q_data["wh_type"],
            "bloom_level": q_data["bloom_level"],
            "hint": q_data["hint"],
            "source": q_data["source"],
            "answer_hidden": q_data["answer"],
            "all_answers": q_data["all_answers"],
            "ans_sentence": q_data["ans_sentence"],
            "status": "pending",
        },
        "mascot": q_data["mascot"],
        "target_difficulty": target_diff,
    }
    intro = (
        f"Ini soal adaptif level **{q_data['difficulty'].title()}** "
        f"({q_data['bloom_level']} · {q_data['wh_type']}) tentang **{q_data['topic_label']}**:"
    )
    saved_msg = db.add_message(sess["id"], role="assistant", content=intro, msg_type="quiz", metadata=msg_meta)
    db.update_session(sess["id"], user_id, topic=topic, current_difficulty=q_data["difficulty"])

    # Return safe copy without exposing gold answer to unanswered state
    return _sanitize_message_for_client(saved_msg)


def _first_name(user: dict[str, Any] | None) -> str:
    raw = str((user or {}).get("name", "")).strip()
    return raw.split()[0] if raw else ""


def _parse_requested_count(text: str | None) -> int | None:
    """Detect user-requested question count (e.g., '2 soal', '5 soal', 'bikin 12 pertanyaan', '7 questions')."""
    if not text:
        return None
    low = text.lower()
    m = re.search(r"\b(\d{1,2})\s*(?:soal|pertanyaan|kuis|quiz|item|mcq|questions?|items?|butir|buah)\b", low)
    if not m:
        m = re.search(r"\b(?:buat|buatkan|bikin|bikinin|kasih|minta|generate|ubah jadi|ganti jadi|jadi|jumlah|sebanyak)\s+(\d{1,2})\b", low)
    if m:
        n = int(m.group(1))
        return max(1, min(20, n))
    return None


def _estimate_question_count(material_text: str | None, fallback: int = 8) -> int:
    """Estimate a balanced number of questions based on material length."""
    if not material_text:
        return fallback
    n = len(material_text.strip())
    if n < 700:
        return 5
    if n < 2200:
        return 8
    if n < 6000:
        return 10
    return 12


def _natural_greeting(first_name: str) -> str:
    who = f" {first_name}" if first_name else ""
    options = [
        f"Hai{who}! Mau belajar apa hari ini?",
        f"Halo{who}! Ada materi atau catatan yang mau dibikin latihan?",
        f"Hai{who}, siap belajar santai? Kirim catatan atau pilih topik ya.",
        f"Halo{who}! Hari ini mau bahas materi apa?",
    ]
    return random.choice(options)


def _sanitize_quiz_run(run: dict[str, Any] | None) -> dict[str, Any] | None:
    if not run:
        return None
    out = dict(run)
    answered_count = len(out.get("answers") or [])
    safe_qs = []
    for idx, q in enumerate(out.get("questions") or []):
        qc = dict(q)
        if out.get("status") != "finished" and idx >= answered_count:
            qc.pop("correct_answer", None)
            qc.pop("all_answers", None)
        safe_qs.append(qc)
    out["questions"] = safe_qs
    return out


def _start_squad_quiz_run(
    user_id: int,
    session_id: int,
    topic: str,
    topic_label: str,
    difficulty: str,
    round_number: int = 1,
    count: int = 10,
) -> dict[str, Any] | None:
    deck = engine.pick_mcq_deck(topic=topic, target_difficulty=difficulty, count=count, round_number=round_number)
    if not deck:
        return None
    run = db.create_quiz_run(
        user_id=user_id,
        session_id=session_id,
        source_type="squad",
        source_ref=topic,
        topic_label=topic_label,
        difficulty=difficulty,
        questions=deck,
        round_number=round_number,
    )
    db.update_session(session_id, user_id, title=f"Kuis {topic_label}", topic=topic, current_difficulty=difficulty)
    return _sanitize_quiz_run(run)


def _extract_weak_concepts(run: dict[str, Any] | None) -> list[dict[str, str]]:
    if not run:
        return []
    questions = run.get("questions") or []
    answers = run.get("answers") or []
    weak: list[dict[str, str]] = []
    for ans in answers:
        if ans.get("is_correct"):
            continue
        idx = int(ans.get("index", -1))
        q_meta = questions[idx] if 0 <= idx < len(questions) else {}
        weak.append({
            "concept": str(q_meta.get("concept_label") or run.get("topic_label") or "Konsep"),
            "question": str(ans.get("question") or q_meta.get("question") or ""),
            "selected": str(ans.get("selected") or ""),
            "correct_answer": str(ans.get("correct_answer") or ""),
        })
    return weak


def _summarize_last_quiz(run: dict[str, Any] | None) -> str:
    if not run or run.get("status") != "finished":
        return ""
    score = run.get("score_100", 0)
    correct = run.get("correct_count", 0)
    total = run.get("total_questions", 0)
    weak = _extract_weak_concepts(run)
    lines = [f"Skor terakhir: {score}/100 ({correct}/{total} benar) pada materi {run.get('topic_label', 'Materi')}."]
    if weak:
        missed = ", ".join(f"{w['concept']} (salah di: {w['question'][:70]})" for w in weak[:5])
        lines.append(f"Bagian yang masih keliru: {missed}.")
    return " ".join(lines)


def _start_doc_quiz_run(
    user_id: int,
    session_id: int,
    topic_label: str,
    concepts: list[dict[str, Any]],
    difficulty: str = "sedang",
    round_number: int = 1,
    count: int = 10,
    full_text: str = "",
    avoid_questions: list[str] | None = None,
    weak_concepts: list[dict[str, str]] | None = None,
    language_override: str | None = None,
    custom_instruction: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """
    Create a flexible context-aware MCQ quiz run.
    Uses configured LLM API (Groq / Gemini / Grok / OpenAI) with automatic failover,
    and gracefully falls back to local extractor only if no API key works.
    """
    gen_meta: dict[str, Any] = {"mode": "local", "provider": None, "language": detect_material_language(full_text or topic_label)}
    deck: list[dict[str, Any]] = []
    llm_error: str | None = None

    if full_text and len(full_text.strip()) >= 40:
        try:
            deck, lmeta = generate_mcq_with_llm(
                material_text=full_text,
                topic_hint=topic_label,
                difficulty=difficulty,
                count=count,
                round_number=round_number,
                avoid_questions=avoid_questions,
                weak_concepts=weak_concepts,
                language_override=language_override,
                custom_instruction=custom_instruction,
                nlp_engine=engine,
            )
            topic_label = lmeta.get("topic_title") or topic_label
            gen_meta = {"mode": "llm", **lmeta}
        except RuntimeError as exc:
            llm_error = str(exc)
            if llm_error != "NO_API_KEY":
                gen_meta["llm_error"] = llm_error[:200]
            else:
                gen_meta["needs_api_key"] = True

    if not deck:
        deck = build_mcq_deck_from_concepts(concepts, target_count=count, round_number=round_number)
    if not deck:
        return None, gen_meta

    run = db.create_quiz_run(
        user_id=user_id,
        session_id=session_id,
        source_type="document",
        source_ref=f"DOC:{topic_label}",
        topic_label=topic_label,
        difficulty=difficulty,
        questions=deck,
        round_number=round_number,
    )
    db.update_session(session_id, user_id, title=f"Kuis {topic_label}", topic=f"DOC:{topic_label}", current_difficulty=difficulty)
    return _sanitize_quiz_run(run), gen_meta


def _sanitize_message_for_client(msg: dict[str, Any]) -> dict[str, Any]:
    meta = msg.get("metadata")
    if not meta or "quiz" not in meta:
        return msg
    quiz = dict(meta["quiz"])
    if quiz.get("status") != "answered":
        quiz.pop("answer_hidden", None)
        quiz.pop("all_answers", None)
        quiz.pop("ans_sentence", None)
    new_msg = dict(msg)
    new_msg["metadata"] = {**meta, "quiz": quiz}
    return new_msg


def _issue_document_question(
    user_id: int,
    sess: dict[str, Any],
    question_format: str = "mcq",
) -> dict[str, Any] | None:
    """
    Pick the next concept from the session's uploaded document/notes.
    ALWAYS prioritizes REMEDIAL concepts first, rotating to a BRAND-NEW question variant
    so retries never repeat identical wording and stay 100% strictly on-topic!
    """
    concept = db.pick_next_document_concept(sess["id"], user_id, prefer_remedial=True)
    if not concept:
        return None
    variants = concept.get("variants") or []
    if not variants:
        return None

    last_idx = int(concept.get("last_variant_idx", -1))
    next_idx = (last_idx + 1) % len(variants)
    variant = variants[next_idx]
    db.mark_concept_variant_served(concept["id"], next_idx)

    is_remedial = concept["status"] == "remedial"
    diff = concept["current_difficulty"]
    dists = list(variant.get("distractors") or [])
    options: list[str] = []
    if len(dists) >= 3:
        options = [variant["answer"]] + dists[:3]
        random.shuffle(options)
    actual_format = question_format if (question_format == "essay" or len(options) == 4) else "essay"

    hint = engine.build_hint(variant["answer"], concept["source_sentence"], variant["wh_type"])
    msg_meta = {
        "quiz": {
            "question_id": f"doc_{concept['document_id']}_c{concept['id']}_v{next_idx}",
            "concept_id": concept["id"],
            "document_id": concept["document_id"],
            "topic": f"DOC:{concept['topic_label']}",
            "topic_label": concept["topic_label"],
            "concept_label": concept["concept_label"],
            "question": variant["question"],
            "options": options,
            "format": actual_format,
            "context": concept["context_window"],
            "difficulty": diff,
            "confidence": {diff: 0.9},
            "wh_type": variant["wh_type"],
            "bloom_level": variant["bloom_level"],
            "hint": hint,
            "source": "uploaded_document_qg",
            "is_remedial": is_remedial,
            "wrong_count": int(concept["wrong_count"]),
            "attempt_number": int(concept["attempts"]) + 1,
            "variant_index": next_idx + 1,
            "variant_total": len(variants),
            "variant_style": variant.get("style", "Variasi Soal"),
            "answer_hidden": variant["answer"],
            "all_answers": [variant["answer"]],
            "ans_sentence": concept["source_sentence"],
            "status": "pending",
        },
        "mascot": LEVEL_MASCOT.get(diff, LEVEL_MASCOT["mudah"]),
    }

    if is_remedial:
        intro = (
            f"🔁 **Latihan Ulang Konsep Wajib** — **{concept['concept_label']}** "
            f"(Level **{diff.title()}** · Variasi #{next_idx + 1}: *{variant.get('style', 'Parafrase')}* · "
            f"Tetap di materi **{concept['topic_label']}** sampai benar!):"
        )
    else:
        intro = (
            f"Soal dari dokumen **{concept['topic_label']}** · Konsep **{concept['concept_label']}** "
            f"(Level **{diff.title()}** · {variant['bloom_level']}):"
        )

    saved_msg = db.add_message(sess["id"], role="assistant", content=intro, msg_type="quiz", metadata=msg_meta)
    db.update_session(sess["id"], user_id, topic=f"DOC:{concept['topic_label']}", current_difficulty=diff)
    return _sanitize_message_for_client(saved_msg)


def _issue_remedial_squad_question(
    user_id: int,
    sess: dict[str, Any],
    rem: dict[str, Any],
    question_format: str = "mcq",
) -> dict[str, Any]:
    """Re-ask a missed SQuAD concept using a FRESH paraphrased question at escalated difficulty."""
    retry_num = int(rem["retry_count"]) + 1
    new_q, style = build_paraphrased_squad_variant(
        original_question=rem["original_question"],
        answer=rem["answer"],
        ans_sentence=rem["ans_sentence"],
        topic_label=rem["topic_label"],
        wh_type=rem["wh_type"],
        retry_count=retry_num - 1,
    )
    diff = rem["current_difficulty"]
    dists = list(rem.get("distractors") or [])
    options: list[str] = []
    if len(dists) >= 3:
        options = [rem["answer"]] + dists[:3]
        random.shuffle(options)
    actual_format = question_format if (question_format == "essay" or len(options) == 4) else "essay"
    hint = engine.build_hint(rem["answer"], rem["ans_sentence"], rem["wh_type"])

    msg_meta = {
        "quiz": {
            "question_id": rem["question_id"],
            "topic": rem["topic"],
            "topic_label": rem["topic_label"],
            "question": new_q,
            "options": options,
            "format": actual_format,
            "context": rem["context"],
            "difficulty": diff,
            "confidence": {diff: 0.9},
            "wh_type": rem["wh_type"],
            "bloom_level": rem["bloom_level"],
            "hint": hint,
            "source": "squad_id_bank",
            "is_remedial": True,
            "wrong_count": int(rem["wrong_count"]),
            "attempt_number": retry_num + 1,
            "variant_style": style,
            "answer_hidden": rem["answer"],
            "all_answers": rem.get("all_answers") or [rem["answer"]],
            "ans_sentence": rem["ans_sentence"],
            "status": "pending",
        },
        "mascot": LEVEL_MASCOT.get(diff, LEVEL_MASCOT["sulit"]),
    }
    intro = (
        f"🔁 **Latihan Ulang Wajib** pada topik **{rem['topic_label']}** "
        f"(Level ditingkatkan ke **{diff.title()}** · *{style}* — pertanyaan diubah agar tidak sekadar hafal!):"
    )
    saved_msg = db.add_message(sess["id"], role="assistant", content=intro, msg_type="quiz", metadata=msg_meta)
    db.update_session(sess["id"], user_id, topic=rem["topic"], current_difficulty=diff)
    return _sanitize_message_for_client(saved_msg)


# --- Conversational Chat Endpoint ---
async def session_chat(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    if not engine.ready:
        engine.load()
    sid = int(request.path_params["id"])
    sess = db.get_session(sid, user["id"])
    if not sess:
        return _err("Sesi tidak ditemukan.", 404)

    body = await _json_body(request)
    text = str(body.get("message", "")).strip()
    question_format = str(body.get("format", "mcq"))
    requested_diff = body.get("difficulty")
    if not text:
        return _err("Pesan tidak boleh kosong.")

    # Save user message
    user_msg = db.add_message(sid, role="user", content=text, msg_type="text")
    low = text.lower()

    # Check if user pasted notes / paragraph (>= 140 chars or >= 26 words) -> start flexible MCQ Quizizz run!
    is_custom_passage = len(text) >= 140 or len(text.split()) >= 26
    if is_custom_passage:
        topic_lbl, concepts = await run_in_threadpool(extract_concepts_from_text, text, None, engine, 15)
        if concepts:
            db.create_user_document_with_concepts(
                user_id=user["id"],
                session_id=sid,
                filename="Catatan Tempelan",
                file_kind="text",
                topic_label=topic_lbl,
                full_text=text,
                concepts=concepts,
            )
            q_count = _parse_requested_count(text) or _estimate_question_count(text)
            run, gen_meta = await run_in_threadpool(
                _start_doc_quiz_run,
                user["id"], sid, topic_lbl, concepts, "sedang", 1, q_count, text,
            )
            fname = _first_name(user)
            who = f" {fname}" if fname else ""
            bot_msg = db.add_message(
                sid,
                role="assistant",
                content=f"Oke{who}, catatanmu sudah terbaca. Ini {run['total_questions'] if run else q_count} soal pilihan ganda yang sesuai dengan isinya ya.",
                msg_type="quiz_run",
                metadata={"mascot": LEVEL_MASCOT["sedang"], "quiz_run_id": run["id"] if run else None, "gen_meta": gen_meta},
            )
            return JSONResponse({
                "user_message": user_msg,
                "assistant_messages": [bot_msg],
                "session": db.get_session(sid, user["id"]),
                "active_quiz_run": run,
                "gen_meta": gen_meta,
            })

    # Detect explicit difficulty mention inside chat
    inferred_diff = requested_diff
    if not inferred_diff:
        if re.search(r"\b(level|tingkat|soal)\s+(mudah|gampang|easy)\b", low):
            inferred_diff = "mudah"
        elif re.search(r"\b(level|tingkat|soal)\s+(sedang|menengah|medium)\b", low):
            inferred_diff = "sedang"
        elif re.search(r"\b(level|tingkat|soal)\s+(sulit|susah|hard|menantang)\b", low):
            inferred_diff = "sulit"

    # Progress intent
    if any(k in low for k in ("progres", "perkembangan", "nilai saya", "statistik", "skor saya", "matrix")):
        prog = db.get_user_progress(user["id"])
        s = prog["summary"]
        fname = _first_name(user)
        who = f" {fname}" if fname else ""
        reply = (
            f"Ini ringkasan perkembangan belajarmu di Noet{who}:\n\n"
            f"- **Materi dipelajari:** {s['topics_studied']} topik\n"
            f"- **Total soal dijawab:** {s['total_attempts']} ({s['total_correct']} benar)\n"
            f"- **Akurasi keseluruhan:** {s['overall_accuracy']*100:.1f}%\n"
            f"- **Skor kemampuan rata rata (θ):** {s['avg_theta']:+.2f} (*{s['current_level_label']}*)\n\n"
            "Kamu bisa buka menu **Perkembangan & Matrix** di samping untuk melihat grafik dan tabel lengkapnya."
        )
        bot_msg = db.add_message(sid, role="assistant", content=reply, msg_type="text", metadata={"mascot": LEVEL_MASCOT["sedang"]})
        return JSONResponse({"user_message": user_msg, "assistant_messages": [bot_msg], "session": db.get_session(sid, user["id"])})

    # Detect negation / explanation intents so we NEVER accidentally launch a quiz when user just wants to chat or learn!
    has_negation = bool(re.search(r"\b(jangan|bukan|tidak|gak|ga|nggak|engga|stop|berhenti)\b", low))
    is_explain_intent = bool(
        re.search(
            r"\b(jelasin|jelaskan|rangkum|rangkuman|ringkas|ringkasan|bahas|detail materi|isi materi|maksud|pengertian|terangkan|ceritakan|ajari|ajarin|bingung|paham|mengerti|tabel|table|perbandingan|bandingkan)\b",
            low,
        )
    )
    wants_quiz_explicit = bool(
        re.search(r"\b(soal|pertanyaan|kuis|quiz|tes|test|latihan|ubah soal|ganti soal|jadikan)\b", low)
    )

    # Intent 0: Explicit "mau test lagi" / "tes ulang" / "remedial" when a Quizizz run exists in this session!
    active_run = db.get_active_quiz_run_for_session(sid, user["id"])
    doc_rec, doc_concepts = db.get_document_concepts_list(sid, user["id"])
    wants_retake = (not has_negation) and bool(
        re.search(
            r"\b(tes|test|kuis|quiz|latihan|soal)\s*(lagi|ulang|ulangi|baru)\b"
            r"|\b(tes ulang|test ulang|kuis ulang|quiz ulang|ulang kuis|ulang tes|ulangi kuis|ulangi tes|remedial|remidi|retake)\b",
            low,
        )
    )
    if wants_retake and active_run and not any(k in low for k in ("tentang ", "topik ")):
        prev_score = int(active_run.get("score_100", 0))
        old_diff = active_run.get("difficulty", "sedang")
        if prev_score >= 80:
            next_diff = "sulit" if old_diff == "sedang" else ("sedang" if old_diff == "mudah" else "sulit")
        elif prev_score < 50:
            next_diff = "mudah" if old_diff == "sedang" else ("sedang" if old_diff == "sulit" else "mudah")
        else:
            next_diff = old_diff
        next_round = int(active_run["round_number"]) + 1
        prev_questions = [q.get("question", "") for q in (active_run.get("questions") or []) if q.get("question")]
        weak = _extract_weak_concepts(active_run)
        target_count = _parse_requested_count(text) or max(1, min(20, int(active_run.get("total_questions") or 8)))
        req_lang_rt: str | None = None
        if re.search(r"\b(bahasa indonesia|pakai indo|pake indo|ke indonesia|in indonesian)\b", low):
            req_lang_rt = "id"
        elif re.search(r"\b(bahasa inggris|pakai inggris|pake inggris|ke inggris|in english|english)\b", low):
            req_lang_rt = "en"

        new_run = None
        gen_meta: dict[str, Any] = {}
        if active_run["source_type"] == "document" and (doc_concepts or (doc_rec and doc_rec.get("full_text"))):
            new_run, gen_meta = await run_in_threadpool(
                _start_doc_quiz_run,
                user["id"], sid, active_run["topic_label"], doc_concepts,
                next_diff, next_round, target_count,
                (doc_rec.get("full_text") or "") if doc_rec else "",
                prev_questions,
                weak,
                req_lang_rt,
                text,
            )
        else:
            new_run = _start_squad_quiz_run(
                user["id"], sid, active_run["source_ref"], active_run["topic_label"],
                difficulty=next_diff, round_number=next_round, count=target_count,
            )
        if new_run:
            fname = _first_name(user)
            who = f" {fname}" if fname else ""
            if weak:
                focus_note = f" yang fokus ke {len(weak)} bagian yang tadi masih keliru dengan pertanyaan baru"
            else:
                focus_note = " dengan soal yang diacak ulang"
            bot_msg = db.add_message(
                sid,
                role="assistant",
                content=f"Siap{who}! Ini tes ulang #{next_round} ({new_run['total_questions']} soal){focus_note}. Selamat mengerjakan ya.",
                msg_type="quiz_run",
                metadata={"mascot": LEVEL_MASCOT.get(next_diff, LEVEL_MASCOT["sedang"]), "quiz_run_id": new_run["id"], "gen_meta": gen_meta},
            )
            return JSONResponse({
                "user_message": user_msg,
                "assistant_messages": [bot_msg],
                "session": db.get_session(sid, user["id"]),
                "active_quiz_run": new_run,
                "gen_meta": gen_meta,
            })

    # Greeting / Help intent (short, natural, personalized with user's first name!)
    if re.fullmatch(r"(hai|halo|hi|hello|hey|p|assalamualaikum|selamat (pagi|siang|sore|malam)|apa kabar|help|bantuan|cara pakai|noet|hai noet|halo noet)[!?. ]*", low):
        top_picks = engine.list_topics(limit=5)
        bot_msg = db.add_message(
            sid,
            role="assistant",
            content=_natural_greeting(_first_name(user)),
            msg_type="welcome",
            metadata={"mascot": LEVEL_MASCOT["mudah"], "suggested_topics": [t["title"] for t in top_picks[:5]]},
        )
        return JSONResponse({"user_message": user_msg, "assistant_messages": [bot_msg], "session": db.get_session(sid, user["id"])})

    # Intent 1: Mid-session language switch or question-count change request for QUIZZES ONLY
    # (NEVER steal explanation requests like "jelasin dulu detail materi dengan bahasa indonesia"!)
    req_lang: str | None = None
    if re.search(r"\b(bahasa indonesia|b\.\s*indonesia|pakai indo|pake indo|ke indonesia|in indonesian|bahasa indo)\b", low):
        req_lang = "id"
    elif re.search(r"\b(bahasa inggris|b\.\s*inggris|pakai inggris|pake inggris|ke inggris|in english|english)\b", low):
        req_lang = "en"
    req_count = _parse_requested_count(text)

    should_regen_quiz = (
        (not has_negation)
        and (req_count is not None or (req_lang is not None and (not is_explain_intent or wants_quiz_explicit)))
        and (not is_explain_intent or req_count is not None or wants_quiz_explicit)
    )
    if should_regen_quiz and (doc_rec or (active_run and active_run.get("source_type") == "document")):
        full_t = (doc_rec.get("full_text") or "") if doc_rec else ""
        t_lbl = (doc_rec.get("topic_label") if doc_rec else None) or (active_run.get("topic_label") if active_run else "Materi")
        prev_r = int(active_run["round_number"]) if active_run else 0
        diff_now = (active_run.get("difficulty") if active_run else None) or "sedang"
        target_count = req_count or (int(active_run["total_questions"]) if active_run else _estimate_question_count(full_t))
        new_run, gen_meta = await run_in_threadpool(
            _start_doc_quiz_run,
            user["id"], sid, t_lbl, doc_concepts,
            diff_now, max(1, prev_r), target_count,
            full_t, None, None, req_lang, text,
        )
        lang_label = "Bahasa Indonesia" if req_lang == "id" else ("Bahasa Inggris" if req_lang == "en" else None)
        shown_n = new_run["total_questions"] if new_run else target_count
        if lang_label:
            msg_txt = f"Siap! Soalnya sudah aku sesuaikan jadi {shown_n} soal dalam **{lang_label}**. Selamat mengerjakan ya."
        else:
            msg_txt = f"Oke! Aku sudah siapkan ulang {shown_n} soal dari materimu. Selamat mengerjakan ya."
        bot_msg = db.add_message(
            sid,
            role="assistant",
            content=msg_txt,
            msg_type="quiz_run",
            metadata={"mascot": LEVEL_MASCOT.get(diff_now, LEVEL_MASCOT["sedang"]), "quiz_run_id": new_run["id"] if new_run else None, "gen_meta": gen_meta},
        )
        return JSONResponse({
            "user_message": user_msg,
            "assistant_messages": [bot_msg],
            "session": db.get_session(sid, user["id"]),
            "active_quiz_run": new_run,
            "gen_meta": gen_meta,
        })

    # Intent 2: If a quiz run is currently ACTIVE, answer questions/requests via Guardrailed LLM
    # (NEVER leak the correct answer of the active test question, DO answer other valid requests!)
    quiz_is_active = bool(active_run and active_run.get("status") == "active")
    if quiz_is_active and active_run:
        idx_now = int(active_run["current_index"])
        qs_now = active_run.get("questions") or []
        curr_q = qs_now[idx_now] if idx_now < len(qs_now) else None
        mat_excerpt = (doc_rec.get("full_text") or "") if doc_rec else (curr_q.get("context", "") if curr_q else "")
        try:
            reply_txt = await run_in_threadpool(
                lambda: chat_with_guardrail(
                    user_message=text,
                    user_name=user["name"],
                    topic_label=active_run.get("topic_label"),
                    material_excerpt=mat_excerpt,
                    active_question=curr_q.get("question") if curr_q else None,
                    active_options=curr_q.get("options") if curr_q else None,
                    active_answer_secret=curr_q.get("correct_answer") if curr_q else None,
                    quiz_is_active=True,
                )
            )
            bot_msg = db.add_message(
                sid,
                role="assistant",
                content=reply_txt,
                msg_type="text",
                metadata={"mascot": LEVEL_MASCOT["sedang"]},
            )
            return JSONResponse({
                "user_message": user_msg,
                "assistant_messages": [bot_msg],
                "session": db.get_session(sid, user["id"]),
                "active_quiz_run": _sanitize_quiz_run(active_run),
            })
        except Exception:
            pass  # Fall through gracefully if LLM unavailable

    # Topic Matching via strict TF-IDF retriever (when no active test)
    wants_quiz = bool(re.search(r"\b(buatkan|buat|kasih|beri|berikan|soal|kuis|quiz|latihan|uji|tes|tantang|pertanyaan|belajar)\b", low))
    is_info_question = bool(
        re.search(r"\b(apa itu|apa yang|siapa|kapan|dimana|di mana|mengapa|kenapa|bagaimana|gimana|ngapain|jelaskan|ceritakan|pengertian|definisi|maksud)\b", low)
    ) and not wants_quiz

    matched_title, matched_label, sim = engine.match_topic(text)
    if matched_title and sim >= 0.22:
        if is_info_question:
            qa = engine.answer_from_topic(text, matched_title)
            if qa:
                bot_msg = db.add_message(
                    sid,
                    role="assistant",
                    content=f"{qa['excerpt']}\n\nMau lanjut latihan soal tentang **{qa['topic_label']}**?",
                    msg_type="text",
                    metadata={
                        "mascot": LEVEL_MASCOT["sedang"],
                        "suggested_topics": [matched_title],
                    },
                )
                db.update_session(sid, user["id"], topic=matched_title)
                return JSONResponse({
                    "user_message": user_msg,
                    "assistant_messages": [bot_msg],
                    "session": db.get_session(sid, user["id"]),
                })

        # Start a flexible Quizizz-style MCQ run (respects user-requested count!)
        mrow = db.get_matrix_row(user["id"], matched_title)
        target_d = inferred_diff if inferred_diff in ("mudah", "sedang", "sulit") else (mrow["current_difficulty"] if mrow else "mudah")
        topic_count = _parse_requested_count(text) or 8
        run = _start_squad_quiz_run(user["id"], sid, matched_title, matched_label, target_d, round_number=1, count=topic_count)
        if run:
            bot_msg = db.add_message(
                sid,
                role="assistant",
                content=f"Siap, ini {run['total_questions']} soal pilihan ganda tentang {matched_label}. Selamat mengerjakan!",
                msg_type="quiz_run",
                metadata={"mascot": LEVEL_MASCOT.get(target_d, LEVEL_MASCOT["mudah"]), "quiz_run_id": run["id"]},
            )
            return JSONResponse({
                "user_message": user_msg,
                "assistant_messages": [bot_msg],
                "session": db.get_session(sid, user["id"]),
                "active_quiz_run": run,
            })

    # Intent 3: General natural question / request -> answer via LLM (when key configured!)
    try:
        mat_excerpt = (doc_rec.get("full_text") or "") if doc_rec else ""
        reply_txt = await run_in_threadpool(
            lambda: chat_with_guardrail(
                user_message=text,
                user_name=user["name"],
                topic_label=(doc_rec.get("topic_label") if doc_rec else None) or (active_run.get("topic_label") if active_run else None),
                material_excerpt=mat_excerpt,
                quiz_is_active=False,
                last_quiz_summary=_summarize_last_quiz(active_run),
            )
        )
        bot_msg = db.add_message(
            sid,
            role="assistant",
            content=reply_txt,
            msg_type="text",
            metadata={"mascot": LEVEL_MASCOT["mudah"]},
        )
        return JSONResponse({
            "user_message": user_msg,
            "assistant_messages": [bot_msg],
            "session": db.get_session(sid, user["id"]),
        })
    except Exception:
        pass

    # Fallback when no LLM key works
    top_picks = engine.list_topics(limit=5)
    bot_msg = db.add_message(
        sid,
        role="assistant",
        content="Maaf, materi itu belum ada di sini. Coba upload file/catatanmu (PDF, Word, TXT, atau foto) biar aku buatin kuisnya, atau pilih topik di bawah ya.",
        msg_type="welcome",
        metadata={
            "mascot": LEVEL_MASCOT["mudah"],
            "suggested_topics": [t["title"] for t in top_picks[:5]],
        },
    )
    return JSONResponse({"user_message": user_msg, "assistant_messages": [bot_msg], "session": db.get_session(sid, user["id"])})


# --- File Upload (PDF / DOCX / TXT / MD / Image OCR) ---
async def session_upload(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    if not engine.ready:
        engine.load()
    sid = int(request.path_params["id"])
    sess = db.get_session(sid, user["id"])
    if not sess:
        return _err("Sesi tidak ditemukan.", 404)

    form = await request.form()
    upload = form.get("file")
    q_format = str(form.get("format", "mcq"))
    if upload is None or not hasattr(upload, "read"):
        return _err("File belum dipilih.")

    filename = str(getattr(upload, "filename", "catatan.txt") or "catatan.txt")
    raw_bytes = await upload.read()
    if not raw_bytes:
        return _err("File kosong.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        return _err("Ukuran file terlalu besar (maksimal 15 MB).")

    try:
        extracted_text, file_kind = await run_in_threadpool(extract_text_from_file, filename, raw_bytes)
    except ValueError as ve:
        return _err(str(ve), 400)
    except Exception as exc:
        return _err(f"Gagal mengekstrak teks dari file: {exc}", 500)

    if len(extracted_text.strip()) < 35:
        return _err(
            "Teks yang berhasil dibaca terlalu sedikit (minimal 35 karakter). "
            "Pastikan file PDF/DOCX berisi teks atau foto/gambar cukup jelas untuk OCR.",
            400,
        )

    topic_label, concepts = await run_in_threadpool(
        extract_concepts_from_text, extracted_text, filename, engine, 12
    )
    if not concepts:
        return _err("Belum berhasil mengekstrak konsep belajar dari file tersebut. Coba file dengan kalimat penjelasan yang lebih lengkap.", 400)

    db.create_user_document_with_concepts(
        user_id=user["id"],
        session_id=sid,
        filename=filename,
        file_kind=file_kind,
        topic_label=topic_label,
        full_text=extracted_text,
        concepts=concepts,
    )
    language_pref = str(form.get("language", "")).strip().lower() or None
    instruction = str(form.get("instruction", "")).strip() or None
    q_count = _parse_requested_count(instruction) or _estimate_question_count(extracted_text)
    run, gen_meta = await run_in_threadpool(
        lambda: _start_doc_quiz_run(
            user["id"], sid, topic_label, concepts,
            difficulty="sedang", round_number=1, count=q_count,
            full_text=extracted_text, language_override=language_pref,
            custom_instruction=instruction,
        )
    )
    user_bubble = f"📎 {filename}" + (f"\n{instruction}" if instruction else "")
    db.add_message(
        sid,
        role="user",
        content=user_bubble,
        msg_type="text",
    )
    fname = _first_name(user)
    who = f" {fname}" if fname else ""
    lang_tag = "Bahasa Inggris" if gen_meta.get("language") == "en" else "Bahasa Indonesia"
    shown_n = run["total_questions"] if run else len(concepts)
    if gen_meta.get("mode") == "llm":
        note = f"File {filename} sudah kebaca{who}. Ini {shown_n} soal pilihan ganda ({lang_tag}) sesuai isi materimu ya."
    else:
        note = f"File {filename} sudah kebaca{who}. Ini {shown_n} soal pilihan ganda dari materimu, selamat mengerjakan ya."
    summary_msg = db.add_message(
        sid,
        role="assistant",
        content=note,
        msg_type="quiz_run",
        metadata={"mascot": LEVEL_MASCOT["sedang"], "quiz_run_id": run["id"] if run else None, "gen_meta": gen_meta},
    )
    return JSONResponse({
        "active_quiz_run": run,
        "summary_message": summary_msg,
        "session": db.get_session(sid, user["id"]),
        "gen_meta": gen_meta,
    }, status_code=201)


async def session_document_status(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    sid = int(request.path_params["id"])
    sess = db.get_session(sid, user["id"])
    if not sess:
        return _err("Sesi tidak ditemukan.", 404)
    return JSONResponse({
        "document_status": db.get_session_document_status(sid, user["id"]),
        "active_remedial_count": db.count_active_remedial(user["id"], sid),
    })


# --- Direct Quiz Generation (Remedial-First!) ---
async def quiz_generate(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    if not engine.ready:
        engine.load()
    body = await _json_body(request)
    sid = int(body.get("session_id", 0))
    sess = db.get_session(sid, user["id"])
    if not sess:
        return _err("Sesi tidak ditemukan.", 404)
    q_format = str(body.get("format", "mcq"))
    requested_diff = body.get("difficulty")
    explicit_topic = body.get("topic")

    # 1. If session is bound to an uploaded document/notes (or DOC:* topic), prioritize document concepts & remedial retries!
    doc_status = db.get_session_document_status(sid, user["id"])
    if doc_status and (not explicit_topic or str(explicit_topic).startswith("DOC:")):
        doc_quiz = _issue_document_question(user["id"], sess, q_format)
        if doc_quiz:
            return JSONResponse({
                "message": doc_quiz,
                "session": db.get_session(sid, user["id"]),
                "document_status": db.get_session_document_status(sid, user["id"]),
            })
        win_msg = db.add_message(
            sid,
            role="assistant",
            content=(
                f"🎉 Hebat banget! Semua **{doc_status['total_concepts']} konsep** pada file "
                f"**{doc_status['filename']}** sudah berhasil kamu kuasai 100%! "
                "Upload file baru atau pilih topik lain untuk lanjut belajar."
            ),
            msg_type="text",
            metadata={"mascot": LEVEL_MASCOT["sulit"]},
        )
        return JSONResponse({
            "message": win_msg,
            "session": db.get_session(sid, user["id"]),
            "document_status": doc_status,
            "completed": True,
        })

    # 2. If user has missed a SQuAD question in this session, re-ask it FIRST with a FRESH paraphrased wording!
    rem = db.pop_active_remedial_item(user["id"], sid)
    if rem:
        rem_msg = _issue_remedial_squad_question(user["id"], sess, rem, q_format)
        return JSONResponse({
            "message": rem_msg,
            "session": db.get_session(sid, user["id"]),
            "active_remedial_count": db.count_active_remedial(user["id"], sid),
        })

    # 3. Normal SQuAD bank adaptive question
    topic = explicit_topic or sess.get("topic")
    if not topic or str(topic).startswith("DOC:"):
        topics = engine.list_topics(limit=1)
        if not topics:
            return _err("Bank soal kosong.", 500)
        topic = topics[0]["title"]
    if sess["title"] in ("Sesi Belajar Baru", "Sapaan Pertama dengan Noet"):
        info = engine.get_topic_info(topic)
        if info:
            db.update_session(sid, user["id"], title=f"Belajar {info['topic_label']}", topic=topic)
    quiz_msg = _issue_question(user["id"], sess, topic, requested_diff, q_format)
    if not quiz_msg:
        return _err("Gagal membuat soal untuk topik tersebut.", 404)
    return JSONResponse({"message": quiz_msg, "session": db.get_session(sid, user["id"])})


# --- Answer Evaluation & Real-Time Personalization Matrix Update ---
async def quiz_answer(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    body = await _json_body(request)
    sid = int(body.get("session_id", 0))
    message_id = int(body.get("message_id", 0))
    user_answer = str(body.get("answer", "")).strip()
    response_time_ms = int(body.get("response_time_ms", 6000) or 6000)
    hint_used = bool(body.get("hint_used", False))

    sess = db.get_session(sid, user["id"])
    if not sess:
        return _err("Sesi tidak ditemukan.", 404)
    if not user_answer:
        return _err("Jawaban tidak boleh kosong.")

    # Locate the quiz message in this session
    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM messages WHERE id = ? AND session_id = ? AND msg_type = 'quiz'",
            (message_id, sid),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return _err("Pesan soal tidak ditemukan.", 404)

    meta = json.loads(row["metadata_json"] or "{}")
    quiz = meta.get("quiz", {})
    if quiz.get("status") == "answered":
        return _err("Soal ini sudah dijawab.", 409)

    gold_answer = quiz.get("answer_hidden", "")
    all_answers = quiz.get("all_answers") or [gold_answer]
    is_mcq = quiz.get("format") == "mcq" and len(quiz.get("options", [])) >= 2

    # Evaluate using NLP Engine
    eval_res = engine.evaluate_answer(user_answer, all_answers, is_mcq=is_mcq)

    # Update Personalization Matrix in real time
    topic = quiz.get("topic", "Umum")
    prev_matrix = db.get_matrix_row(user["id"], topic)
    updated_matrix = update_matrix_state(
        state=prev_matrix,
        question_difficulty=quiz.get("difficulty", "sedang"),
        score_f1=eval_res["token_f1"] if not is_mcq else (1.0 if eval_res["is_correct"] else 0.0),
        is_correct=eval_res["is_correct"],
        bloom_level=quiz.get("bloom_level", "C1-Mengingat"),
        response_time_ms=response_time_ms,
        is_hint_used=hint_used,
    )
    db.upsert_matrix_row(user["id"], topic, updated_matrix)

    # Record attempt
    db.record_attempt({
        "user_id": user["id"],
        "session_id": sid,
        "question_id": quiz.get("question_id", ""),
        "topic": topic,
        "question_text": quiz.get("question", ""),
        "difficulty": quiz.get("difficulty", "sedang"),
        "bloom_level": quiz.get("bloom_level", "C1-Mengingat"),
        "wh_type": quiz.get("wh_type", "Apa"),
        "user_answer": user_answer,
        "correct_answer": gold_answer,
        "is_correct": eval_res["is_correct"],
        "exact_match": eval_res["exact_match"],
        "token_f1": eval_res["token_f1"],
        "semantic_sim": eval_res["semantic_sim"],
        "score_combined": eval_res["score_combined"],
        "response_time_ms": response_time_ms,
        "hint_used": hint_used,
        "theta_after": updated_matrix["ability_theta"],
        "next_difficulty": updated_matrix["current_difficulty"],
    })

    # --- Remedial Queue & Escalated Difficulty Update (NEVER out of topic!) ---
    remedial_note = ""
    doc_status_after = None
    next_difficulty_effective = updated_matrix["current_difficulty"]

    if quiz.get("source") == "uploaded_document_qg" and quiz.get("concept_id"):
        cid = int(quiz["concept_id"])
        prev_wrong = int(quiz.get("wrong_count", 0))
        new_wrong = prev_wrong if eval_res["is_correct"] else (prev_wrong + 1)
        esc_diff = quiz.get("difficulty", "mudah") if eval_res["is_correct"] else escalate_difficulty(quiz.get("difficulty", "mudah"), new_wrong)
        db.update_document_concept_result(cid, eval_res["is_correct"], esc_diff)
        doc_status_after = db.get_session_document_status(sid, user["id"])
        if eval_res["is_correct"]:
            if quiz.get("is_remedial"):
                remedial_note = f"✅ **Konsep '{quiz.get('concept_label', '')}' TUNTAS!** Kamu berhasil menjawab benar setelah mengulang dengan variasi soal berbeda."
            else:
                remedial_note = f"✅ Konsep **'{quiz.get('concept_label', '')}'** berhasil dikuasai!"
        else:
            next_difficulty_effective = esc_diff
            remedial_note = (
                f"🔁 **Masuk Latihan Ulang Wajib!** Konsep **'{quiz.get('concept_label', '')}'** harus diulang sampai benar "
                f"(level ditingkatkan ke **{esc_diff.title()}**). Pertanyaan berikutnya akan **berubah sudut pandangnya** namun **tetap di materi '{quiz.get('topic_label', '')}'**!"
            )
    elif quiz.get("source") == "squad_id_bank":
        if eval_res["is_correct"]:
            db.resolve_remedial_item(user["id"], sid, quiz.get("question_id", ""))
            if quiz.get("is_remedial"):
                remedial_note = f"✅ **Soal remedial '{quiz.get('topic_label', '')}' TUNTAS!** Kamu berhasil memahami konsep ini."
        else:
            prev_wrong = int(quiz.get("wrong_count", 0))
            esc_diff = escalate_difficulty(quiz.get("difficulty", "mudah"), prev_wrong + 1)
            next_difficulty_effective = esc_diff
            # Preserve distractors for next varied MCQ retry
            opts = quiz.get("options") or []
            dists = [o for o in opts if o.lower() != gold_answer.lower()]
            db.upsert_remedial_item({
                "user_id": user["id"],
                "session_id": sid,
                "question_id": quiz.get("question_id", ""),
                "topic": topic,
                "topic_label": quiz.get("topic_label", topic),
                "original_question": quiz.get("question", ""),
                "answer": gold_answer,
                "all_answers": all_answers,
                "distractors": dists,
                "context": quiz.get("context", ""),
                "ans_sentence": quiz.get("ans_sentence", ""),
                "wh_type": quiz.get("wh_type", "Apa"),
                "bloom_level": quiz.get("bloom_level", "C1-Mengingat"),
                "current_difficulty": esc_diff,
            })
            remedial_note = (
                f"🔁 **Masuk Latihan Ulang Wajib!** Klik **Soal Berikutnya** — Noet akan menanyakan konsep yang sama di **{quiz.get('topic_label', '')}** "
                f"dengan **pertanyaan yang berbeda** (level ditingkatkan ke **{esc_diff.title()}**) sampai kamu bisa!"
            )

    updated_matrix["current_difficulty"] = next_difficulty_effective
    updated_matrix["mascot"] = LEVEL_MASCOT.get(next_difficulty_effective, updated_matrix["mascot"])

    # Update the quiz message metadata so reloads show the answered state cleanly
    quiz["status"] = "answered"
    quiz["user_answer"] = user_answer
    quiz["correct_answer"] = gold_answer
    quiz["evaluation"] = eval_res
    quiz["adaptation"] = {
        "previous_difficulty": updated_matrix["previous_difficulty"],
        "next_difficulty": next_difficulty_effective,
        "theta_after": updated_matrix["ability_theta"],
        "delta_theta": updated_matrix["delta_theta"],
        "streak": updated_matrix["streak"],
        "mastery_score": updated_matrix["mastery_score"],
        "reason": updated_matrix["adaptation_reason"],
        "remedial_note": remedial_note,
    }
    meta["quiz"] = quiz
    conn = db.get_conn()
    try:
        conn.execute(
            "UPDATE messages SET metadata_json = ? WHERE id = ?",
            (json.dumps(meta, ensure_ascii=False), message_id),
        )
        conn.commit()
    finally:
        conn.close()

    # Persist feedback message from Noet
    verdict_header = (
        "Mantap, jawabanmu **benar**! 🎉"
        if eval_res["is_correct"]
        else ("Hampir tepat! Sedikit lagi ✨" if eval_res["verdict"] == "mendekati" else "Belum tepat, yuk pelajari & ulangi sampai bisa 💪")
    )
    ans_sent = quiz.get("ans_sentence", "")
    feedback_content = (
        f"{verdict_header}\n\n"
        f"- **Jawaban benar:** {gold_answer}\n"
        f"- **Skor NLP:** Exact Match `{eval_res['exact_match']*100:.0f}%` · Token F1 `{eval_res['token_f1']*100:.0f}%` · Kemiripan `{eval_res['semantic_sim']*100:.0f}%`\n"
        + (f"- **Bukti konteks:** *\"{ans_sent[:240]}\"*\n" if ans_sent else "")
        + (f"\n{remedial_note}\n" if remedial_note else "")
        + f"\n{updated_matrix['adaptation_reason']}"
    )
    fb_msg = db.add_message(
        sid,
        role="assistant",
        content=feedback_content,
        msg_type="feedback",
        metadata={
            "evaluation": eval_res,
            "adaptation": quiz["adaptation"],
            "topic": topic,
            "topic_label": quiz.get("topic_label", topic),
            "mascot": updated_matrix["mascot"],
        },
    )
    db.update_session(sid, user["id"], topic=topic, current_difficulty=next_difficulty_effective)

    return JSONResponse({
        "evaluation": eval_res,
        "correct_answer": gold_answer,
        "ans_sentence": ans_sent,
        "matrix_update": updated_matrix,
        "feedback_message": fb_msg,
        "session": db.get_session(sid, user["id"]),
        "document_status": doc_status_after,
        "active_remedial_count": db.count_active_remedial(user["id"], sid),
    })


# --- Quizizz-style 10-Question MCQ Run Endpoints ---
async def quiz_run_start(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    if not engine.ready:
        engine.load()
    body = await _json_body(request)
    sid = int(body.get("session_id", 0))
    topic = str(body.get("topic", "")).strip()
    requested_diff = body.get("difficulty")
    sess = db.get_session(sid, user["id"])
    if not sess:
        return _err("Sesi tidak ditemukan.", 404)
    if not topic:
        topics = engine.list_topics(limit=1)
        if not topics:
            return _err("Topik tidak tersedia.", 404)
        topic = topics[0]["title"]
    info = engine.get_topic_info(topic)
    label = info["topic_label"] if info else topic.replace("_", " ")
    mrow = db.get_matrix_row(user["id"], topic)
    diff = requested_diff if requested_diff in ("mudah", "sedang", "sulit") else (mrow["current_difficulty"] if mrow else "mudah")
    requested_count = body.get("count")
    try:
        q_count = max(1, min(20, int(requested_count))) if requested_count is not None else 8
    except Exception:
        q_count = 8
    run = _start_squad_quiz_run(user["id"], sid, topic, label, diff, round_number=1, count=q_count)
    if not run:
        return _err("Gagal membuat soal untuk topik tersebut.", 404)
    fname = _first_name(user)
    who = f" {fname}" if fname else ""
    db.add_message(
        sid,
        role="assistant",
        content=f"Oke{who}, ini {run['total_questions']} soal pilihan ganda tentang {label}. Selamat mengerjakan ya.",
        msg_type="quiz_run",
        metadata={"mascot": LEVEL_MASCOT.get(diff, LEVEL_MASCOT["mudah"]), "quiz_run_id": run["id"]},
    )
    return JSONResponse({"active_quiz_run": run, "session": db.get_session(sid, user["id"])}, status_code=201)


async def quiz_run_answer(request: Request) -> JSONResponse:
    """Grade one MCQ answer (+1 correct, 0 wrong, NO hint, NO retry lock). Advance immediately."""
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    run_id = int(request.path_params["id"])
    run = db.get_quiz_run(run_id, user["id"])
    if not run:
        return _err("Kuis tidak ditemukan.", 404)
    if run["status"] == "finished":
        return _err("Kuis ini sudah selesai.", 409)

    body = await _json_body(request)
    chosen = str(body.get("answer", "")).strip()
    response_time_ms = int(body.get("response_time_ms", 5000) or 5000)
    if not chosen:
        return _err("Pilih salah satu jawaban dulu.")

    idx = int(run["current_index"])
    questions = run["questions"]
    if idx >= len(questions):
        return _err("Semua soal sudah dijawab.", 409)

    q = questions[idx]
    gold = q["correct_answer"]
    is_correct = chosen.strip().lower() == gold.strip().lower()
    new_correct = int(run["correct_count"]) + (1 if is_correct else 0)
    new_idx = idx + 1
    is_finished = new_idx >= len(questions)
    score_100 = round((new_correct / max(1, len(questions))) * 100)

    answers = list(run["answers"])
    answers.append({
        "index": idx,
        "number": idx + 1,
        "question_id": q.get("id", ""),
        "question": q["question"],
        "selected": chosen,
        "correct_answer": gold,
        "is_correct": is_correct,
        "points": 1 if is_correct else 0,
        "difficulty": q.get("difficulty", "sedang"),
    })

    # Silently update Personalization Matrix & attempt log for Progress dashboard
    topic_key = run["source_ref"] if run["source_type"] == "squad" else f"DOC:{run['topic_label']}"
    prev_matrix = db.get_matrix_row(user["id"], topic_key)
    updated_matrix = update_matrix_state(
        state=prev_matrix,
        question_difficulty=q.get("difficulty", "sedang"),
        score_f1=1.0 if is_correct else 0.0,
        is_correct=is_correct,
        bloom_level=q.get("bloom_level", "C1-Mengingat"),
        response_time_ms=response_time_ms,
        is_hint_used=False,
    )
    db.upsert_matrix_row(user["id"], topic_key, updated_matrix)
    db.record_attempt({
        "user_id": user["id"],
        "session_id": run["session_id"],
        "question_id": q.get("id", f"run_{run_id}_{idx}"),
        "topic": topic_key,
        "question_text": q["question"],
        "difficulty": q.get("difficulty", "sedang"),
        "bloom_level": q.get("bloom_level", "C1-Mengingat"),
        "wh_type": q.get("wh_type", "Apa"),
        "user_answer": chosen,
        "correct_answer": gold,
        "is_correct": is_correct,
        "exact_match": 1.0 if is_correct else 0.0,
        "token_f1": 1.0 if is_correct else 0.0,
        "semantic_sim": 1.0 if is_correct else 0.0,
        "score_combined": 1.0 if is_correct else 0.0,
        "response_time_ms": response_time_ms,
        "hint_used": False,
        "theta_after": updated_matrix["ability_theta"],
        "next_difficulty": updated_matrix["current_difficulty"],
    })

    updated_run = db.update_quiz_run_state(
        run_id=run_id,
        user_id=user["id"],
        current_index=new_idx,
        correct_count=new_correct,
        status="finished" if is_finished else "active",
        score_100=score_100,
        answers=answers,
    )
    db.update_session(run["session_id"], user["id"], current_difficulty=updated_matrix["current_difficulty"])

    # When finished, drop one concise natural summary line in chat
    if is_finished:
        fname = _first_name(user)
        who = f" {fname}" if fname else ""
        if score_100 >= 80:
            remark = f"Keren banget{who}! Nilaimu **{score_100}/100** ({new_correct}/{len(questions)} benar). Mau coba lagi dengan soal yang lebih menantang?"
        elif score_100 >= 50:
            remark = f"Lumayan bagus{who}! Nilaimu **{score_100}/100** ({new_correct}/{len(questions)} benar). Yuk tes lagi biar makin mantap, soalnya nanti diacak."
        else:
            remark = f"Tidak apa apa{who}, nilaimu **{score_100}/100** ({new_correct}/{len(questions)} benar). Yuk coba tes ulang, soalnya bakal diacak lagi."
        db.add_message(
            run["session_id"],
            role="assistant",
            content=remark,
            msg_type="text",
            metadata={"mascot": LEVEL_MASCOT.get(updated_matrix["current_difficulty"], LEVEL_MASCOT["mudah"])},
        )

    return JSONResponse({
        "is_correct": is_correct,
        "correct_answer": gold,
        "points_earned": 1 if is_correct else 0,
        "active_quiz_run": _sanitize_quiz_run(updated_run),
        "session": db.get_session(run["session_id"], user["id"]),
    })


async def quiz_run_retake(request: Request) -> JSONResponse:
    """Create a fresh shuffled round (reshuffled questions + options + rotated phrasing!)."""
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    run_id = int(request.path_params["id"])
    old_run = db.get_quiz_run(run_id, user["id"])
    if not old_run:
        return _err("Kuis tidak ditemukan.", 404)

    next_round = int(old_run["round_number"]) + 1
    sid = old_run["session_id"]
    prev_score = int(old_run.get("score_100", 0))
    old_diff = old_run.get("difficulty", "mudah")
    # Adjust difficulty gently based on previous round score
    if prev_score >= 80:
        next_diff = "sulit" if old_diff == "sedang" else ("sedang" if old_diff == "mudah" else "sulit")
    elif prev_score < 50:
        next_diff = "mudah" if old_diff == "sedang" else ("sedang" if old_diff == "sulit" else "mudah")
    else:
        next_diff = old_diff

    prev_total = max(1, min(20, int(old_run.get("total_questions") or len(old_run.get("questions") or []) or 8)))
    weak = _extract_weak_concepts(old_run)
    if old_run["source_type"] == "document":
        doc, concepts = db.get_document_concepts_list(sid, user["id"])
        if not concepts and not (doc and doc.get("full_text")):
            return _err("Materi file tidak ditemukan.", 404)
        prev_questions = [q.get("question", "") for q in (old_run.get("questions") or []) if q.get("question")]
        new_run, _ = await run_in_threadpool(
            lambda: _start_doc_quiz_run(
                user["id"], sid, old_run["topic_label"], concepts,
                difficulty=next_diff, round_number=next_round, count=prev_total,
                full_text=(doc.get("full_text") or "") if doc else "",
                avoid_questions=prev_questions,
                weak_concepts=weak,
            )
        )
    else:
        new_run = _start_squad_quiz_run(
            user["id"], sid, old_run["source_ref"], old_run["topic_label"],
            difficulty=next_diff, round_number=next_round, count=prev_total,
        )

    if not new_run:
        return _err("Gagal mengacak ulang soal.", 500)

    focus_note = f" (fokus ke {len(weak)} bagian yang tadi masih keliru dengan pertanyaan baru)" if weak else ""
    db.add_message(
        sid,
        role="assistant",
        content=f"Oke, tes ulang #{next_round}! Soalnya sudah disiapkan ulang ({new_run['total_questions']} soal){focus_note}.",
        msg_type="quiz_run",
        metadata={"mascot": LEVEL_MASCOT.get(next_diff, LEVEL_MASCOT["mudah"]), "quiz_run_id": new_run["id"]},
    )
    return JSONResponse({"active_quiz_run": new_run, "session": db.get_session(sid, user["id"])}, status_code=201)


async def quiz_run_explain(request: Request) -> JSONResponse:
    """Generate & cache a rich AI explanation for one question in a finished quiz run."""
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    run_id = int(request.path_params["id"])
    run = db.get_quiz_run(run_id, user["id"])
    if not run:
        return _err("Kuis tidak ditemukan.", 404)
    if run["status"] != "finished":
        return _err("Pembahasan hanya bisa dibuka setelah kuis selesai.", 403)

    body = await _json_body(request)
    q_index = int(body.get("index", -1))
    answers = list(run.get("answers") or [])
    questions = list(run.get("questions") or [])
    if q_index < 0 or q_index >= len(answers) or q_index >= len(questions):
        return _err("Nomor soal tidak valid.", 400)

    ans_item = dict(answers[q_index])
    if ans_item.get("explanation_detail"):
        return JSONResponse({"index": q_index, "explanation": ans_item["explanation_detail"], "cached": True})

    q_item = questions[q_index]
    doc_rec, _ = db.get_document_concepts_list(run["session_id"], user["id"])
    mat_excerpt = (doc_rec.get("full_text") or "") if doc_rec else q_item.get("context", "")
    evidence = q_item.get("ans_sentence") or q_item.get("explanation") or q_item.get("context") or ""

    exp = await run_in_threadpool(
        lambda: explain_quiz_item(
            question=q_item.get("question", ans_item.get("question", "")),
            options=q_item.get("options") or [],
            user_answer=ans_item.get("selected", ""),
            correct_answer=ans_item.get("correct_answer", q_item.get("correct_answer", "")),
            is_correct=bool(ans_item.get("is_correct")),
            evidence=evidence,
            material_excerpt=mat_excerpt,
            language="auto",
        )
    )
    ans_item["explanation_detail"] = exp
    answers[q_index] = ans_item
    db.update_quiz_run_state(
        run_id=run_id,
        user_id=user["id"],
        current_index=int(run["current_index"]),
        correct_count=int(run["correct_count"]),
        status=run["status"],
        score_100=int(run["score_100"]),
        answers=answers,
    )
    return JSONResponse({"index": q_index, "explanation": exp, "cached": False})


# --- Progress & Personalization Matrix ---
async def progress(request: Request) -> JSONResponse:
    user = _get_current_user(request)
    if not user:
        return _err("Unauthorized", 401)
    return JSONResponse(db.get_user_progress(user["id"]))


# --- Plot serving (path-traversal hardened + cached) ---
async def serve_plot(request: Request) -> Response:
    fname = request.path_params["filename"]
    if not re.match(r"^[a-zA-Z0-9_-]+\.png$", fname):
        return _err("Invalid filename", 400)
    path = (PLOTS_DIR / fname).resolve()
    if not path.is_relative_to(PLOTS_DIR.resolve()) or not path.is_file():
        return _err("Plot not found", 404)
    return FileResponse(str(path), media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


# --- SPA Fallback (never cache index.html so updates appear instantly!) ---
async def spa_index(request: Request) -> Response:
    idx = FRONTEND_DIST / "index.html"
    if idx.exists():
        return FileResponse(
            str(idx),
            media_type="text/html",
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
    return JSONResponse({"message": "Frontend belum di-build. Jalankan npm run build di folder frontend/."})


routes = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/model-metrics", model_metrics, methods=["GET"]),
    Route("/api/docs/{name}", get_doc, methods=["GET"]),
    Route("/api/auth/register", register, methods=["POST"]),
    Route("/api/auth/login", login, methods=["POST"]),
    Route("/api/auth/me", me, methods=["GET"]),
    Route("/api/topics", list_topics, methods=["GET"]),
    Route("/api/sessions", sessions_list, methods=["GET"]),
    Route("/api/sessions", sessions_create, methods=["POST"]),
    Route("/api/sessions/{id:int}", session_detail, methods=["GET"]),
    Route("/api/sessions/{id:int}", session_delete, methods=["DELETE"]),
    Route("/api/sessions/{id:int}/chat", session_chat, methods=["POST"]),
    Route("/api/sessions/{id:int}/upload", session_upload, methods=["POST"]),
    Route("/api/sessions/{id:int}/document", session_document_status, methods=["GET"]),
    Route("/api/quiz/generate", quiz_generate, methods=["POST"]),
    Route("/api/quiz/answer", quiz_answer, methods=["POST"]),
    Route("/api/quiz-run/start", quiz_run_start, methods=["POST"]),
    Route("/api/quiz-run/{id:int}/answer", quiz_run_answer, methods=["POST"]),
    Route("/api/quiz-run/{id:int}/retake", quiz_run_retake, methods=["POST"]),
    Route("/api/quiz-run/{id:int}/explain", quiz_run_explain, methods=["POST"]),
    Route("/api/progress", progress, methods=["GET"]),
    Route("/plots/{filename}", serve_plot, methods=["GET"]),
]

if (FRONTEND_DIST / "assets").exists():
    routes.append(Mount("/assets", app=StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets"))

# SPA fallback catch-all
routes.append(Route("/", spa_index, methods=["GET"]))
routes.append(Route("/{path:path}", spa_index, methods=["GET"]))

middleware = [
    Middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]),
]

app = Starlette(debug=False, routes=routes, middleware=middleware)

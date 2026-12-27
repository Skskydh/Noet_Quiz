"""
Context-aware, bilingual (Bahasa Indonesia & English) MCQ Question Generator
supporting Gemini, Groq, xAI Grok, and OpenAI APIs with automatic failover,
paired with Noet's trained local NLP difficulty classifier (`difficulty_model.joblib`).
"""
from __future__ import annotations

import json
import os
import random
import re
import threading
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)

# Thread-safe client pool so SDK calls reuse HTTP keep-alive connections.
_CLIENT_CACHE: dict[tuple[str, str, str], Any] = {}
_CLIENT_LOCK = threading.Lock()

PROVIDERS = {
    "gemini": {
        "label": "Google Gemini",
        "env_keys": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
        "default_model": "gemini-2.5-flash",
        "fallback_models": ["gemini-2.5-flash-lite", "gemini-3.5-flash"],
        "key_hint": "AIza...",
        "get_key_url": "https://aistudio.google.com/apikey",
    },
    "groq": {
        "label": "Groq (Cepat & Gratis)",
        "env_keys": ["GROQ_API_KEY"],
        "default_model": "openai/gpt-oss-120b",
        "fallback_models": ["qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
        "key_hint": "gsk_...",
        "get_key_url": "https://console.groq.com/keys",
    },
    "grok": {
        "label": "xAI Grok",
        "env_keys": ["XAI_API_KEY", "GROK_API_KEY"],
        "default_model": "grok-3-mini",
        "fallback_models": ["grok-2-latest"],
        "key_hint": "xai-...",
        "get_key_url": "https://console.x.ai/",
        "base_url": "https://api.x.ai/v1",
    },
    "openai": {
        "label": "OpenAI",
        "env_keys": ["OPENAI_API_KEY"],
        "default_model": "gpt-4o-mini",
        "fallback_models": ["gpt-4.1-mini"],
        "key_hint": "sk-...",
        "get_key_url": "https://platform.openai.com/api-keys",
    },
}

ID_MARKERS = {
    "yang", "dan", "adalah", "merupakan", "untuk", "dengan", "dalam", "pada",
    "dari", "tidak", "akan", "dapat", "sebagai", "karena", "oleh", "ini", "itu",
    "atau", "juga", "sehingga", "antara", "serta", "melalui", "tersebut", "lebih",
    "harus", "bisa", "bahwa", "sebuah", "secara", "menjadi", "memiliki", "yaitu",
}
EN_MARKERS = {
    "the", "and", "is", "are", "was", "were", "with", "for", "that", "this",
    "from", "which", "have", "has", "been", "not", "can", "will", "into", "about",
    "between", "because", "through", "such", "their", "used", "using", "also",
    "more", "than", "when", "where", "each", "other", "these", "those", "data",
}


def detect_material_language(text: str) -> str:
    """Detect whether study material is Bahasa Indonesia ('id'), English ('en'), or mixed ('id' keeping EN terms)."""
    toks = re.findall(r"[a-zA-Z]{2,}", text.lower())
    if not toks:
        return "id"
    id_hits = sum(1 for t in toks if t in ID_MARKERS)
    en_hits = sum(1 for t in toks if t in EN_MARKERS)
    total_hits = id_hits + en_hits
    if total_hits == 0:
        return "id"
    en_ratio = en_hits / total_hits
    if en_ratio >= 0.65:
        return "en"
    return "id"


def _mask_key(key: str) -> str:
    if not key or len(key) < 8:
        return "***" if key else ""
    return f"{key[:4]}...{key[-4:]}"


def load_raw_settings() -> dict[str, Any]:
    """Return runtime LLM preferences backed exclusively by `.env` variables."""
    return {
        "preferred_provider": "auto",  # auto | groq | gemini | grok | openai
        "language_pref": "auto",       # auto | id | en
        "keys": {},
        "models": {},
    }


def _resolve_provider_key(provider: str, settings: dict[str, Any] | None = None) -> str:
    del settings  # API keys are read strictly from environment variables (.env)
    for env_name in PROVIDERS[provider]["env_keys"]:
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    return ""


def get_public_settings() -> dict[str, Any]:
    """Safe settings snapshot for frontend (never exposes raw API keys!)."""
    s = load_raw_settings()
    providers_out = {}
    any_configured = False
    for pid, meta in PROVIDERS.items():
        key = _resolve_provider_key(pid, s)
        has_key = bool(key)
        if has_key:
            any_configured = True
        providers_out[pid] = {
            "id": pid,
            "label": meta["label"],
            "has_key": has_key,
            "masked_key": _mask_key(key) if has_key else "",
            "model": s.get("models", {}).get(pid) or meta["default_model"],
            "default_model": meta["default_model"],
            "key_hint": meta["key_hint"],
            "get_key_url": meta["get_key_url"],
        }
    return {
        "preferred_provider": s.get("preferred_provider", "auto"),
        "language_pref": s.get("language_pref", "auto"),
        "any_configured": any_configured,
        "providers": providers_out,
    }


def _candidate_providers(settings: dict[str, Any]) -> list[tuple[str, str, str]]:
    pref = settings.get("preferred_provider", "auto")
    default_order = ("groq", "gemini", "grok", "openai")
    order = [pref] + [p for p in default_order if p != pref] if pref in PROVIDERS else list(default_order)
    out: list[tuple[str, str, str]] = []
    for pid in order:
        key = _resolve_provider_key(pid, settings)
        if key:
            model = settings.get("models", {}).get(pid) or PROVIDERS[pid]["default_model"]
            out.append((pid, key, model))
    return out


def _sample_document_text(text: str, max_chars: int = 16000) -> str:
    """Keep diverse slices across the entire PDF/document instead of truncating to page 1 only."""
    cleaned = re.sub(r"[ \t]+", " ", text).strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    if len(cleaned) <= max_chars:
        return cleaned
    # Take beginning + evenly spaced middle sections + end so whole PDF is represented
    part = max_chars // 4
    n = len(cleaned)
    slices = [
        cleaned[:part],
        cleaned[int(n * 0.30): int(n * 0.30) + part],
        cleaned[int(n * 0.60): int(n * 0.60) + part],
        cleaned[max(0, n - part):],
    ]
    return "\n\n[...]\n\n".join(slices)


def _extract_json_payload(raw_text: str) -> dict[str, Any]:
    s = raw_text.strip()
    # Strip markdown code fences if present
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.I)
    s = re.sub(r"\s*```$", "", s)
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        s = s[start: end + 1]
    return json.loads(s)


def _get_cached_client(provider: str, api_key: str, base_url: str = ""):
    cache_key = (provider, api_key, base_url)
    with _CLIENT_LOCK:
        client = _CLIENT_CACHE.get(cache_key)
        if client is not None:
            return client
        if provider == "gemini":
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=20000))
        elif provider == "groq":
            from groq import Groq

            client = Groq(api_key=api_key, timeout=20.0)
        else:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, base_url=base_url, timeout=20.0) if base_url else OpenAI(api_key=api_key, timeout=20.0)
        _CLIENT_CACHE[cache_key] = client
        return client


def _call_gemini(api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    from google.genai import types

    client = _get_cached_client("gemini", api_key)
    models_to_try = [model] + [m for m in PROVIDERS["gemini"]["fallback_models"] if m != model]
    last_err: Exception | None = None
    for m in models_to_try:
        try:
            resp = client.models.generate_content(
                model=m,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.55,
                    response_mime_type="application/json",
                ),
            )
            if resp.text:
                return resp.text
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Gemini error: {last_err}")


def _call_groq(api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    client = _get_cached_client("groq", api_key)
    models_to_try = [model] + [m for m in PROVIDERS["groq"]["fallback_models"] if m != model]
    last_err: Exception | None = None
    for m in models_to_try:
        try:
            resp = client.chat.completions.create(
                model=m,
                temperature=0.55,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            content = resp.choices[0].message.content or ""
            if content:
                return content
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Groq error: {last_err}")


def _call_openai_compat(api_key: str, model: str, system_prompt: str, user_prompt: str, base_url: str | None = None, fallbacks: list[str] | None = None) -> str:
    client = _get_cached_client("openai_compat", api_key, base_url or "")
    models_to_try = [model] + [m for m in (fallbacks or []) if m != model]
    last_err: Exception | None = None
    for m in models_to_try:
        try:
            kwargs: dict[str, Any] = {
                "model": m,
                "temperature": 0.55,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            # OpenAI supports json_object cleanly; some xAI models support it too
            try:
                resp = client.chat.completions.create(response_format={"type": "json_object"}, **kwargs)
            except Exception:
                resp = client.chat.completions.create(**kwargs)
            content = resp.choices[0].message.content or ""
            if content:
                return content
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"API error: {last_err}")


def _invoke_provider(provider: str, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    if provider == "gemini":
        return _call_gemini(api_key, model, system_prompt, user_prompt)
    if provider == "groq":
        return _call_groq(api_key, model, system_prompt, user_prompt)
    if provider == "grok":
        return _call_openai_compat(
            api_key, model, system_prompt, user_prompt,
            base_url=PROVIDERS["grok"]["base_url"],
            fallbacks=PROVIDERS["grok"]["fallback_models"],
        )
    return _call_openai_compat(
        api_key, model, system_prompt, user_prompt,
        fallbacks=PROVIDERS["openai"]["fallback_models"],
    )


def generate_mcq_with_llm(
    material_text: str,
    topic_hint: str,
    difficulty: str = "sedang",
    count: int = 10,
    round_number: int = 1,
    avoid_questions: list[str] | None = None,
    weak_concepts: list[dict[str, str]] | None = None,
    language_override: str | None = None,
    custom_instruction: str | None = None,
    nlp_engine: Any | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Generate `count` context-aware, high-quality MCQs strictly grounded in `material_text`.
    Returns (questions_list, meta_info). Raises RuntimeError if no API key works.
    """
    settings = load_raw_settings()
    candidates = _candidate_providers(settings)
    if not candidates:
        raise RuntimeError("NO_API_KEY")

    lang_pref = (language_override or settings.get("language_pref", "auto")).lower()
    # Also respect explicit language requests inside custom_instruction
    if custom_instruction:
        ci_low = custom_instruction.lower()
        if any(p in ci_low for p in ("bahasa indonesia", "b. indonesia", "pakai indo", "pake indo", "in indonesian", "ke indonesia")):
            lang_pref = "id"
        elif any(p in ci_low for p in ("bahasa inggris", "b. inggris", "pakai inggris", "pake inggris", "in english", "english version", "ke inggris")):
            lang_pref = "en"

    detected_lang = detect_material_language(material_text)
    target_lang = detected_lang if lang_pref == "auto" else lang_pref

    excerpt = _sample_document_text(material_text, max_chars=16000)

    extra_block = ""
    if custom_instruction and custom_instruction.strip():
        extra_block = (
            f"\n\nAdditional user request (follow faithfully while staying grounded in the material): {custom_instruction.strip()}"
            if target_lang == "en"
            else f"\n\nPermintaan tambahan dari pengguna (ikuti dengan tetap berdasar materi): {custom_instruction.strip()}"
        )

    diff_guide_id = {
        "mudah": "Fokus pada pemahaman dasar, definisi inti, dan fakta utama dari materi (C1–C2).",
        "sedang": "Fokus pada hubungan antar konsep, fungsi, sebab-akibat, dan contoh penerapan (C2–C3).",
        "sulit": "Fokus pada analisis mendalam, penalaran skenario, perbandingan konsep, dan pengecualian halus yang masih 100% berdasar materi (C3–C4).",
    }
    diff_guide_en = {
        "mudah": "Focus on core definitions, key facts, and foundational comprehension from the material (C1–C2).",
        "sedang": "Focus on relationships between concepts, functions, cause-and-effect, and practical examples (C2–C3).",
        "sulit": "Focus on deep analysis, scenario reasoning, comparisons, and subtle distinctions strictly grounded in the material (C3–C4).",
    }

    avoid_block = ""
    if avoid_questions:
        listed = "\n".join(f"- {q}" for q in avoid_questions[:12])
        if target_lang == "en":
            avoid_block = f"\n\nIMPORTANT: Do NOT repeat or closely rephrase these previous questions; test fresh angles:\n{listed}"
        else:
            avoid_block = f"\n\nPENTING: JANGAN ulangi atau tulis ulang terlalu mirip pertanyaan berikut; buat sudut pandang baru:\n{listed}"

    weak_block = ""
    if weak_concepts:
        w_lines = []
        for wc in weak_concepts[:8]:
            c_lbl = wc.get("concept") or "Konsep"
            prev_q = wc.get("question", "")
            wrong_pick = wc.get("selected", "")
            right_ans = wc.get("correct_answer", "")
            if target_lang == "en":
                w_lines.append(f"- Concept: {c_lbl} (missed '{prev_q}': picked '{wrong_pick}' instead of '{right_ans}')")
            else:
                w_lines.append(f"- Konsep: {c_lbl} (sebelumnya keliru pada '{prev_q}': memilih '{wrong_pick}', seharusnya '{right_ans}')")
        w_joined = "\n".join(w_lines)
        if target_lang == "en":
            weak_block = (
                "\n\nREMEDIAL FOCUS (based on previous quiz mistakes):\n"
                "Prioritize testing these exact weak concepts with BRAND-NEW question wording, scenarios, or angles so the student genuinely masters them instead of memorizing:\n"
                f"{w_joined}"
            )
        else:
            weak_block = (
                "\n\nFOKUS REMEDIAL (berdasarkan kesalahan kuis sebelumnya):\n"
                "Prioritaskan menguji konsep yang masih keliru berikut menggunakan sudut pandang, skenario, atau kalimat pertanyaan yang BENAR-BENAR BARU agar pengguna benar-benar paham, bukan sekadar menghafal:\n"
                f"{w_joined}"
            )

    if target_lang == "en":
        system_prompt = (
            "You are an expert university educator and exam item writer. "
            "Write crystal-clear, natural, context-aware multiple-choice questions strictly grounded in the provided study material. "
            "Never use lazy fill-in-the-blank templates or generic jokes. Every distractor must be plausible, similar in length and tone, and related to the same subject. "
            "Always respond with VALID JSON only."
        )
        user_prompt = f"""Create exactly {count} UNIQUE multiple-choice questions in natural ENGLISH strictly from the material below.

Topic: {topic_hint}
Target difficulty: {difficulty.upper()}, {diff_guide_en.get(difficulty, diff_guide_en['sedang'])}
Round: #{round_number}{weak_block}{avoid_block}{extra_block}

Rules:
1. Every question MUST be answerable ONLY from the provided material (zero hallucinations, zero off-topic facts).
2. Cover diverse parts/concepts across the entire text.
3. Each question must have EXACTLY 4 distinct options, similar in length and style. No "All of the above" / "None of the above".
4. `correct_answer` MUST match one of the 4 strings in `options` verbatim.
5. Keep questions concise, clear, and engaging.

Output JSON schema:
{{
  "topic_title": "Short clean title",
  "questions": [
    {{
      "question": "Clear context-aware question ending with ?",
      "options": ["Option 1", "Option 2", "Option 3", "Option 4"],
      "correct_answer": "Exact text of the right option",
      "concept": "Short 2-3 word concept tag",
      "bloom_level": "C1-Mengingat | C2-Memahami | C3-Menerapkan | C4-Menganalisis",
      "evidence": "Short exact quote/fact from the material",
      "explanation": "Clear 2-sentence explanation of why correct_answer is right"
    }}
  ]
}}

STUDY MATERIAL:
\"\"\"
{excerpt}
\"\"\""""
    else:
        system_prompt = (
            "Kamu adalah dosen dan pembuat soal ujian profesional berbahasa Indonesia. "
            "Buat soal pilihan ganda yang benar-benar memahami konteks, alami, jernih, dan 100% bersumber dari materi yang diberikan. "
            "DILARANG membuat soal rumpang/cloze kaku, DILARANG copy-paste definisi panjang ke dalam pertanyaan, dan DILARANG out-of-topic. "
            "Jika materi mencampurkan istilah teknis bahasa Inggris (mis. Machine Learning, Neural Network, API), pertahankan istilah teknis tersebut secara alami dalam kalimat Bahasa Indonesia. "
            "Keempat opsi jawaban (A–D) harus masuk akal, setara panjang & gaya bahasanya, dan tidak mudah ditebak. "
            "Selalu balas HANYA dengan JSON valid."
        )
        user_prompt = f"""Buat tepat {count} soal pilihan ganda yang UNIK dan berkualitas tinggi dalam BAHASA INDONESIA alami berdasarkan materi di bawah ini.

Topik: {topic_hint}
Target tingkat kesulitan: {difficulty.upper()}, {diff_guide_id.get(difficulty, diff_guide_id['sedang'])}
Ronde tes: #{round_number}{weak_block}{avoid_block}{extra_block}

Aturan wajib:
1. Setiap soal WAJIB berdasarkan isi materi di bawah (jangan mengarang fakta di luar materi).
2. Cakup berbagai konsep berbeda di seluruh isi dokumen (bukan hanya paragraf awal).
3. Setiap soal wajib memiliki TEPAT 4 opsi berbeda yang masuk akal dan setara panjangnya. Hindari opsi "Semua jawaban benar" / "Tidak ada yang benar".
4. Nilai `correct_answer` HARUS sama persis dengan salah satu string di `options`.
5. Bahasa pertanyaan ringkas, jelas, seperti soal kuis Quizizz/ujian kampus yang enak dibaca.

Format JSON:
{{
  "topic_title": "Judul singkat materi",
  "questions": [
    {{
      "question": "Pertanyaan jelas dan kontekstual?",
      "options": ["Opsi 1", "Opsi 2", "Opsi 3", "Opsi 4"],
      "correct_answer": "Teks persis opsi yang benar",
      "concept": "Label konsep 2-3 kata",
      "bloom_level": "C1-Mengingat | C2-Memahami | C3-Menerapkan | C4-Menganalisis",
      "evidence": "Kutipan/fakta singkat dari materi",
      "explanation": "Penjelasan 2 kalimat mengapa correct_answer benar"
    }}
  ]
}}

MATERI BELAJAR:
\"\"\"
{excerpt}
\"\"\""""

    errors: list[str] = []
    for pid, api_key, model in candidates:
        try:
            raw_reply = _invoke_provider(pid, api_key, model, system_prompt, user_prompt)
            parsed = _extract_json_payload(raw_reply)
            raw_qs = parsed.get("questions") or []
            clean_title = str(parsed.get("topic_title") or topic_hint).strip()[:60] or topic_hint

            validated: list[dict[str, Any]] = []
            seen_q: set[str] = set()
            for item in raw_qs:
                q_text = re.sub(r"\s+", " ", str(item.get("question", ""))).strip()
                opts = [re.sub(r"\s+", " ", str(o)).strip() for o in (item.get("options") or []) if str(o).strip()]
                # Deduplicate options while preserving order
                dedup_opts: list[str] = []
                seen_o: set[str] = set()
                for o in opts:
                    if o.lower() not in seen_o:
                        seen_o.add(o.lower())
                        dedup_opts.append(o)
                gold = re.sub(r"\s+", " ", str(item.get("correct_answer", ""))).strip()
                if not q_text or len(dedup_opts) < 4 or not gold or q_text.lower() in seen_q:
                    continue
                # Match gold case-insensitively to exact option string
                matched_gold = next((o for o in dedup_opts[:4] if o.lower() == gold.lower()), None)
                if not matched_gold:
                    # Sometimes LLM omits trailing punctuation -> fuzzy match by prefix/inclusion
                    matched_gold = next((o for o in dedup_opts[:4] if gold.lower() in o.lower() or o.lower() in gold.lower()), None)
                if not matched_gold:
                    continue
                final_opts = dedup_opts[:4]
                random.shuffle(final_opts)
                seen_q.add(q_text.lower())

                # Hybrid NLP: score generated question difficulty using our trained local model!
                evidence = str(item.get("evidence", "")).strip()
                pred_diff = difficulty
                if nlp_engine is not None:
                    try:
                        pred_diff, _ = nlp_engine.predict_difficulty(q_text, matched_gold, evidence or excerpt[:500])
                    except Exception:
                        pred_diff = difficulty

                validated.append({
                    "id": f"llm_{pid}_r{round_number}_{len(validated) + 1}",
                    "topic_label": clean_title,
                    "concept_label": str(item.get("concept") or clean_title)[:40],
                    "question": q_text,
                    "options": final_opts,
                    "correct_answer": matched_gold,
                    "all_answers": [matched_gold],
                    "context": evidence or excerpt[:350],
                    "ans_sentence": evidence,
                    "explanation": str(item.get("explanation") or evidence or "").strip(),
                    "difficulty": pred_diff,
                    "wh_type": _guess_wh(q_text, target_lang),
                    "bloom_level": str(item.get("bloom_level") or "C2-Memahami")[:20],
                })
                if len(validated) >= count:
                    break

            min_ok = max(1, min(3, count))
            if len(validated) >= min_ok:
                random.shuffle(validated)
                for idx, qv in enumerate(validated, start=1):
                    qv["number"] = idx
                    qv["total"] = len(validated)
                return validated, {
                    "provider": pid,
                    "model": model,
                    "language": target_lang,
                    "detected_language": detected_lang,
                    "topic_title": clean_title,
                }
            errors.append(f"{pid}: respons JSON menghasilkan kurang dari {min_ok} soal valid.")
        except Exception as exc:
            errors.append(f"{pid}: {str(exc)[:180]}")

    raise RuntimeError(" | ".join(errors) or "Semua provider LLM gagal menghasilkan soal.")


def _invoke_provider_text(provider: str, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    """Plain conversational call (non-JSON mode) for natural Indonesian/English tutor replies."""
    if provider == "gemini":
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=18000))
        last_err = None
        for m in [model] + [x for x in PROVIDERS["gemini"]["fallback_models"] if x != model]:
            try:
                resp = client.models.generate_content(
                    model=m,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(system_instruction=system_prompt, temperature=0.7),
                )
                if resp.text:
                    return resp.text.strip()
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"Gemini chat error: {last_err}")

    if provider == "groq":
        from groq import Groq
        client = Groq(api_key=api_key, timeout=18.0)
        last_err = None
        for m in [model] + [x for x in PROVIDERS["groq"]["fallback_models"] if x != model]:
            try:
                resp = client.chat.completions.create(
                    model=m,
                    temperature=0.7,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                txt = (resp.choices[0].message.content or "").strip()
                if txt:
                    return txt
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"Groq chat error: {last_err}")

    from openai import OpenAI
    base_url = PROVIDERS["grok"]["base_url"] if provider == "grok" else None
    fallbacks = PROVIDERS[provider]["fallback_models"]
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=18.0) if base_url else OpenAI(api_key=api_key, timeout=18.0)
    last_err = None
    for m in [model] + [x for x in fallbacks if x != model]:
        try:
            resp = client.chat.completions.create(
                model=m,
                temperature=0.7,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            txt = (resp.choices[0].message.content or "").strip()
            if txt:
                return txt
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"API chat error: {last_err}")


def chat_with_guardrail(
    user_message: str,
    user_name: str | None = None,
    topic_label: str | None = None,
    material_excerpt: str = "",
    active_question: str | None = None,
    active_options: list[str] | None = None,
    active_answer_secret: str | None = None,
    quiz_is_active: bool = False,
    last_quiz_summary: str = "",
) -> str:
    """
    Answer user questions/requests naturally via configured LLM with automatic failover.
    Enforces strict ANTI-CHEATING guardrail while a test is active: NEVER reveal the answer
    or solve the active quiz item directly, while still answering conceptual/meta requests helpfully!
    """
    settings = load_raw_settings()
    candidates = _candidate_providers(settings)
    if not candidates:
        raise RuntimeError("NO_API_KEY")

    first_name = (user_name or "").strip().split()[0] if user_name else ""
    name_hint = f'Nama panggilan pengguna: "{first_name}". Sapa dengan namanya secara natural bila cocok (mis. saat menyapa atau menyemangati), tidak perlu diulang di setiap kalimat.' if first_name else ""

    exam_block = ""
    if quiz_is_active and active_question:
        opts_text = ", ".join(active_options or [])
        exam_block = f"""
ATURAN KETAT SAAT TES SEDANG BERLANGSUNG:
- Pengguna sedang mengerjakan soal aktif berikut:
  "{active_question}" (pilihan: {opts_text})
- DILARANG membocorkan, menghitungkan hasil akhirnya, menyebut huruf opsi yang benar, atau mengonfirmasi/membantah tebakan untuk soal aktif tersebut.
- (Kunci rahasia yang TIDAK BOLEH disebut dalam bentuk apa pun, TERMASUK tidak boleh dipakai sebagai contoh saat merangkum materi: "{active_answer_secret or ''}")
- Saat menjelaskan atau merangkum materi ketika soal masih aktif, gunakan analogi atau contoh LAIN yang berbeda dari isi opsi di atas agar jawaban soal aktif tidak ikut terbocor!
- Jika pengguna meminta kunci jawaban / hasil hitungan soal aktif / bocoran opsi, tolak dengan santai dan sopan (contoh: "Untuk soal yang lagi dikerjakan, aku belum bisa kasih jawabannya dulu ya. Coba pilih salah satu opsi dulu, nanti setelah selesai pembahasannya langsung kebuka.").
- Jika pengguna bertanya konsep umum, meminta penjelasan materi, atau permintaan wajar lainnya, jawab dengan santai, sopan, dan jelas.
"""

    mat_block = ""
    if material_excerpt:
        mat_block = f"\n\nKonteks materi saat ini ({topic_label or 'Materi'}):\n{material_excerpt[:4500]}"
    if last_quiz_summary:
        mat_block += f"\n\nRingkasan hasil kuis terakhir pengguna:\n{last_quiz_summary}"

    system_prompt = (
        "Kamu adalah Noet, teman belajar yang santai, sopan, hangat, dan cerdas. "
        "Gunakan bahasa Indonesia yang natural dan sesuai KBBI bila pengguna berbahasa Indonesia, "
        "atau bahasa Inggris yang santai dan sopan bila pengguna berbahasa Inggris. "
        "Hindari kalimat kaku atau terasa seperti template, jangan gunakan tanda pisah panjang (em-dash), "
        "dan jangan pernah menyebut nama model AI, API key, atau istilah teknis internal seperti TF-IDF/SQuAD. "
        f"Buat jawaban ringkas, enak dibaca, maksimal 1 paragraf pendek atau beberapa poin singkat. {name_hint}"
        + exam_block
    )
    user_prompt = f"Pesan pengguna: {user_message}{mat_block}"

    last_err = None
    for pid, key, model in candidates:
        try:
            reply = _invoke_provider_text(pid, key, model, system_prompt, user_prompt)
            # Clean any em-dash or spaced en-dash just in case LLM outputs one
            reply = reply.replace(" — ", ", ").replace("—", ", ").replace(" – ", ", ")
            # Final safety net: if exam is active and reply literally leaks exact numeric/answer secret, redact!
            if quiz_is_active and active_answer_secret:
                sec = active_answer_secret.strip()
                if len(sec) >= 2 and re.search(rf"(?<!\w){re.escape(sec)}(?!\w)", reply, flags=re.I):
                    if re.search(r"\b(jawab|kunci|benar|hasil|pilihan|opsi|hitung|berap|which|answer|correct|solution|a|b|c|d)\b", user_message.lower()):
                        who = f" {first_name}" if first_name else ""
                        return f"Maaf ya{who}, untuk soal yang lagi dikerjakan aku belum bisa kasih bocoran jawabannya dulu. Coba pilih salah satu opsi dulu, nanti di akhir nilai dan pembahasannya langsung kelihatan."
            return reply
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"LLM chat failed: {last_err}")


def explain_quiz_item(
    question: str,
    options: list[str],
    user_answer: str,
    correct_answer: str,
    is_correct: bool,
    evidence: str = "",
    material_excerpt: str = "",
    language: str = "id",
) -> dict[str, str]:
    """
    Generate a personalized, educational explanation for ONE finished quiz question:
      - why_wrong: explains specifically why the user's chosen answer is wrong (if wrong)
      - why_correct: explains clearly why the correct answer is right (with reasoning/formula!)
      - takeaway: 1 short tip to remember next time
    """
    settings = load_raw_settings()
    candidates = _candidate_providers(settings)
    if not candidates:
        # Clean offline fallback
        return {
            "why_wrong": "" if is_correct else f"Pilihan \"{user_answer}\" belum sesuai dengan fakta/konsep utama pada pertanyaan ini.",
            "why_correct": evidence or f"Jawaban yang tepat adalah \"{correct_answer}\".",
            "takeaway": "Cocokkan kembali kata kunci pertanyaan dengan konsep intinya di catatanmu.",
        }

    # Auto-detect language from question if needed
    lang = "en" if (language == "en" or detect_material_language(question) == "en" and language == "auto") else "id"
    opts_str = "\n".join(f"- {o}" for o in options) if options else "(tidak ada daftar opsi)"
    ctx_str = (evidence or material_excerpt[:1800] or "").strip()

    if lang == "en":
        system_prompt = (
            "You are a warm, crystal-clear university tutor. Explain a completed multiple-choice quiz question "
            "concisely and accurately. Always respond with VALID JSON only."
        )
        user_prompt = f"""Explain this quiz result to the student in clear ENGLISH:

Question: {question}
Options:
{opts_str}
Student chose: {user_answer} ({'CORRECT' if is_correct else 'WRONG'})
Correct answer: {correct_answer}
Reference context: {ctx_str}

Return JSON only:
{{
  "why_wrong": "{'' if is_correct else 'Explain clearly in 1-2 sentences why the student choice is incorrect and how it differs from the right answer.'}",
  "why_correct": "Explain clearly in 2-3 sentences why the correct answer is right (include the formula/calculation or core reasoning if applicable).",
  "takeaway": "One short sentence tip to remember this concept easily."
}}"""
    else:
        system_prompt = (
            "Kamu adalah tutor kuliah yang ramah, jelas, dan mudah dipahami. "
            "Jelaskan pembahasan soal pilihan ganda yang sudah selesai dikerjakan secara akurat dan edukatif. "
            "Selalu balas HANYA dengan JSON valid dalam Bahasa Indonesia alami."
        )
        user_prompt = f"""Berikan pembahasan lengkap untuk hasil soal berikut dalam BAHASA INDONESIA yang jernih dan mudah dipahami:

Pertanyaan: {question}
Opsi pilihan:
{opts_str}
Jawaban user: {user_answer} ({'BENAR' if is_correct else 'SALAH'})
Jawaban benar: {correct_answer}
Referensi materi: {ctx_str}

Balas HANYA dalam format JSON berikut:
{{
  "why_wrong": "{'' if is_correct else 'Jelaskan secara spesifik 1-2 kalimat mengapa pilihan user kurang tepat dan apa bedanya dengan konsep yang benar.'}",
  "why_correct": "Jelaskan 2-3 kalimat mengapa jawaban benar tersebut tepat (sertakan langkah rumus/hitung atau alasan logis jika ada).",
  "takeaway": "Satu kalimat tips singkat agar konsep ini mudah diingat."
}}"""

    for pid, api_key, model in candidates:
        try:
            raw = _invoke_provider(pid, api_key, model, system_prompt, user_prompt)
            data = _extract_json_payload(raw)
            why_correct = str(data.get("why_correct") or "").strip()
            if why_correct:
                def _clean_dash(s: str) -> str:
                    return s.replace(" — ", ", ").replace("—", ", ").strip()
                return {
                    "why_wrong": "" if is_correct else _clean_dash(str(data.get("why_wrong") or "")),
                    "why_correct": _clean_dash(why_correct),
                    "takeaway": _clean_dash(str(data.get("takeaway") or "")),
                }
        except Exception:
            continue

    return {
        "why_wrong": "" if is_correct else f"Pilihan \"{user_answer}\" kurang tepat dibanding \"{correct_answer}\".",
        "why_correct": evidence or f"Jawaban yang tepat adalah \"{correct_answer}\".",
        "takeaway": "Pahami kembali perbedaan antar konsep yang muncul di opsi jawaban.",
    }


def test_provider_connection(provider: str, api_key: str | None = None, model: str | None = None) -> dict[str, Any]:
    if provider not in PROVIDERS:
        raise ValueError("Provider tidak dikenal.")
    s = load_raw_settings()
    key = (api_key or "").strip() or _resolve_provider_key(provider, s)
    if not key:
        raise ValueError(f"API key untuk {PROVIDERS[provider]['label']} belum diisi.")
    chosen_model = (model or "").strip() or s.get("models", {}).get(provider) or PROVIDERS[provider]["default_model"]
    reply = _invoke_provider(
        provider,
        key,
        chosen_model,
        "Reply strictly with JSON: {\"ok\": true, \"msg\": \"connected\"}",
        "Test connection.",
    )
    return {"ok": True, "provider": provider, "model": chosen_model, "preview": reply[:120]}


def _guess_wh(q: str, lang: str) -> str:
    ql = q.lower()
    if lang == "en":
        if ql.startswith("who") or " who " in ql:
            return "Who"
        if ql.startswith("when") or "year" in ql:
            return "When"
        if ql.startswith("where"):
            return "Where"
        if ql.startswith("why"):
            return "Why"
        if ql.startswith("how"):
            return "How"
        return "What"
    if re.search(r"\b(siapa|siapakah)\b", ql):
        return "Siapa"
    if re.search(r"\b(kapan|tahun berapa)\b", ql):
        return "Kapan"
    if re.search(r"\b(di\s?mana|dimana)\b", ql):
        return "Di mana"
    if re.search(r"\b(mengapa|kenapa)\b", ql):
        return "Mengapa"
    if re.search(r"\b(bagaimana)\b", ql):
        return "Bagaimana"
    if re.search(r"\b(berapa)\b", ql):
        return "Berapa"
    return "Apa"

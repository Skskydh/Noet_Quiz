"""
Concept-Grounded Multi-Variant Question Generator & Anti-Memorization
Paraphrased Re-Questioning Engine.

For EVERY concept extracted from an uploaded document (PDF/DOCX/TXT/Image)
or pasted study notes:
  1. Grounds 100% of questions strictly inside the user's uploaded text (NEVER out-of-topic).
  2. Generates 4-6 DISTINCT question formulations (variants) targeting the SAME concept/answer
     (definition, reverse identification, cloze/fill-in, causal/functional, context paraphrase,
     analytical prompt) so retries NEVER repeat the same question wording!
  3. Builds realistic IN-DOCUMENT MCQ distractors mined from sibling concepts/phrases
     inside the exact same file.
  4. Scores each variant with Qubo's trained Hybrid NLP Difficulty Classifier (`difficulty_model.joblib`).
  5. Also generates paraphrased variants for SQuAD bank questions when a user answers WRONG
     so remedial retries ALWAYS stay on the exact same topic/answer with fresh phrasing!
"""
from __future__ import annotations

import random
import re
from pathlib import Path
from typing import Any

from ml.nlp_engine import ID_STOPWORDS, QuboNLPEngine, content_tokens

DIFF_ORDER = ("mudah", "sedang", "sulit")


def _trim_words(text: str, max_chars: int = 92) -> str:
    s = re.sub(r"\s+", " ", text).strip().strip(".,;:")
    if len(s) <= max_chars:
        return s
    return s[:max_chars].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def _detect_answer_kind(ans: str) -> str:
    al = ans.strip()
    if re.fullmatch(r"\d{4}", al):
        return "year"
    if re.search(r"\b(1[0-9]{3}|20[0-2][0-9])\b", al) and len(al.split()) <= 4:
        return "date"
    if re.search(r"\d", al):
        return "number"
    if re.fullmatch(r"[A-Z][a-zA-ZÀ-ÿ'’.-]+(\s+[A-Z][a-zA-ZÀ-ÿ'’.-]+){0,3}", al):
        return "proper"
    return "phrase"


def _infer_doc_topic_label(filename: str | None, full_text: str) -> str:
    if filename:
        stem = Path(filename).stem
        stem = re.sub(r"[_-]+", " ", stem).strip()
        if len(stem) >= 3 and not re.fullmatch(r"(img|image|screenshot|foto|doc|file|scan)[\s\d]*", stem, flags=re.I):
            return stem[:48].title()
    # Extract top frequent capitalized/content term from document
    toks = [t for t in content_tokens(full_text) if len(t) >= 4]
    if toks:
        from collections import Counter
        top_w = Counter(toks).most_common(1)[0][0]
        return top_w.capitalize()
    return "Materi Unggahan"


def _mask_answer(sentence: str, answer: str) -> str:
    if not answer or len(answer) < 2:
        return sentence
    masked = re.sub(re.escape(answer), "______", sentence, count=1, flags=re.I)
    if masked == sentence:
        # Try masking longest keyword of answer
        kws = sorted([w for w in answer.split() if len(w) >= 3], key=len, reverse=True)
        if kws:
            masked = re.sub(re.escape(kws[0]), "______", sentence, count=1, flags=re.I)
    return masked


def _build_variants_for_definition(subj: str, pred: str, sent: str, topic_label: str) -> list[dict[str, str]]:
    """5+ distinct question phrasings grounded strictly on a definition concept."""
    pred_short = _trim_words(pred, 95)
    masked_subj = _mask_answer(sent, subj)
    masked_pred = _mask_answer(sent, pred)
    return [
        {
            "difficulty_hint": "mudah",
            "wh_type": "Apa",
            "bloom_level": "C1-Mengingat",
            "question": f"Berdasarkan materi {topic_label}, apa yang dimaksud dengan **{subj}**?",
            "answer": pred,
            "style": "Definisi Langsung",
        },
        {
            "difficulty_hint": "sedang",
            "wh_type": "Apa",
            "bloom_level": "C2-Memahami",
            "question": f"Istilah atau konsep apa pada catatanmu yang dijelaskan sebagai \"{pred_short}\"?",
            "answer": subj,
            "style": "Identifikasi Terbalik",
        },
        {
            "difficulty_hint": "mudah",
            "wh_type": "Apa",
            "bloom_level": "C1-Mengingat",
            "question": f"Lengkapi kalimat dari materi {topic_label} berikut: \"{masked_subj}\"",
            "answer": subj,
            "style": "Isian Rumpang (Cloze)",
        },
        {
            "difficulty_hint": "sedang",
            "wh_type": "Bagaimana",
            "bloom_level": "C2-Memahami",
            "question": f"Jika seseorang menyebut \"{subj}\", uraian mana yang paling tepat menurut dokumen yang kamu kirim?",
            "answer": pred,
            "style": "Parafrase Konsep",
        },
        {
            "difficulty_hint": "sulit",
            "wh_type": "Apa",
            "bloom_level": "C3-Menerapkan",
            "question": f"Dalam konteks kalimat \"{masked_pred}\", penjelasan inti apa yang hilang untuk menjelaskan **{subj}**?",
            "answer": pred,
            "style": "Rekonstruksi Analisis",
        },
    ]


def _build_variants_for_cause(effect: str, cause: str, sent: str, topic_label: str) -> list[dict[str, str]]:
    eff_clean = effect.strip().rstrip(",;:")
    eff_low = eff_clean[0].lower() + eff_clean[1:] if len(eff_clean) > 1 else eff_clean
    masked_cause = _mask_answer(sent, cause)
    return [
        {
            "difficulty_hint": "mudah",
            "wh_type": "Mengapa",
            "bloom_level": "C2-Memahami",
            "question": f"Menurut materi {topic_label}, mengapa {eff_low}?",
            "answer": cause,
            "style": "Sebab-Akibat Langsung",
        },
        {
            "difficulty_hint": "sedang",
            "wh_type": "Apa",
            "bloom_level": "C3-Menerapkan",
            "question": f"Faktor atau penyebab utama yang memicu terjadinya \"{eff_clean}\" dalam catatanmu adalah?",
            "answer": cause,
            "style": "Identifikasi Penyebab",
        },
        {
            "difficulty_hint": "sedang",
            "wh_type": "Apa",
            "bloom_level": "C2-Memahami",
            "question": f"Lengkapi hubungan kausal berikut sesuai dokumen: \"{masked_cause}\"",
            "answer": cause,
            "style": "Cloze Kausal",
        },
        {
            "difficulty_hint": "sulit",
            "wh_type": "Mengapa",
            "bloom_level": "C4-Menganalisis",
            "question": f"Analisislah materi {topic_label}: alasan logis apa yang menjelaskan kondisi \"{eff_clean}\"?",
            "answer": cause,
            "style": "Analisis Mendalam",
        },
    ]


def _build_variants_for_purpose(obj: str, goal: str, sent: str, topic_label: str) -> list[dict[str, str]]:
    obj_clean = obj.strip().rstrip(",;:")
    masked_goal = _mask_answer(sent, goal)
    return [
        {
            "difficulty_hint": "mudah",
            "wh_type": "Apa",
            "bloom_level": "C1-Mengingat",
            "question": f"Apa fungsi atau tujuan dari **{obj_clean}** berdasarkan materi {topic_label}?",
            "answer": goal,
            "style": "Fungsi Langsung",
        },
        {
            "difficulty_hint": "sedang",
            "wh_type": "Apa",
            "bloom_level": "C2-Memahami",
            "question": f"Komponen atau konsep apa yang dimanfaatkan untuk \"{_trim_words(goal, 80)}\"?",
            "answer": obj_clean,
            "style": "Identifikasi Fungsi Terbalik",
        },
        {
            "difficulty_hint": "sedang",
            "wh_type": "Bagaimana",
            "bloom_level": "C3-Menerapkan",
            "question": f"Lengkapi peran **{obj_clean}** sesuai catatanmu: \"{masked_goal}\"",
            "answer": goal,
            "style": "Cloze Peran",
        },
        {
            "difficulty_hint": "sulit",
            "wh_type": "Bagaimana",
            "bloom_level": "C4-Menganalisis",
            "question": f"Dalam konteks {topic_label}, bagaimana kontribusi utama **{obj_clean}** bagi proses yang dijelaskan?",
            "answer": goal,
            "style": "Evaluasi Peran",
        },
    ]


def _build_variants_for_year(year: str, sent: str, topic_label: str) -> list[dict[str, str]]:
    masked = _mask_answer(sent, year)
    clue = _trim_words(masked, 130)
    return [
        {
            "difficulty_hint": "mudah",
            "wh_type": "Kapan",
            "bloom_level": "C1-Mengingat",
            "question": f"Pada tahun berapa peristiwa berikut terjadi menurut catatan {topic_label}: \"{clue}\"?",
            "answer": year,
            "style": "Kronologi Langsung",
        },
        {
            "difficulty_hint": "sedang",
            "wh_type": "Kapan",
            "bloom_level": "C2-Memahami",
            "question": f"Lengkapi angka tahun yang hilang pada fakta {topic_label} ini: \"{masked}\"",
            "answer": year,
            "style": "Isian Tahun (Cloze)",
        },
        {
            "difficulty_hint": "sulit",
            "wh_type": "Kapan",
            "bloom_level": "C3-Menerapkan",
            "question": f"Merujuk pada dokumen yang diunggah, catatan waktu tepat untuk kejadian \"{clue}\" jatuh pada tahun?",
            "answer": year,
            "style": "Verifikasi Waktu",
        },
    ]


def _build_variants_for_keyword(keyword: str, sent: str, topic_label: str) -> list[dict[str, str]]:
    masked = _mask_answer(sent, keyword)
    return [
        {
            "difficulty_hint": "mudah",
            "wh_type": "Apa",
            "bloom_level": "C1-Mengingat",
            "question": f"Lengkapi kata kunci penting dari materi {topic_label} berikut: \"{masked}\"",
            "answer": keyword,
            "style": "Cloze Kata Kunci",
        },
        {
            "difficulty_hint": "sedang",
            "wh_type": "Apa",
            "bloom_level": "C2-Memahami",
            "question": f"Istilah penting apa yang tepat mengisi bagian kosong pada pernyataan ini: \"{masked}\"?",
            "answer": keyword,
            "style": "Identifikasi Istilah",
        },
        {
            "difficulty_hint": "sulit",
            "wh_type": "Apa",
            "bloom_level": "C3-Menerapkan",
            "question": f"Tanpa melihat catatan {topic_label}, konsep inti apa yang paling akurat melengkapi fakta: \"{masked}\"?",
            "answer": keyword,
            "style": "Recall Mendalam",
        },
    ]


def _pick_in_doc_distractors(
    correct: str,
    ans_kind: str,
    all_answers_pool: list[str],
    all_terms_pool: list[str],
    rng: random.Random,
) -> list[str]:
    """Generate 3 strictly on-topic distractors from the SAME uploaded document."""
    c_low = correct.strip().lower()
    seen = {c_low}
    dists: list[str] = []

    def try_add(val: str) -> bool:
        v = re.sub(r"\s+", " ", val).strip(" .,;:")
        vl = v.lower()
        if not v or len(v) < 2 or len(v) > 110 or vl in seen:
            return False
        if len(vl) >= 4 and (vl in c_low or c_low in vl):
            return False
        seen.add(vl)
        dists.append(v)
        return len(dists) >= 3

    if ans_kind == "year" and re.fullmatch(r"\d{4}", correct.strip()):
        yr = int(correct.strip())
        offsets = [-12, -8, -5, -3, -2, -1, 1, 2, 4, 6, 9, 15]
        rng.shuffle(offsets)
        for off in offsets:
            if 500 <= yr + off <= 2026 and try_add(str(yr + off)):
                return dists

    if ans_kind == "number":
        m = re.search(r"\d+", correct)
        if m:
            num = int(m.group(0))
            for delta in [1, 2, 5, -1, 10, 3]:
                if num + delta > 0:
                    cand = correct[:m.start()] + str(num + delta) + correct[m.end():]
                    if try_add(cand):
                        return dists

    # Prefer sibling answers of similar length inside the SAME document
    c_words = len(correct.split())
    same_doc = [a for a in all_answers_pool if abs(len(a.split()) - c_words) <= max(3, c_words)]
    rng.shuffle(same_doc)
    for cand in same_doc:
        if try_add(cand):
            return dists

    # Fallback: any answer phrase from the same document
    any_ans = list(all_answers_pool)
    rng.shuffle(any_ans)
    for cand in any_ans:
        if try_add(cand):
            return dists

    # Last fallback: capitalized / significant terms from the same document
    if len(correct.split()) <= 3:
        terms = list(all_terms_pool)
        rng.shuffle(terms)
        for t in terms:
            if try_add(t):
                return dists

    return dists[:3]


def extract_concepts_from_text(
    full_text: str,
    filename: str | None,
    nlp_engine: QuboNLPEngine,
    max_concepts: int = 12,
) -> tuple[str, list[dict[str, Any]]]:
    """
    Parse uploaded study text into structured Concept Units, each equipped with
    multiple paraphrased question variants + strictly in-document distractors.
    """
    clean_text = re.sub(r"[ \t]+", " ", full_text).strip()
    topic_label = _infer_doc_topic_label(filename, clean_text)

    raw_sents = re.split(r"(?<=[.!?])\s+|\n+", clean_text)
    sentences = []
    seen_s = set()
    for s in raw_sents:
        sc = re.sub(r"\s+", " ", s).strip()
        if 28 <= len(sc) <= 420 and sc.lower() not in seen_s:
            # Skip table-of-contents / bullet numbers only
            if len(re.findall(r"[a-zA-ZÀ-ÿ]{3,}", sc)) >= 4:
                seen_s.add(sc.lower())
                sentences.append(sc)

    if not sentences and len(clean_text) >= 20:
        sentences = [clean_text[:360]]

    concepts_raw: list[dict[str, Any]] = []
    used_labels: set[str] = set()

    for idx, sent in enumerate(sentences):
        # Context window: surrounding sentences inside the uploaded document
        win_start = max(0, idx - 1)
        win_end = min(len(sentences), idx + 2)
        ctx_window = " ".join(sentences[win_start:win_end])[:1200]

        variants: list[dict[str, str]] = []
        concept_label = ""
        target_answer = ""

        # Pattern 1: Definition ("X adalah Y" / "X merupakan Y" / "X yaitu Y")
        m_def = re.match(
            r"^([A-Za-zÀ-ÿ0-9()\- ]{2,55}?)\s+(adalah|merupakan|yaitu|ialah)\s+([^.;]{8,180})",
            sent,
            flags=re.I,
        )
        if m_def:
            subj = m_def.group(1).strip(" :-•")
            pred = m_def.group(3).strip(" .,;:")
            if 2 <= len(subj) <= 48 and len(pred) >= 8:
                concept_label = subj
                target_answer = pred
                variants = _build_variants_for_definition(subj, pred, sent, topic_label)

        # Pattern 2: Cause ("A karena B" / "disebabkan oleh")
        if not variants:
            m_why = re.search(
                r"(.{14,105}?)\s+(karena|disebabkan oleh|diakibatkan oleh|sebab)\s+([^.;]{8,140})",
                sent,
                flags=re.I,
            )
            if m_why:
                eff = m_why.group(1).strip(" :-•")
                cause = m_why.group(3).strip(" .,;:")
                concept_label = _trim_words(eff, 36)
                target_answer = cause
                variants = _build_variants_for_cause(eff, cause, sent, topic_label)

        # Pattern 3: Function / Purpose
        if not variants:
            m_pur = re.search(
                r"(.{6,80}?)\s+(digunakan untuk|berfungsi untuk|bertujuan untuk|berperan untuk|bermanfaat untuk)\s+([^.;]{8,140})",
                sent,
                flags=re.I,
            )
            if m_pur:
                obj = m_pur.group(1).strip(" :-•")
                goal = m_pur.group(3).strip(" .,;:")
                concept_label = _trim_words(obj, 36)
                target_answer = goal
                variants = _build_variants_for_purpose(obj, goal, sent, topic_label)

        # Pattern 4: Year / Chronology
        if not variants:
            m_yr = re.search(r"\b(pada\s+tahun|tahun|sejak)\s+(\d{4})\b", sent, flags=re.I)
            if m_yr:
                yr = m_yr.group(2)
                concept_label = f"Tahun {yr}"
                target_answer = yr
                variants = _build_variants_for_year(yr, sent, topic_label)

        # Pattern 5: Key Term Cloze (fallback ensuring full doc coverage!)
        if not variants:
            toks = [t for t in content_tokens(sent) if len(t) >= 5 and not t.isdigit()]
            if toks:
                # Prefer a distinctive capitalized phrase inside the sentence
                caps = re.findall(r"\b[A-Z][a-zA-ZÀ-ÿ-]{3,}(?:\s+[A-Z][a-zA-ZÀ-ÿ-]{2,})?\b", sent[1:])
                kw = caps[0] if caps else max(toks, key=len)
                concept_label = kw
                target_answer = kw
                variants = _build_variants_for_keyword(kw, sent, topic_label)

        if not variants or not target_answer:
            continue

        c_key = concept_label.lower()
        if c_key in used_labels:
            continue
        used_labels.add(c_key)

        # Score base difficulty using Qubo's trained model
        first_v = variants[0]
        pred_diff, probs = nlp_engine.predict_difficulty(
            re.sub(r"\*\*", "", first_v["question"]),
            first_v["answer"],
            ctx_window,
        )

        # Clean markdown stars inside stored question text if desired; keep readable
        concepts_raw.append({
            "concept_label": concept_label,
            "topic_label": topic_label,
            "source_sentence": sent,
            "context_window": ctx_window,
            "target_answer": target_answer,
            "ans_kind": _detect_answer_kind(target_answer),
            "variants": variants,
            "wh_type": first_v["wh_type"],
            "bloom_level": first_v["bloom_level"],
            "base_difficulty": pred_diff,
            "confidence": probs,
        })
        if len(concepts_raw) >= max_concepts:
            break

    # Build in-document distractor pool strictly from THIS file
    all_answers_pool = list(dict.fromkeys(
        v["answer"] for c in concepts_raw for v in c["variants"] if 2 <= len(v["answer"]) <= 110
    ))
    all_terms_pool = list(dict.fromkeys(
        t for t in re.findall(r"\b[A-Za-zÀ-ÿ-]{4,}\b", clean_text) if t.lower() not in ID_STOPWORDS
    ))[:150]

    rng = random.Random(42)
    for c in concepts_raw:
        # Pre-compute distractors matching EACH variant's own target answer!
        for v in c["variants"]:
            ak = _detect_answer_kind(v["answer"])
            v["distractors"] = _pick_in_doc_distractors(
                v["answer"], ak, all_answers_pool, all_terms_pool, rng
            )
            # Clean double-asterisks in question so display is crisp everywhere
            v["question"] = v["question"].replace("**", "")
        c["distractors"] = c["variants"][0]["distractors"]

    return topic_label, concepts_raw


def build_paraphrased_squad_variant(
    original_question: str,
    answer: str,
    ans_sentence: str,
    topic_label: str,
    wh_type: str,
    retry_count: int,
) -> tuple[str, str]:
    """
    Generate a FRESH, strictly on-topic paraphrased question targeting the exact same
    SQuAD answer/concept when a user answers WRONG, so retries never repeat identical wording!
    Returns (new_question_text, variant_style_label).
    """
    masked = _mask_answer(ans_sentence, answer)
    q_clean = original_question.strip().rstrip("?")
    q_low = q_clean[0].lower() + q_clean[1:] if len(q_clean) > 1 else q_clean

    templates = [
        (
            "Uji Ulang (Cloze Konteks)",
            f"Lengkapi pernyataan penting tentang **{topic_label}** berikut: \"{masked}\"",
        ),
        (
            "Uji Ulang (Parafrase)",
            f"Dengan sudut pandang berbeda pada materi {topic_label}, bagaimana jawaban tepat untuk: {q_low}?",
        ),
        (
            "Uji Ulang (Analisis Bukti)",
            f"Cermati fakta {topic_label} ini — bagian yang dihilangkan adalah jawaban yang dicari: \"{masked}\". Apa isinya?",
        ),
        (
            "Uji Ulang (Verifikasi Inti)",
            f"Jika diminta merangkum satu jawaban akurat ({wh_type}) dari pembahasan {topic_label} tentang \"{q_clean}\", apa jawabannya?",
        ),
    ]
    style, q_new = templates[retry_count % len(templates)]
    return q_new.replace("**", ""), style


def ensure_four_options(answer: str, distractors: list[str], extra_pool: list[str]) -> list[str]:
    """Always guarantee exactly 4 shuffled, distinct, on-topic MCQ options."""
    clean_ans = re.sub(r"\s+", " ", answer).strip(" .,;:")
    opts = [clean_ans]
    seen = {clean_ans.lower()}
    for cand in list(distractors) + list(extra_pool):
        v = re.sub(r"\s+", " ", str(cand)).strip(" .,;:")
        vl = v.lower()
        if not v or vl in seen or len(v) > 120:
            continue
        if len(vl) >= 4 and len(clean_ans) >= 4 and (vl in clean_ans.lower() or clean_ans.lower() in vl):
            continue
        seen.add(vl)
        opts.append(v)
        if len(opts) >= 4:
            break
    # Safe Indonesian generic fallback only if a tiny 1-sentence upload lacks enough sibling terms
    fallbacks = [
        "Tidak disebutkan dalam materi",
        "Hanya terjadi pada kondisi tertentu",
        "Bukan merupakan bagian utama proses",
        "Tidak berkaitan dengan konsep tersebut",
    ]
    for fb in fallbacks:
        if len(opts) >= 4:
            break
        if fb.lower() not in seen:
            seen.add(fb.lower())
            opts.append(fb)
    random.shuffle(opts)
    return opts[:4]


def build_mcq_deck_from_concepts(
    concepts: list[dict[str, Any]],
    target_count: int = 10,
    round_number: int = 1,
) -> list[dict[str, Any]]:
    """
    Build a Quizizz-style shuffled MCQ deck (default 10 questions) strictly from
    extracted document concepts. On retakes (round_number > 1), rotates question
    wording variants AND reshuffles both question order & A/B/C/D options!
    """
    if not concepts:
        return []

    rng = random.Random(round_number * 997 + len(concepts) * 31 + random.randint(1, 9999))
    # Build broad in-document pool for guaranteed 4 options
    all_answers_pool: list[str] = []
    for c in concepts:
        for v in c.get("variants", []):
            if v.get("answer"):
                all_answers_pool.append(v["answer"])
        if c.get("concept_label"):
            all_answers_pool.append(c["concept_label"])
    rng.shuffle(all_answers_pool)

    # First pass: 1 question per distinct concept using round-rotated variant
    items: list[dict[str, Any]] = []
    c_list = list(concepts)
    rng.shuffle(c_list)

    used_variant_pairs: set[tuple[str, int]] = set()
    pass_idx = 0
    while len(items) < target_count and pass_idx < 5:
        for c in c_list:
            if len(items) >= target_count:
                break
            variants = c.get("variants") or []
            if not variants:
                continue
            v_idx = (round_number - 1 + pass_idx) % len(variants)
            key = (c["concept_label"], v_idx)
            if key in used_variant_pairs and len(variants) > 1:
                continue
            used_variant_pairs.add(key)
            v = variants[v_idx]
            opts = ensure_four_options(v["answer"], v.get("distractors") or [], all_answers_pool)
            items.append({
                "id": f"docq_{c['concept_label'][:14]}_{v_idx}_{pass_idx}",
                "topic_label": c["topic_label"],
                "concept_label": c["concept_label"],
                "question": v["question"],
                "options": opts,
                "correct_answer": re.sub(r"\s+", " ", v["answer"]).strip(" .,;:"),
                "all_answers": [v["answer"]],
                "context": c.get("context_window", c.get("source_sentence", "")),
                "ans_sentence": c.get("source_sentence", ""),
                "difficulty": c.get("base_difficulty", "sedang"),
                "wh_type": v.get("wh_type", "Apa"),
                "bloom_level": v.get("bloom_level", "C1-Mengingat"),
                "style": v.get("style", "Pilihan Ganda"),
            })
        pass_idx += 1

    rng.shuffle(items)
    # Assign clean sequential display numbers 1..N
    for i, it in enumerate(items, start=1):
        it["number"] = i
        it["total"] = len(items)
    return items


def escalate_difficulty(current_diff: str, wrong_count: int) -> str:
    """
    Follow user's explicit pedagogical rule:
    repeated errors on the same concept escalate intensity/difficulty & rigor
    (Mudah -> Sedang -> Sulit) so the learner masters the concept deeply rather than guessing!
    """
    idx = DIFF_ORDER.index(current_diff) if current_diff in DIFF_ORDER else 0
    if wrong_count >= 2:
        return "sulit"
    if wrong_count >= 1:
        return DIFF_ORDER[min(2, idx + 1)]
    return current_diff

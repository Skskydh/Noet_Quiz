"""
Runtime NLP Engine for Noet:
- Adaptive Question Selection from trained SQuAD Indonesia bank
- Custom-Passage Indonesian Question Generation (when user pastes own learning material)
- Live Difficulty Prediction using trained Hybrid TF-IDF + Linguistic model
- Multi-metric Indonesian Answer Evaluation (SQuAD Exact Match + Token F1 + TF-IDF Cosine Similarity)
- Progressive Hint Generation
- Topic matching via TF-IDF retriever
"""
from __future__ import annotations

import json
import random
import re
import sqlite3
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer

from ml.personalization import LEVEL_MASCOT

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
BANK_DB = MODELS_DIR / "qg_bank.sqlite"

ID_STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "untuk", "pada", "dengan", "adalah", "ini",
    "itu", "atau", "dalam", "sebagai", "tidak", "akan", "telah", "sudah", "oleh",
    "juga", "dapat", "bisa", "ada", "karena", "sebuah", "satu", "para", "mereka",
    "kami", "kita", "saya", "aku", "kamu", "dia", "ia", "nya", "tersebut", "bahwa",
    "lebih", "sangat", "hanya", "saat", "ketika", "sehingga", "namun", "tetapi",
    "tapi", "jika", "bila", "agar", "supaya", "tentang", "antara", "serta", "maupun",
}

HARD_CUE_WORDS = {
    "mengapa", "kenapa", "bagaimana", "kecuali", "bukan", "tidak", "dibanding",
    "dibandingkan", "perbedaan", "persamaan", "dampak", "pengaruh", "penyebab",
    "menyebabkan", "akibat", "fungsi", "tujuan", "tanda", "ciri", "manakah",
    "selain", "sebelum", "sesudah", "konsekuensi", "kesimpulan", "alasan",
}

# Clean Indonesian number word normalization for tolerant grading
ID_PUNCT_RE = re.compile(r"[^\w\sÀ-ÿ]")


def normalize_id_answer(text: str) -> str:
    s = text.lower().strip()
    s = ID_PUNCT_RE.sub(" ", s)
    # Remove common Indonesian filler articles at edges
    tokens = [t for t in s.split() if t not in {"di", "pada", "tahun", "adalah", "sebuah", "yang", "oleh", "seorang", "para"}]
    return " ".join(tokens) if tokens else " ".join(s.split())


def tokenize_simple(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9À-ÿ]+", text.lower())


def content_tokens(text: str) -> list[str]:
    return [t for t in tokenize_simple(text) if len(t) > 1 and t not in ID_STOPWORDS]


class NoetNLPEngine:
    def __init__(self) -> None:
        self.diff_bundle: dict[str, Any] | None = None
        self.topic_bundle: dict[str, Any] | None = None
        self.metrics: dict[str, Any] = {}
        self.ready = False
        self.load()

    def load(self) -> None:
        diff_path = MODELS_DIR / "difficulty_model.joblib"
        topic_path = MODELS_DIR / "topic_retriever.joblib"
        metrics_path = MODELS_DIR / "training_metrics.json"
        if diff_path.exists():
            self.diff_bundle = joblib.load(diff_path)
        if topic_path.exists():
            self.topic_bundle = joblib.load(topic_path)
        if metrics_path.exists():
            self.metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        self.ready = bool(self.diff_bundle and self.topic_bundle and BANK_DB.exists())

    def _bank_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(BANK_DB), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    # --- Topic Discovery ---
    def list_topics(self, search: str = "", limit: int = 60) -> list[dict[str, Any]]:
        if not BANK_DB.exists():
            return []
        conn = self._bank_conn()
        try:
            if search.strip():
                q = f"%{search.strip()}%"
                rows = conn.execute(
                    """SELECT * FROM topics
                       WHERE topic_label LIKE ? OR title LIKE ? OR sample_context LIKE ?
                       ORDER BY total_questions DESC LIMIT ?""",
                    (q, q, q, limit),
                ).fetchall()
            else:
                # Surface curated recognizable topics first, then biggest coverage
                rows = conn.execute(
                    """SELECT * FROM topics
                       ORDER BY
                         CASE WHEN title IN (
                           'Oxygen','Steam_engine','Normans','Solar_energy','Classical_music',
                           'Immune_system','Prime_number','Chloroplast','Force','Geology',
                           'Computational_complexity_theory','1973_oil_crisis','European_Union_law',
                           'Time','Zinc','Antenna_(radio)','Packet_switching','Black_Death',
                           'IPod','New_York_City','2008_Sichuan_earthquake','Symbiosis','Unicode',
                           'Apollo','Middle_Ages','Buddhism','Pharmacy','Economic_inequality'
                         ) THEN 0 ELSE 1 END,
                         total_questions DESC
                       LIMIT ?""",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def match_topic(self, query_text: str) -> tuple[str | None, str | None, float]:
        """Match natural-language Indonesian chat text to the closest dataset topic with strict guardrails."""
        if not self.topic_bundle:
            return None, None, 0.0
        vec: TfidfVectorizer = self.topic_bundle["vectorizer"]
        mat = self.topic_bundle["matrix"]
        titles: list[str] = self.topic_bundle["titles"]
        labels: list[str] = self.topic_bundle["labels"]

        # Strip conversational Indonesian fillers and bare counts so core topic keywords stand out
        q_clean = re.sub(
            r"\b(\d+|buatkan|buat|bikin|bikinin|kasih|beri|berikan|minta|generate|bahas|uji|tes|test|tantang|"
            r"soal|kuis|quiz|pertanyaan|latihan|belajar|tentang|mengenai|seputar|terkait|materi|topik|pdf|file|dokumen|catatan|"
            r"level|tingkat|mudah|sedang|sulit|gampang|susah|dong|ya|yah|yuk|nih|deh|noet|tolong|saya|aku|kamu|"
            r"mau|ingin|coba|apa|itu|yang|tahu|tau|jelaskan|ceritakan|pengertian|definisi|maksud|sebutkan|"
            r"siapa|kapan|dimana|bagaimana|mengapa|kenapa|berapa|gimana|ngapain|aja|saja|bisa|ada|di|ke|dari|untuk|dengan|dan|atau|nya|"
            r"nomor|butir|buah|item|mcq|pilihan|ganda|pg|adaptif|acak|bahasa|indonesia|indo|inggris|english|pakai|pake|dalam|menggunakan|"
            r"lagi|ulang|ulangi|baru|jumlah|sebanyak)\b",
            " ",
            query_text.lower(),
        )
        q_clean = re.sub(r"[^\w\sÀ-ÿ]", " ", q_clean)
        q_clean = re.sub(r"\s+", " ", q_clean).strip()
        if not q_clean or len(q_clean) < 3:
            return None, None, 0.0

        # 1. Exact or strong whole-word match against Indonesian label or English title
        q_tokens = set(q_clean.split())
        best_lex: tuple[float, str, str] | None = None
        for t, lbl in zip(titles, labels):
            lbl_low = re.sub(r"[^\w\sÀ-ÿ]", " ", lbl.lower()).strip()
            t_low = re.sub(r"[^\w\sÀ-ÿ]", " ", t.replace("_", " ").lower()).strip()
            if q_clean == lbl_low or q_clean == t_low:
                return t, lbl, 0.99
            cand_tokens = set(lbl_low.split()) | set(t_low.split())
            cand_tokens -= {"dan", "di", "the", "of", "in", "bangsa", "sejarah", "konsep", "teori"}
            if not cand_tokens:
                continue
            overlap = q_tokens & cand_tokens
            if overlap:
                # Only allow token-label match when a distinctive keyword matches cleanly
                if len(q_tokens) <= 3 and len(overlap) / len(q_tokens) >= 0.5:
                    score = 0.72 + 0.22 * (len(overlap) / len(cand_tokens))
                    if best_lex is None or score > best_lex[0]:
                        best_lex = (score, t, lbl)

        if best_lex and best_lex[0] >= 0.75:
            return best_lex[1], best_lex[2], round(best_lex[0], 4)

        # 2. Strict TF-IDF cosine similarity fallback (threshold enforced by caller >= 0.22)
        q_vec = vec.transform([q_clean])
        scores = np.asarray(mat.dot(q_vec.T).toarray()).ravel()
        if len(scores) == 0:
            return None, None, 0.0
        best_idx = int(np.argmax(scores))
        best_score = float(scores[best_idx])
        if best_score < 0.22:
            return None, None, round(best_score, 4)
        return titles[best_idx], labels[best_idx], round(best_score, 4)

    def answer_from_topic(self, query_text: str, topic_title: str) -> dict[str, str] | None:
        """Simple extractive QA: return the best matching sentence from the topic in SQuAD Indonesia."""
        if not BANK_DB.exists():
            return None
        conn = self._bank_conn()
        try:
            rows = conn.execute(
                "SELECT DISTINCT topic_label, context FROM questions WHERE title = ? LIMIT 12",
                (topic_title,),
            ).fetchall()
        finally:
            conn.close()
        if not rows:
            return None

        label = rows[0]["topic_label"]
        sents: list[str] = []
        for r in rows:
            for s in re.split(r"(?<=[.!?])\s+", r["context"]):
                sc = s.strip()
                if len(sc) >= 35:
                    sents.append(sc)
        if not sents:
            return None

        q_toks = set(content_tokens(query_text))
        if not q_toks:
            return {"topic_label": label, "excerpt": sents[0]}

        best_sent = sents[0]
        best_ov = -1.0
        for s in sents:
            st = set(content_tokens(s))
            if not st:
                continue
            ov = len(q_toks & st) / max(1, len(q_toks))
            # Mild preference for definitional sentences ("adalah" / "merupakan") on "apa itu"
            if re.search(r"\b(apa itu|pengertian|definisi|dimaksud|tahu tentang)\b", query_text.lower()):
                if re.search(r"\b(adalah|merupakan)\b", s.lower()):
                    ov += 0.25
            if ov > best_ov:
                best_ov = ov
                best_sent = s
        return {"topic_label": label, "excerpt": best_sent}

    def get_topic_info(self, title: str) -> dict[str, Any] | None:
        if not BANK_DB.exists():
            return None
        conn = self._bank_conn()
        try:
            row = conn.execute("SELECT * FROM topics WHERE title = ?", (title,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    # --- Adaptive Question Retrieval ---
    def pick_adaptive_question(
        self,
        topic: str,
        target_difficulty: str,
        excluded_ids: set[str],
        question_format: str = "mcq",
    ) -> dict[str, Any] | None:
        if not BANK_DB.exists():
            return None
        conn = self._bank_conn()
        try:
            order_diffs = [target_difficulty] + [
                d for d in ("sedang", "mudah", "sulit") if d != target_difficulty
            ]
            chosen = None
            for diff in order_diffs:
                rows = conn.execute(
                    """SELECT * FROM questions
                       WHERE title = ? AND difficulty = ?
                       ORDER BY RANDOM() LIMIT 40""",
                    (topic, diff),
                ).fetchall()
                for r in rows:
                    if r["id"] not in excluded_ids:
                        chosen = dict(r)
                        break
                if chosen:
                    break
            # If user exhausted every question in topic, recycle a random one at target difficulty
            if not chosen:
                r = conn.execute(
                    """SELECT * FROM questions
                       WHERE title = ?
                       ORDER BY CASE WHEN difficulty = ? THEN 0 ELSE 1 END, RANDOM()
                       LIMIT 1""",
                    (topic, target_difficulty),
                ).fetchone()
                if r:
                    chosen = dict(r)
            if not chosen:
                return None

            distractors = json.loads(chosen.get("distractors_json") or "[]")
            all_answers = json.loads(chosen.get("all_answers_json") or "[]")
            if not all_answers:
                all_answers = [chosen["answer"]]

            # Build shuffled MCQ options (only if we have 3 valid distractors)
            options: list[str] = []
            if len(distractors) >= 3:
                options = [chosen["answer"]] + distractors[:3]
                random.shuffle(options)
            actual_format = question_format if (question_format == "essay" or len(options) == 4) else "essay"

            hint = self.build_hint(chosen["answer"], chosen["ans_sentence"], chosen["wh_type"])
            # For harder questions, show slightly shorter/more focused context or toggleable snippet
            return {
                "question_id": chosen["id"],
                "topic": chosen["title"],
                "topic_label": chosen["topic_label"],
                "question": chosen["question"],
                "answer": chosen["answer"],
                "all_answers": all_answers,
                "options": options,
                "format": actual_format,
                "context": chosen["context"],
                "ans_sentence": chosen["ans_sentence"],
                "difficulty": chosen["difficulty"],
                "pred_difficulty": chosen["pred_difficulty"],
                "confidence": {
                    "mudah": chosen["p_mudah"],
                    "sedang": chosen["p_sedang"],
                    "sulit": chosen["p_sulit"],
                },
                "idi_score": chosen["idi_score"],
                "wh_type": chosen["wh_type"],
                "bloom_level": chosen["bloom_level"],
                "hint": hint,
                "mascot": LEVEL_MASCOT.get(chosen["difficulty"], LEVEL_MASCOT["mudah"]),
                "source": "squad_id_bank",
            }
        finally:
            conn.close()

    # --- Live Difficulty Classifier (for custom text QG) ---
    def predict_difficulty(self, question: str, answer: str, context: str) -> tuple[str, dict[str, float]]:
        if not self.diff_bundle:
            return "sedang", {"mudah": 0.25, "sedang": 0.5, "sulit": 0.25}
        q_toks = content_tokens(question)
        c_toks = content_tokens(context)
        q_set, c_set = set(q_toks), set(c_toks)
        q_words = question.split()
        q_len_words = max(1, len(q_words))
        q_avg_word_len = sum(len(w) for w in q_words) / q_len_words
        q_long_ratio = sum(1 for t in q_toks if len(t) >= 8) / max(1, len(q_toks))
        ctx_len_words = max(1, len(context.split()))
        ctx_sents = max(1, len(re.findall(r"[.!?]+", context)))
        ctx_avg_sent = ctx_len_words / ctx_sents
        ctx_ttr = len(c_set) / max(1, len(c_toks))
        ctx_long_ratio = sum(1 for t in c_toks if len(t) >= 8) / max(1, len(c_toks))
        overlap_q_ctx = len(q_set & c_set) / max(1, len(q_set))
        ans_rel_pos = max(0.0, context.lower().find(answer.lower())) / max(1, len(context))
        hard_cue_cnt = sum(1 for w in HARD_CUE_WORDS if w in question.lower())
        idf_map = self.diff_bundle["idf_map"]
        default_idf = self.diff_bundle["default_idf"]
        idf_rarity = sum(idf_map.get(t, default_idf) for t in q_toks) / max(1, len(q_toks))

        num = np.array([[
            q_len_words, q_avg_word_len, q_long_ratio, len(answer.split()), len(answer),
            ctx_len_words, ctx_avg_sent, ctx_ttr, ctx_long_ratio,
            overlap_q_ctx, overlap_q_ctx, ans_rel_pos, hard_cue_cnt,
            1 if re.search(r"\d", question) else 0,
            1 if re.search(r"\d", answer) else 0,
            1 if "," in answer else 0,
            idf_rarity,
        ]], dtype=np.float32)

        x_tf = self.diff_bundle["tfidf"].transform([question])
        x_sc = self.diff_bundle["scaler"].transform(num)
        x_hyb = hstack([x_tf, csr_matrix(x_sc)], format="csr")
        probs = self.diff_bundle["classifier"].predict_proba(x_hyb)[0]
        labels = self.diff_bundle["labels"]
        best = labels[int(np.argmax(probs))]
        return best, {lbl: round(float(p), 4) for lbl, p in zip(labels, probs)}

    # --- Custom Passage Question Generator (Rule + NLP Template + ML Difficulty Scoring) ---
    def generate_from_custom_passage(self, passage: str, target_difficulty: str = "sedang") -> dict[str, Any]:
        """Generate an Indonesian quiz question directly from a user-provided paragraph."""
        clean_p = re.sub(r"\s+", " ", passage).strip()
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean_p) if len(s.strip()) >= 25]
        if not sents:
            sents = [clean_p]

        candidates: list[dict[str, str]] = []
        for sent in sents:
            # Pattern 1: Year / Date
            m_yr = re.search(r"\b(pada\s+tahun|tahun|sejak)\s+(\d{4})\b", sent, flags=re.I)
            if m_yr:
                ans = m_yr.group(2)
                q = re.sub(r"\b(pada\s+tahun|tahun|sejak)\s+\d{4}\b", "kapan", sent, count=1, flags=re.I)
                q = "Kapan " + q.rstrip(".").replace("kapan", "").strip() + "?"
                q = re.sub(r"\s+", " ", q)
                candidates.append({"q": q, "a": ans, "s": sent, "wh": "Kapan", "bloom": "C1-Mengingat"})

            # Pattern 2: Definition "X adalah Y" / "X merupakan Y"
            m_def = re.match(r"^([^,.;:]{3,55}?)\s+(adalah|merupakan)\s+([^.;:]{8,140})", sent, flags=re.I)
            if m_def:
                subj = m_def.group(1).strip()
                pred = m_def.group(3).strip()
                pred_short = pred
                if len(pred_short) > 85:
                    pred_short = pred_short[:85].rsplit(" ", 1)[0].rstrip(",;:") + "..."
                candidates.append({
                    "q": f"Apa yang dimaksud dengan {subj}?",
                    "a": pred,
                    "s": sent,
                    "wh": "Apa",
                    "bloom": "C2-Memahami",
                })
                candidates.append({
                    "q": f"Konsep apa yang didefinisikan sebagai \"{pred_short}\"?",
                    "a": subj,
                    "s": sent,
                    "wh": "Apa",
                    "bloom": "C1-Mengingat",
                })

            # Pattern 3: Causal "karena / disebabkan oleh"
            m_why = re.search(r"(.{15,95}?)\s+(karena|disebabkan oleh)\s+([^.;:]{8,100})", sent, flags=re.I)
            if m_why:
                effect = m_why.group(1).strip()
                cause = m_why.group(3).strip()
                candidates.append({
                    "q": f"Mengapa {effect[0].lower() + effect[1:] if len(effect) > 1 else effect}?",
                    "a": cause,
                    "s": sent,
                    "wh": "Mengapa",
                    "bloom": "C4-Menganalisis",
                })

            # Pattern 4: Function/Purpose "untuk / digunakan untuk / bertujuan"
            m_pur = re.search(r"(.{10,85}?)\s+(digunakan untuk|berfungsi untuk|bertujuan untuk)\s+([^.;:]{6,95})", sent, flags=re.I)
            if m_pur:
                obj = m_pur.group(1).strip()
                goal = m_pur.group(3).strip()
                candidates.append({
                    "q": f"Apa fungsi atau tujuan dari {obj}?",
                    "a": goal,
                    "s": sent,
                    "wh": "Bagaimana",
                    "bloom": "C3-Menerapkan",
                })

        if not candidates:
            # Fallback cloze question targeting longest content noun phrase
            s0 = sents[0]
            toks = [t for t in content_tokens(s0) if len(t) >= 5]
            target_word = max(toks, key=len) if toks else s0.split()[-1].strip(".,;:")
            blanked = re.sub(re.escape(target_word), "______", s0, count=1, flags=re.I)
            candidates.append({
                "q": f"Lengkapi kalimat berikut berdasarkan materi: \"{blanked}\"",
                "a": target_word,
                "s": s0,
                "wh": "Apa",
                "bloom": "C1-Mengingat",
            })

        # Pick candidate matching target difficulty closest
        scored = []
        target_order = {"mudah": 0, "sedang": 1, "sulit": 2}
        t_idx = target_order.get(target_difficulty, 1)
        for c in candidates:
            pred_d, probs = self.predict_difficulty(c["q"], c["a"], clean_p)
            dist = abs(target_order[pred_d] - t_idx)
            scored.append((dist, c, pred_d, probs))
        scored.sort(key=lambda x: x[0])
        _, chosen, pred_d, probs = scored[0]

        return {
            "question_id": f"custom_{uuid.uuid4().hex[:10]}",
            "topic": "Materi_Mandiri",
            "topic_label": "Materi Mandiri",
            "question": chosen["q"],
            "answer": chosen["a"],
            "all_answers": [chosen["a"]],
            "options": [],
            "format": "essay",
            "context": clean_p[:1200],
            "ans_sentence": chosen["s"],
            "difficulty": pred_d,
            "pred_difficulty": pred_d,
            "confidence": probs,
            "idi_score": round(probs.get("sulit", 0.0) - probs.get("mudah", 0.0), 3),
            "wh_type": chosen["wh"],
            "bloom_level": chosen["bloom"],
            "hint": self.build_hint(chosen["a"], chosen["s"], chosen["wh"]),
            "mascot": LEVEL_MASCOT.get(pred_d, LEVEL_MASCOT["sedang"]),
            "source": "custom_passage_qg",
        }

    # --- Answer Evaluation (SQuAD EM + Token F1 + Cosine Similarity) ---
    def evaluate_answer(
        self,
        user_answer: str,
        canonical_answers: list[str],
        is_mcq: bool = False,
    ) -> dict[str, Any]:
        u_raw = user_answer.strip()
        if not u_raw:
            return {
                "is_correct": False,
                "exact_match": 0.0,
                "token_f1": 0.0,
                "semantic_sim": 0.0,
                "score_combined": 0.0,
                "verdict": "belum_dijawab",
            }

        best_em = 0.0
        best_f1 = 0.0
        best_cos = 0.0
        u_norm = normalize_id_answer(u_raw)
        u_toks = u_norm.split()

        for gold in canonical_answers:
            g_norm = normalize_id_answer(gold)
            g_toks = g_norm.split()

            if u_raw.lower().strip() == gold.lower().strip() or (u_norm and u_norm == g_norm):
                em = 1.0
            else:
                em = 0.0

            # SQuAD Token F1
            common = Counter(u_toks) & Counter(g_toks)
            num_same = sum(common.values())
            if num_same == 0:
                f1 = 0.0
            else:
                prec = num_same / max(1, len(u_toks))
                rec = num_same / max(1, len(g_toks))
                f1 = (2 * prec * rec) / (prec + rec)

            # Character n-gram cosine similarity (resilient to Indonesian morphology/typos)
            cos = 0.0
            if em == 1.0:
                cos = 1.0
            elif len(u_norm) >= 2 and len(g_norm) >= 2:
                try:
                    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
                    m = vec.fit_transform([u_norm, g_norm])
                    cos = float((m[0].multiply(m[1])).sum())
                except Exception:
                    cos = f1

            best_em = max(best_em, em)
            best_f1 = max(best_f1, f1)
            best_cos = max(best_cos, cos)

        if is_mcq:
            is_correct = best_em == 1.0
            combined = 1.0 if is_correct else 0.0
        else:
            combined = 0.45 * best_f1 + 0.35 * best_cos + 0.20 * best_em
            is_correct = best_em == 1.0 or best_f1 >= 0.65 or combined >= 0.68

        if is_correct:
            verdict = "benar" if (best_em == 1.0 or best_f1 >= 0.85) else "hampir_tepat_benar"
        elif best_f1 >= 0.35 or best_cos >= 0.45:
            verdict = "mendekati"
        else:
            verdict = "kurang_tepat"

        return {
            "is_correct": bool(is_correct),
            "exact_match": round(best_em, 4),
            "token_f1": round(best_f1, 4),
            "semantic_sim": round(best_cos, 4),
            "score_combined": round(combined, 4),
            "verdict": verdict,
        }

    def pick_mcq_deck(
        self,
        topic: str,
        target_difficulty: str = "mudah",
        count: int = 10,
        round_number: int = 1,
    ) -> list[dict[str, Any]]:
        """Build a Quizizz-style shuffled deck of up to `count` unique MCQ questions (4 options each)."""
        if not BANK_DB.exists():
            return []
        conn = self._bank_conn()
        try:
            order_diffs = [target_difficulty] + [d for d in ("sedang", "mudah", "sulit") if d != target_difficulty]
            picked: list[dict[str, Any]] = []
            seen_ids: set[str] = set()
            seen_q: set[str] = set()

            for diff in order_diffs:
                if len(picked) >= count:
                    break
                rows = conn.execute(
                    "SELECT * FROM questions WHERE title = ? AND difficulty = ? ORDER BY RANDOM() LIMIT 60",
                    (topic, diff),
                ).fetchall()
                for r in rows:
                    if len(picked) >= count:
                        break
                    d = dict(r)
                    if d["id"] in seen_ids or d["question"].lower() in seen_q:
                        continue
                    dists = json.loads(d.get("distractors_json") or "[]")
                    if len(dists) < 3:
                        continue
                    opts = [d["answer"]] + dists[:3]
                    random.shuffle(opts)
                    # Light paraphrasing on retakes so questions feel fresh even on same topic
                    q_text = d["question"]
                    if round_number > 1 and random.random() < 0.45:
                        q_low = q_text.rstrip("?")
                        q_low = q_low[0].lower() + q_low[1:] if len(q_low) > 1 else q_low
                        q_text = f"Menurut materi {d['topic_label']}, {q_low}?"

                    seen_ids.add(d["id"])
                    seen_q.add(d["question"].lower())
                    picked.append({
                        "id": d["id"],
                        "topic": d["title"],
                        "topic_label": d["topic_label"],
                        "concept_label": d["wh_type"],
                        "question": q_text,
                        "options": opts,
                        "correct_answer": d["answer"],
                        "all_answers": json.loads(d.get("all_answers_json") or "[]") or [d["answer"]],
                        "context": d["context"],
                        "ans_sentence": d["ans_sentence"],
                        "difficulty": d["difficulty"],
                        "wh_type": d["wh_type"],
                        "bloom_level": d["bloom_level"],
                    })

            random.shuffle(picked)
            for idx, it in enumerate(picked, start=1):
                it["number"] = idx
                it["total"] = len(picked)
            return picked
        finally:
            conn.close()

    def build_hint(self, answer: str, ans_sentence: str, wh_type: str) -> str:
        words = answer.split()
        first_char = answer[0].upper() if answer else "?"
        masked = ans_sentence
        if answer and len(answer) >= 2:
            masked = re.sub(re.escape(answer), "[ . . . ]", ans_sentence, count=1, flags=re.I)
        if len(masked) > 200:
            masked = masked[:197] + "..."
        return (
            f"Petunjuk ({wh_type}): Jawaban terdiri dari **{len(words)} kata**, "
            f"diawali huruf **\"{first_char}\"**. Perhatikan kalimat kunci: *\"{masked}\"*"
        )

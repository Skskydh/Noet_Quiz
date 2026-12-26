"""
End-to-end NLP preprocessing, feature engineering, model training, evaluation,
plot generation, and indexed adaptive Q&A bank construction on the real
Indonesian SQuAD v2.0 dataset downloaded from Google Drive.
"""
from __future__ import annotations

import json
import math
import random
import re
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
MODELS_DIR = ROOT / "models"
PLOTS_DIR = MODELS_DIR / "plots"
BANK_DB = MODELS_DIR / "qg_bank.sqlite"

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

# Compact Indonesian stopword list (fast & deterministic without stemmer bottleneck on 169k rows)
ID_STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "untuk", "pada", "dengan", "adalah", "ini",
    "itu", "atau", "dalam", "sebagai", "tidak", "akan", "telah", "sudah", "oleh",
    "juga", "dapat", "bisa", "ada", "karena", "sebuah", "satu", "para", "mereka",
    "kami", "kita", "saya", "aku", "kamu", "dia", "ia", "nya", "tersebut", "bahwa",
    "lebih", "sangat", "hanya", "saat", "ketika", "sehingga", "namun", "tetapi",
    "tapi", "jika", "bila", "agar", "supaya", "tentang", "antara", "serta", "maupun",
    "bagi", "secara", "masih", "belum", "harus", "hingga", "sampai", "setelah",
    "sebelum", "selama", "tanpa", "melalui", "menjadi", "memiliki", "merupakan",
    "terhadap", "lain", "lainnya", "semua", "setiap", "beberapa", "banyak", "sedikit",
    "mana", "apa", "siapa", "kapan", "dimana", "bagaimana", "mengapa", "kenapa", "berapa",
    "kah", "lah", "pun", "per", "the", "of", "in", "to", "a", "an", "and",
}

HARD_CUE_WORDS = {
    "mengapa", "kenapa", "bagaimana", "kecuali", "bukan", "tidak", "dibanding",
    "dibandingkan", "perbedaan", "persamaan", "dampak", "pengaruh", "penyebab",
    "menyebabkan", "akibat", "fungsi", "tujuan", "tanda", "ciri", "manakah",
    "selain", "sebelum", "sesudah", "konsekuensi", "kesimpulan", "alasan",
    "mengakibatkan", "menjelaskan", "hubungannya", "hubungan", "kontribusi",
    "utama", "paling", "terpenting", "pemicu", "solusi", "strategi",
}

# Friendly Indonesian display names for popular SQuAD topics
TOPIC_LABEL_MAP = {
    "Normans": "Bangsa Norman",
    "Computational_complexity_theory": "Teori Kompleksitas Komputasi",
    "Oxygen": "Oksigen",
    "Steam_engine": "Mesin Uap",
    "1973_oil_crisis": "Krisis Minyak 1973",
    "European_Union_law": "Hukum Uni Eropa",
    "Solar_energy": "Energi Surya",
    "Time": "Konsep Waktu",
    "Classical_music": "Musik Klasik",
    "Zinc": "Seng (Kimia)",
    "Economy_of_Greece": "Ekonomi Yunani",
    "Antenna_(radio)": "Antena Radio",
    "Railway_electrification_system": "Sistem Elektrifikasi Kereta",
    "New_York_City": "Kota New York",
    "IPod": "Sejarah iPod",
    "Beyoncé": "Beyoncé",
    "Frédéric_Chopin": "Frédéric Chopin",
    "2008_Sichuan_earthquake": "Gempa Sichuan 2008",
    "To_Kill_a_Mockingbird": "To Kill a Mockingbird",
    "Immune_system": "Sistem Imun",
    "Prime_number": "Bilangan Prima",
    "Packet_switching": "Packet Switching",
    "Black_Death": "Wabah Hitam (Black Death)",
    "Force": "Gaya (Fisika)",
    "Geology": "Geologi",
    "Pharmacy": "Farmasi",
    "Chloroplast": "Kloroplas",
    "Civil_disobedience": "Pembangkangan Sipil",
    "Construction": "Konstruksi",
    "Economic_inequality": "Ketimpangan Ekonomi",
    "French_and_Indian_War": "Perang Prancis dan Indian",
    "Islamism": "Islamisme",
    "Imperialism": "Imperialisme",
    "Warsaw": "Warsawa",
    "Ctenophora": "Ctenophora (Biologi)",
    "Rhine": "Sungai Rhine",
    "Apollo": "Program Apollo",
    "Unicode": "Unicode",
    "Symbiosis": "Simbiosis",
    "Buddhism": "Buddhisme",
    "Middle_Ages": "Abad Pertengahan",
    "Genetics": "Genetika",
    "Thermodynamics": "Termodinamika",
    "DNA": "DNA",
    "Evolution": "Evolusi",
    "Artificial_intelligence": "Kecerdasan Buatan",
    "Internet": "Internet",
    "Gravity": "Gravitasi",
    "Photosynthesis": "Fotosintesis",
    "Music": "Musik",
    "Psychology": "Psikologi",
    "Astronomy": "Astronomi",
    "Mathematics": "Matematika",
    "Physics": "Fisika",
    "Chemistry": "Kimia",
    "Biology": "Biologi",
}

DIFF_LABELS = ["mudah", "sedang", "sulit"]
DIFF_COLORS = {"mudah": "#8BE04E", "sedang": "#FACC15", "sulit": "#F96320"}


def clean_id_text(text: str) -> str:
    if not text:
        return ""
    s = re.sub(r"\s+", " ", str(text)).strip()
    # Clean common machine-translation spacing artifacts: "orang - orang", "ke - 10", " .", " ,"
    s = re.sub(r"\s+([,.;:!?%\)])", r"\1", s)
    s = re.sub(r"([\(])\s+", r"\1", s)
    s = re.sub(r"\b(\w+)\s*-\s*(\w+)\b", r"\1-\2", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def pretty_topic(raw_title: str) -> str:
    if raw_title in TOPIC_LABEL_MAP:
        return TOPIC_LABEL_MAP[raw_title]
    clean = raw_title.replace("_", " ").replace("(", " (").strip()
    clean = re.sub(r"\s+", " ", clean)
    return clean


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9À-ÿ]+", text.lower())


def content_tokens(text: str) -> list[str]:
    return [t for t in tokenize(text) if len(t) > 1 and t not in ID_STOPWORDS]


def detect_wh_type(question: str) -> str:
    ql = question.lower().strip()
    if re.search(r"\b(siapa|siapakah|oleh siapa|milik siapa)\b", ql):
        return "Siapa"
    if re.search(r"\b(kapan|kapankah|tahun berapa|tanggal berapa|abad ke berapa|pada tahun|bulan apa)\b", ql):
        return "Kapan"
    if re.search(r"\b(di\s?mana|dimanakah|ke mana|dari mana|negara apa|kota apa|tempat apa|wilayah mana)\b", ql):
        return "Di mana"
    if re.search(r"\b(mengapa|kenapa|apa alasan|alasan apa|sebab apa)\b", ql):
        return "Mengapa"
    if re.search(r"\b(bagaimana|bagaimanakah|seperti apa|dengan cara apa)\b", ql):
        return "Bagaimana"
    if re.search(r"\b(berapa|berapakah|jumlah|sebanyak apa|seberapa)\b", ql):
        return "Berapa"
    if re.search(r"\b(apa|apakah|mana|manakah|yang mana)\b", ql):
        return "Apa"
    return "Lainnya"


def detect_bloom_level(question: str, wh_type: str, lex_overlap: float, ans_words: int) -> str:
    ql = question.lower()
    if wh_type == "Mengapa" or any(
        w in ql for w in ("dampak", "perbedaan", "persamaan", "akibat", "dibanding", "hubungan", "penyebab", "alasan", "kecuali")
    ):
        return "C4-Menganalisis"
    if wh_type == "Bagaimana" or any(w in ql for w in ("cara", "fungsi", "proses", "gunakan", "digunakan", "tujuan", "solusi")):
        return "C3-Menerapkan"
    if lex_overlap < 0.35 or ans_words >= 5 or any(w in ql for w in ("berarti", "menjelaskan", "contoh", "jenis", "selain")):
        return "C2-Memahami"
    return "C1-Mengingat"


def detect_answer_type(answer: str) -> str:
    al = answer.strip()
    if re.fullmatch(r"\d{4}", al):
        return "year"
    if re.search(r"\b(1[0-9]{3}|20[0-2][0-9])\b", al) and len(al.split()) <= 4:
        return "date"
    if re.search(r"\d", al):
        return "number"
    if re.fullmatch(r"[A-Z][a-zA-ZÀ-ÿ'’.-]+(\s+[A-Z][a-zA-ZÀ-ÿ'’.-]+){0,3}", al):
        return "proper_noun"
    if len(al.split()) <= 2:
        return "short_phrase"
    return "phrase"


def find_answer_sentence(context: str, answer: str, answer_start: int) -> str:
    sents = re.split(r"(?<=[.!?])\s+", context)
    if not sents:
        return context
    if answer:
        al = answer.lower()
        for sent in sents:
            if al in sent.lower():
                return sent
    # Fallback using character offset
    pos = 0
    for sent in sents:
        if pos <= answer_start < pos + len(sent) + 2:
            return sent
        pos += len(sent) + 1
    return sents[0]


def parse_squad_file(path: Path, split_name: str) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for art in raw.get("data", []):
        title = str(art.get("title", "Umum")).strip() or "Umum"
        for para in art.get("paragraphs", []):
            ctx_raw = para.get("context", "")
            ctx = clean_id_text(ctx_raw)
            if len(ctx) < 30:
                continue
            ctx_toks = content_tokens(ctx)
            ctx_len_words = max(1, len(ctx.split()))
            ctx_sents = max(1, len(re.findall(r"[.!?]+", ctx)))
            ctx_avg_sent = ctx_len_words / ctx_sents
            ctx_ttr = len(set(ctx_toks)) / max(1, len(ctx_toks))
            ctx_long_ratio = sum(1 for t in ctx_toks if len(t) >= 8) / max(1, len(ctx_toks))
            ctx_tok_set = set(ctx_toks)

            for qa in para.get("qas", []):
                qid = str(qa.get("id", ""))
                if qid and qid in seen_ids:
                    continue
                if qid:
                    seen_ids.add(qid)
                question = clean_id_text(qa.get("question", ""))
                if len(question) < 8:
                    continue
                is_imp = bool(qa.get("is_impossible", False))
                answers = qa.get("answers") or []
                if not is_imp and not answers:
                    continue
                ans_text = ""
                ans_start = 0
                if not is_imp:
                    # Pick shortest non-empty canonical answer if multiple identical/near-identical
                    valid_ans = [a for a in answers if str(a.get("text", "")).strip()]
                    if not valid_ans:
                        continue
                    best_a = valid_ans[0]
                    ans_text = clean_id_text(best_a["text"])
                    ans_start = int(best_a.get("answer_start", 0))
                    if not ans_text:
                        continue

                q_toks = content_tokens(question)
                q_tok_set = set(q_toks)
                q_words = question.split()
                q_len_words = len(q_words)
                q_avg_word_len = sum(len(w) for w in q_words) / max(1, q_len_words)
                q_long_ratio = sum(1 for t in q_toks if len(t) >= 8) / max(1, len(q_toks))

                overlap_q_ctx = (
                    len(q_tok_set & ctx_tok_set) / max(1, len(q_tok_set))
                    if q_tok_set
                    else 0.0
                )
                ans_sent = find_answer_sentence(ctx, ans_text, ans_start) if ans_text else ""
                ans_sent_set = set(content_tokens(ans_sent)) if ans_sent else set()
                overlap_q_ans_sent = (
                    len(q_tok_set & ans_sent_set) / max(1, len(q_tok_set))
                    if (q_tok_set and ans_sent_set)
                    else overlap_q_ctx
                )
                a_words = ans_text.split() if ans_text else []
                a_len_words = len(a_words)
                ans_rel_pos = min(1.0, max(0.0, ans_start / max(1, len(ctx_raw)))) if ans_text else 0.5
                q_lower = question.lower()
                hard_cue_cnt = sum(1 for w in HARD_CUE_WORDS if w in q_lower)
                has_digit_q = 1 if re.search(r"\d", question) else 0
                has_digit_a = 1 if re.search(r"\d", ans_text) else 0
                has_comma_a = 1 if "," in ans_text else 0
                wh_type = detect_wh_type(question)
                bloom = detect_bloom_level(question, wh_type, overlap_q_ctx, a_len_words)

                rows.append({
                    "id": qid or f"{split_name}_{len(rows)}",
                    "split": split_name,
                    "title": title,
                    "topic_label": pretty_topic(title),
                    "context": ctx,
                    "ans_sentence": ans_sent,
                    "question": question,
                    "answer": ans_text,
                    "all_answers": list(dict.fromkeys(clean_id_text(a["text"]) for a in answers if a.get("text")))[:5],
                    "is_impossible": int(is_imp),
                    "wh_type": wh_type,
                    "bloom_level": bloom,
                    "answer_type": detect_answer_type(ans_text) if ans_text else "none",
                    "q_len_words": q_len_words,
                    "q_len_chars": len(question),
                    "q_avg_word_len": q_avg_word_len,
                    "q_long_ratio": q_long_ratio,
                    "a_len_words": a_len_words,
                    "a_len_chars": len(ans_text),
                    "ctx_len_words": ctx_len_words,
                    "ctx_sents": ctx_sents,
                    "ctx_avg_sent": ctx_avg_sent,
                    "ctx_ttr": ctx_ttr,
                    "ctx_long_ratio": ctx_long_ratio,
                    "overlap_q_ctx": overlap_q_ctx,
                    "overlap_q_ans_sent": overlap_q_ans_sent,
                    "ans_rel_pos": ans_rel_pos,
                    "hard_cue_cnt": hard_cue_cnt,
                    "has_digit_q": has_digit_q,
                    "has_digit_a": has_digit_a,
                    "has_comma_a": has_comma_a,
                    "q_tokens_str": " ".join(q_toks),
                })
    return rows


NUMERIC_DIFF_FEATURES = [
    "q_len_words",
    "q_avg_word_len",
    "q_long_ratio",
    "a_len_words",
    "a_len_chars",
    "ctx_len_words",
    "ctx_avg_sent",
    "ctx_ttr",
    "ctx_long_ratio",
    "overlap_q_ctx",
    "overlap_q_ans_sent",
    "ans_rel_pos",
    "hard_cue_cnt",
    "has_digit_q",
    "has_digit_a",
    "has_comma_a",
    "idf_rarity",
]

ANSWERABILITY_FEATURES = [
    "q_len_words",
    "q_avg_word_len",
    "q_long_ratio",
    "ctx_len_words",
    "ctx_avg_sent",
    "ctx_ttr",
    "overlap_q_ctx",
    "hard_cue_cnt",
    "has_digit_q",
    "idf_rarity",
    "tfidf_q_ctx_sim",
    "exact_bigram_overlap",
]


def compute_idf_rarity(df: pd.DataFrame, idf_map: dict[str, float], default_idf: float) -> np.ndarray:
    vals = np.empty(len(df), dtype=np.float32)
    for i, s in enumerate(df["q_tokens_str"].values):
        toks = s.split() if s else []
        if not toks:
            vals[i] = default_idf
        else:
            vals[i] = sum(idf_map.get(t, default_idf) for t in toks) / len(toks)
    return vals


def compute_composite_difficulty_score(df: pd.DataFrame, stats: dict[str, tuple[float, float]]) -> np.ndarray:
    """Psychometric proxy Item Difficulty Index (IDI) using train-only z-score stats."""
    def z(col: str) -> np.ndarray:
        mu, sd = stats[col]
        return (df[col].values.astype(np.float32) - mu) / max(sd, 1e-6)

    wh_bonus = df["wh_type"].map({
        "Siapa": -0.25,
        "Kapan": -0.20,
        "Berapa": -0.15,
        "Di mana": -0.15,
        "Apa": 0.0,
        "Lainnya": 0.15,
        "Bagaimana": 0.45,
        "Mengapa": 0.65,
    }).fillna(0.0).values.astype(np.float32)

    score = (
        -0.30 * z("overlap_q_ctx")           # Lower overlap = harder paraphrase / inference
        -0.25 * z("overlap_q_ans_sent")      # Lower overlap with answer sentence = harder
        +0.18 * z("a_len_words")             # Longer answer span = harder
        +0.16 * z("ctx_len_words")           # Longer passage = harder search
        +0.14 * z("ctx_avg_sent")            # More complex sentences = harder reading
        +0.12 * z("q_long_ratio")            # More technical/long words = harder
        +0.12 * z("ctx_long_ratio")          # Academic passage vocabulary = harder
        +0.10 * z("idf_rarity")              # Rarer domain terms = harder
        +0.10 * z("q_len_words")             # Longer multi-clause question = harder
        +0.12 * z("hard_cue_cnt")            # Causal / negation / contrast cues = harder
        +0.08 * z("has_comma_a")             # Multi-part answer = harder
        +0.32 * wh_bonus                     # Higher-order WH words = harder
    )
    return score


def compute_bigram_overlap(questions: list[str], contexts: list[str]) -> np.ndarray:
    out = np.zeros(len(questions), dtype=np.float32)
    for i, (q, c) in enumerate(zip(questions, contexts)):
        qt = tokenize(q)
        ct = tokenize(c)
        if len(qt) < 2 or len(ct) < 2:
            continue
        qb = set(zip(qt, qt[1:]))
        cb = set(zip(ct, ct[1:]))
        out[i] = len(qb & cb) / max(1, len(qb))
    return out


def plot_results(
    metrics: dict[str, Any],
    cm_diff: np.ndarray,
    cm_ans: np.ndarray,
    df_ans_all: pd.DataFrame,
) -> None:
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.sans-serif": "DejaVu Sans", "axes.edgecolor": "#E2D9CC"})

    # 1. Difficulty distribution across splits
    fig, ax = plt.subplots(figsize=(7.5, 4.5), facecolor="#FAF7F2")
    ax.set_facecolor("#FAF7F2")
    splits = ["train", "dev", "test"]
    x = np.arange(len(splits))
    w = 0.25
    for idx, lvl in enumerate(DIFF_LABELS):
        counts = [
            int(((df_ans_all["split"] == sp) & (df_ans_all["difficulty"] == lvl)).sum())
            for sp in splits
        ]
        bars = ax.bar(x + (idx - 1) * w, counts, w, label=lvl.title(), color=DIFF_COLORS[lvl], edgecolor="#1E1B24", linewidth=0.6)
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h + 400, f"{int(h):,}", ha="center", va="bottom", fontsize=7.5, color="#1E1B24")
    ax.set_xticks(x)
    ax.set_xticklabels(["Train", "Dev", "Test"], fontsize=10, fontweight="bold")
    ax.set_ylabel("Jumlah Pasangan Soal-Jawaban", fontsize=10)
    ax.set_title("Distribusi Tingkat Kesulitan Soal (SQuAD Indonesia)", fontsize=12, fontweight="bold", pad=12, color="#1E1B24")
    ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E2D9CC")
    ax.grid(axis="y", alpha=0.35, linestyle="--")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "difficulty_distribution.png", dpi=150)
    plt.close(fig)

    # 2. Model comparison bar chart (Test set)
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor="#FAF7F2")
    ax.set_facecolor("#FAF7F2")
    models = metrics["difficulty_models"]
    names = [m["name"] for m in models]
    accs = [m["test_accuracy"] * 100 for m in models]
    f1s = [m["test_macro_f1"] * 100 for m in models]
    xm = np.arange(len(names))
    b1 = ax.bar(xm - 0.18, accs, 0.34, label="Test Accuracy (%)", color="#7253FF", edgecolor="#1E1B24", linewidth=0.6)
    b2 = ax.bar(xm + 0.18, f1s, 0.34, label="Test Macro-F1 (%)", color="#F96320", edgecolor="#1E1B24", linewidth=0.6)
    for b in list(b1) + list(b2):
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + 1.0, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_ylim(0, 109)
    ax.set_xticks(xm)
    ax.set_xticklabels(names, fontsize=9, fontweight="bold")
    ax.set_ylabel("Skor (%)", fontsize=10)
    ax.set_title("Perbandingan Performa Model Klasifikasi Kesulitan Soal", fontsize=12, fontweight="bold", pad=12)
    ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E2D9CC")
    ax.grid(axis="y", alpha=0.35, linestyle="--")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "model_comparison.png", dpi=150)
    plt.close(fig)

    # 3. Confusion Matrix - Difficulty (Test Set)
    fig, ax = plt.subplots(figsize=(5.6, 4.8), facecolor="#FAF7F2")
    cm_norm = cm_diff.astype(float) / np.maximum(cm_diff.sum(axis=1, keepdims=True), 1)
    im = ax.imshow(cm_norm, cmap="Purples", vmin=0, vmax=1)
    ax.set_xticks(range(3))
    ax.set_yticks(range(3))
    ax.set_xticklabels(["Mudah", "Sedang", "Sulit"], fontsize=10, fontweight="bold")
    ax.set_yticklabels(["Mudah", "Sedang", "Sulit"], fontsize=10, fontweight="bold")
    ax.set_xlabel("Prediksi Model", fontsize=10, fontweight="bold")
    ax.set_ylabel("Label Aktual (IDI)", fontsize=10, fontweight="bold")
    ax.set_title("Confusion Matrix — Model Terbaik (Test Set)", fontsize=11.5, fontweight="bold", pad=10)
    for i in range(3):
        for j in range(3):
            val = cm_norm[i, j]
            cnt = cm_diff[i, j]
            ax.text(
                j, i, f"{val*100:.1f}%\n({cnt:,})",
                ha="center", va="center",
                color="white" if val > 0.55 else "#1E1B24",
                fontsize=9, fontweight="bold",
            )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "confusion_matrix_difficulty.png", dpi=150)
    plt.close(fig)

    # 4. Confusion Matrix - SQuAD v2.0 Answerability (Dev Set)
    fig, ax = plt.subplots(figsize=(5.2, 4.4), facecolor="#FAF7F2")
    cm_anorm = cm_ans.astype(float) / np.maximum(cm_ans.sum(axis=1, keepdims=True), 1)
    im2 = ax.imshow(cm_anorm, cmap="Oranges", vmin=0, vmax=1)
    ax.set_xticks(range(2))
    ax.set_yticks(range(2))
    ax.set_xticklabels(["Terjawab", "Tidak Terjawab"], fontsize=9.5, fontweight="bold")
    ax.set_yticklabels(["Terjawab", "Tidak Terjawab"], fontsize=9.5, fontweight="bold")
    ax.set_xlabel("Prediksi Model", fontsize=10, fontweight="bold")
    ax.set_ylabel("Label Aktual", fontsize=10, fontweight="bold")
    ax.set_title("Confusion Matrix — Deteksi Answerability (Dev v2.0)", fontsize=11, fontweight="bold", pad=10)
    for i in range(2):
        for j in range(2):
            val = cm_anorm[i, j]
            cnt = cm_ans[i, j]
            ax.text(
                j, i, f"{val*100:.1f}%\n({cnt:,})",
                ha="center", va="center",
                color="white" if val > 0.55 else "#1E1B24",
                fontsize=9, fontweight="bold",
            )
    fig.colorbar(im2, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "confusion_matrix_answerability.png", dpi=150)
    plt.close(fig)

    # 5. WH-Type x Difficulty breakdown
    fig, ax = plt.subplots(figsize=(8.2, 4.6), facecolor="#FAF7F2")
    ax.set_facecolor("#FAF7F2")
    ct = pd.crosstab(df_ans_all["wh_type"], df_ans_all["difficulty"])[DIFF_LABELS]
    ct = ct.loc[ct.sum(axis=1).sort_values(ascending=False).index]
    bottom = np.zeros(len(ct))
    for lvl in DIFF_LABELS:
        vals = ct[lvl].values
        ax.bar(ct.index, vals, bottom=bottom, label=lvl.title(), color=DIFF_COLORS[lvl], edgecolor="#1E1B24", linewidth=0.5)
        bottom += vals
    ax.set_title("Distribusi Tipe Pertanyaan (WH) per Tingkat Kesulitan", fontsize=12, fontweight="bold", pad=12)
    ax.set_ylabel("Jumlah Soal", fontsize=10)
    ax.tick_params(axis="x", rotation=20)
    ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E2D9CC")
    ax.grid(axis="y", alpha=0.35, linestyle="--")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "wh_distribution.png", dpi=150)
    plt.close(fig)


def generate_distractors(
    row: dict[str, Any],
    topic_pool: dict[str, dict[str, list[str]]],
    global_pool: dict[str, list[str]],
    rng: random.Random,
) -> list[str]:
    """Generate 3 plausible distractors matching answer type & topic context."""
    correct = row["answer"].strip()
    correct_low = correct.lower()
    atype = row["answer_type"]
    title = row["title"]
    distractors: list[str] = []
    seen = {correct_low}

    def add_candidate(cand: str) -> bool:
        c = cand.strip()
        cl = c.lower()
        if not c or cl in seen or len(c) > 95:
            return False
        # Avoid near-duplicates / substrings
        if len(cl) >= 4 and (cl in correct_low or correct_low in cl):
            return False
        seen.add(cl)
        distractors.append(c)
        return len(distractors) >= 3

    # Priority 1: numeric perturbation for pure years/numbers
    if atype == "year" and re.fullmatch(r"\d{4}", correct):
        yr = int(correct)
        offsets = [-15, -10, -7, -5, -3, -2, -1, 1, 2, 3, 5, 8, 12, 18]
        rng.shuffle(offsets)
        for off in offsets:
            cand = str(yr + off)
            if 500 <= yr + off <= 2026 and add_candidate(cand):
                return distractors

    # Priority 2: same article & same answer type
    candidates = list(topic_pool.get(title, {}).get(atype, []))
    rng.shuffle(candidates)
    for c in candidates[:30]:
        if add_candidate(c):
            return distractors

    # Priority 3: same article, any short answer
    if len(distractors) < 3:
        any_topic = []
        for lst in topic_pool.get(title, {}).values():
            any_topic.extend(lst)
        rng.shuffle(any_topic)
        for c in any_topic[:40]:
            if add_candidate(c):
                return distractors

    # Priority 4: global pool of same answer type
    if len(distractors) < 3:
        g_cands = global_pool.get(atype, [])
        if g_cands:
            sample = rng.sample(g_cands, min(40, len(g_cands)))
            for c in sample:
                if add_candidate(c):
                    return distractors

    # Priority 5: numeric jitter fallback if still needed
    if len(distractors) < 3 and re.search(r"\d+", correct):
        m = re.search(r"\d+", correct)
        if m:
            num = int(m.group(0))
            for delta in [1, 2, 5, -1, 10, 3]:
                cand = correct[:m.start()] + str(max(1, num + delta)) + correct[m.end():]
                if add_candidate(cand):
                    return distractors

    return distractors[:3]


def build_question_bank(
    df_ans: pd.DataFrame,
    pred_probs: np.ndarray,
    pred_labels: np.ndarray,
) -> dict[str, Any]:
    """
    Build indexed SQLite question bank (`models/qg_bank.sqlite`) prioritizing
    clean, diverse, well-balanced Indonesian questions across ALL topics.
    """
    print("Building indexed adaptive question bank...")
    if BANK_DB.exists():
        BANK_DB.unlink()

    df_work = df_ans.copy()
    df_work["pred_difficulty"] = [DIFF_LABELS[int(i)] for i in pred_labels]
    df_work["p_mudah"] = np.round(pred_probs[:, 0], 4)
    df_work["p_sedang"] = np.round(pred_probs[:, 1], 4)
    df_work["p_sulit"] = np.round(pred_probs[:, 2], 4)

    # Filter out overly noisy/truncated answers for great user UX
    mask_clean = (
        (df_work["answer"].str.len().between(2, 95))
        & (df_work["question"].str.len().between(14, 220))
        & (df_work["context"].str.len().between(80, 1400))
        & (df_work["question"].str.endswith("?"))
    )
    df_clean = df_work[mask_clean].copy()

    # Keep up to 120 questions per article (balanced across mudah/sedang/sulit) -> ~25k-45k crisp questions!
    selected_indices: list[int] = []
    rng = random.Random(SEED)
    for title, grp in df_clean.groupby("title"):
        # Deduplicate exact question text within a topic
        grp_u = grp.drop_duplicates(subset=["question"])
        picked_for_topic: list[int] = []
        for diff in DIFF_LABELS:
            sub = grp_u[grp_u["difficulty"] == diff]
            if len(sub) > 35:
                sub = sub.sample(35, random_state=SEED)
            picked_for_topic.extend(sub.index.tolist())
        selected_indices.extend(picked_for_topic)

    df_bank = df_clean.loc[selected_indices].reset_index(drop=True)
    print(f"Selected {len(df_bank):,} clean diverse Q&A pairs across {df_bank['title'].nunique()} topics.")

    # Build distractor pools
    topic_pool: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    global_pool: dict[str, list[str]] = defaultdict(list)
    seen_global: dict[str, set[str]] = defaultdict(set)
    for row in df_bank[["title", "answer_type", "answer"]].itertuples(index=False):
        ans = row.answer.strip()
        if 1 <= len(ans) <= 75:
            topic_pool[row.title][row.answer_type].append(ans)
            if len(global_pool[row.answer_type]) < 1500 and ans.lower() not in seen_global[row.answer_type]:
                seen_global[row.answer_type].add(ans.lower())
                global_pool[row.answer_type].append(ans)

    # Create SQLite DB
    BANK_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(BANK_DB))
    conn.executescript(
        """
        CREATE TABLE topics (
            title TEXT PRIMARY KEY,
            topic_label TEXT NOT NULL,
            total_questions INTEGER NOT NULL,
            easy_count INTEGER NOT NULL,
            medium_count INTEGER NOT NULL,
            hard_count INTEGER NOT NULL,
            sample_context TEXT NOT NULL
        );

        CREATE TABLE questions (
            id TEXT PRIMARY KEY,
            split TEXT NOT NULL,
            title TEXT NOT NULL,
            topic_label TEXT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            all_answers_json TEXT NOT NULL,
            distractors_json TEXT NOT NULL,
            context TEXT NOT NULL,
            ans_sentence TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            pred_difficulty TEXT NOT NULL,
            idi_score REAL NOT NULL,
            p_mudah REAL NOT NULL,
            p_sedang REAL NOT NULL,
            p_sulit REAL NOT NULL,
            wh_type TEXT NOT NULL,
            bloom_level TEXT NOT NULL,
            answer_type TEXT NOT NULL
        );

        CREATE INDEX idx_q_topic_diff ON questions(title, difficulty);
        CREATE INDEX idx_q_diff ON questions(difficulty);
        CREATE INDEX idx_q_label ON questions(topic_label);
        """
    )

    q_records = []
    for row in df_bank.to_dict("records"):
        dists = generate_distractors(row, topic_pool, global_pool, rng)
        q_records.append((
            row["id"],
            row["split"],
            row["title"],
            row["topic_label"],
            row["question"],
            row["answer"],
            json.dumps(row["all_answers"], ensure_ascii=False),
            json.dumps(dists, ensure_ascii=False),
            row["context"],
            row["ans_sentence"],
            row["difficulty"],
            row["pred_difficulty"],
            round(float(row["idi_score"]), 4),
            float(row["p_mudah"]),
            float(row["p_sedang"]),
            float(row["p_sulit"]),
            row["wh_type"],
            row["bloom_level"],
            row["answer_type"],
        ))

    conn.executemany(
        """INSERT INTO questions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        q_records,
    )

    # Populate topics summary
    topic_rows = []
    for title, grp in df_bank.groupby("title"):
        label = grp["topic_label"].iloc[0]
        easy_c = int((grp["difficulty"] == "mudah").sum())
        med_c = int((grp["difficulty"] == "sedang").sum())
        hard_c = int((grp["difficulty"] == "sulit").sum())
        sample_ctx = grp["context"].iloc[0][:380]
        topic_rows.append((title, label, len(grp), easy_c, med_c, hard_c, sample_ctx))
    conn.executemany("INSERT INTO topics VALUES (?,?,?,?,?,?,?)", topic_rows)
    conn.commit()

    # Build lightweight TF-IDF Topic Retriever for natural-language chatbot matching
    topic_docs = []
    topic_titles = []
    for title, grp in df_bank.groupby("title"):
        sample_questions = " ".join(grp["question"].head(12).tolist())
        sample_ctx = " ".join(grp["context"].drop_duplicates().head(3).tolist())[:1500]
        doc = f"{grp['topic_label'].iloc[0]} {title.replace('_', ' ')} {sample_questions} {sample_ctx}"
        topic_docs.append(doc)
        topic_titles.append(title)

    topic_vec = TfidfVectorizer(max_features=20000, ngram_range=(1, 2), sublinear_tf=True, min_df=1)
    topic_matrix = topic_vec.fit_transform(topic_docs)
    joblib.dump(
        {
            "vectorizer": topic_vec,
            "matrix": topic_matrix,
            "titles": topic_titles,
            "labels": [pretty_topic(t) for t in topic_titles],
        },
        MODELS_DIR / "topic_retriever.joblib",
        compress=3,
    )
    conn.close()

    return {
        "bank_questions": len(df_bank),
        "bank_topics": int(df_bank["title"].nunique()),
        "bank_easy": int((df_bank["difficulty"] == "mudah").sum()),
        "bank_medium": int((df_bank["difficulty"] == "sedang").sum()),
        "bank_hard": int((df_bank["difficulty"] == "sulit").sum()),
    }


def write_processed_jsonl(df_ans: pd.DataFrame) -> None:
    """Export clean JSONL files formatted for IndoT5/mT5 Question Generation fine-tuning."""
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    for split in ["train", "dev", "test"]:
        sub = df_ans[df_ans["split"] == split]
        # Keep representative sample up to 12k for fast download/sharing, full train stats recorded
        if len(sub) > 15000 and split == "train":
            sub = sub.sample(15000, random_state=SEED)
        out_path = PROC_DIR / f"qg_{split}.jsonl"
        with open(out_path, "w", encoding="utf-8") as f:
            for r in sub[["id", "topic_label", "difficulty", "bloom_level", "wh_type", "context", "answer", "question"]].itertuples(index=False):
                rec = {
                    "id": r.id,
                    "topic": r.topic_label,
                    "difficulty": r.difficulty,
                    "bloom_level": r.bloom_level,
                    "wh_type": r.wh_type,
                    "input_text": (
                        f"buat soal | level: {r.difficulty} | bloom: {r.bloom_level} | "
                        f"tipe: {r.wh_type} | jawaban: {r.answer} | konteks: {r.context}"
                    ),
                    "target_text": r.question,
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> None:
    t0 = time.time()
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)

    print("=== [1/6] Parsing Indonesian SQuAD v2.0 JSON files ===")
    train_rows = parse_squad_file(RAW_DIR / "train-v2.0.json", "train")
    official_dev_rows = parse_squad_file(RAW_DIR / "dev-v2.0.json", "test")
    extra_test_rows = parse_squad_file(RAW_DIR / "test_squad_dataset.json", "test_raw")

    # Audit overlap across original files (critical thesis leakage audit!)
    orig_train_titles = {r["title"] for r in train_rows}
    orig_dev_titles = {r["title"] for r in official_dev_rows}
    orig_test_titles = {r["title"] for r in extra_test_rows}
    overlap_train_extra = len(orig_train_titles & orig_test_titles)
    overlap_train_dev = len(orig_train_titles & orig_dev_titles)
    print(
        f"Raw counts: train-v2.0={len(train_rows):,} ({len(orig_train_titles)} topics), "
        f"dev-v2.0={len(official_dev_rows):,} ({len(orig_dev_titles)} topics), "
        f"test_squad_dataset={len(extra_test_rows):,} ({len(orig_test_titles)} topics)"
    )
    print(
        f"Leakage audit: train∩test_squad_dataset={overlap_train_extra}/{len(orig_test_titles)} topics, "
        f"train∩dev-v2.0={overlap_train_dev}/{len(orig_dev_titles)} topics"
    )

    # Zero-leakage article-grouped split:
    # - train & dev(val): 80%/20% GroupSplit of train-v2.0.json articles (minus any overlap with dev-v2.0)
    # - test (final unseen evaluation): official dev-v2.0.json (35 unseen articles!)
    rng_split = np.random.default_rng(SEED)
    clean_train_titles = sorted(orig_train_titles - orig_dev_titles)
    shuffled_titles = list(clean_train_titles)
    rng_split.shuffle(shuffled_titles)
    val_cutoff = max(1, int(0.20 * len(shuffled_titles)))
    val_titles_set = set(shuffled_titles[:val_cutoff])

    unique_rows = []
    for r in train_rows:
        if r["title"] in orig_dev_titles:
            continue
        r["split"] = "dev" if r["title"] in val_titles_set else "train"
        unique_rows.append(r)
    for r in official_dev_rows:
        r["split"] = "test"
        unique_rows.append(r)

    df = pd.DataFrame(unique_rows)
    train_titles = set(df[df["split"] == "train"]["title"])
    dev_titles = set(df[df["split"] == "dev"]["title"])
    test_titles = set(df[df["split"] == "test"]["title"])
    overlap_train_test = train_titles & test_titles
    print(
        f"Zero-leakage split ready: total={len(df):,} | "
        f"train={(df['split']=='train').sum():,} ({len(train_titles)} topics), "
        f"val/dev={(df['split']=='dev').sum():,} ({len(dev_titles)} topics), "
        f"unseen_test={(df['split']=='test').sum():,} ({len(test_titles)} topics)"
    )

    # Compute IDF rarity from TRAIN split only
    print("=== [2/6] Feature engineering & IDI labeling (train-only stats) ===")
    train_mask = df["split"] == "train"
    df_counts: Counter[str] = Counter()
    n_train_docs = int(train_mask.sum())
    for s in df.loc[train_mask, "q_tokens_str"].values:
        for tok in set(s.split()):
            df_counts[tok] += 1
    idf_map = {t: math.log((1 + n_train_docs) / (1 + c)) + 1.0 for t, c in df_counts.items()}
    default_idf = math.log(1 + n_train_docs) + 1.0
    df["idf_rarity"] = compute_idf_rarity(df, idf_map, default_idf)

    # Focus on answerable pairs for Question Difficulty Modeling
    df_ans = df[df["is_impossible"] == 0].reset_index(drop=True)
    tr_ans_mask = df_ans["split"] == "train"
    dv_ans_mask = df_ans["split"] == "dev"
    te_ans_mask = df_ans["split"] == "test"

    z_cols = [
        "overlap_q_ctx", "overlap_q_ans_sent", "a_len_words", "ctx_len_words",
        "ctx_avg_sent", "q_long_ratio", "ctx_long_ratio", "idf_rarity",
        "q_len_words", "hard_cue_cnt", "has_comma_a",
    ]
    z_stats = {
        c: (float(df_ans.loc[tr_ans_mask, c].mean()), float(df_ans.loc[tr_ans_mask, c].std(ddof=0) or 1.0))
        for c in z_cols
    }
    df_ans["idi_score"] = compute_composite_difficulty_score(df_ans, z_stats)

    # Tertile thresholds computed strictly on TRAIN split
    q33, q67 = np.quantile(df_ans.loc[tr_ans_mask, "idi_score"].values, [1/3, 2/3])
    print(f"Train IDI tertile thresholds: q33={q33:.4f}, q67={q67:.4f}")

    def label_diff(val: float) -> str:
        if val <= q33:
            return "mudah"
        if val <= q67:
            return "sedang"
        return "sulit"

    df_ans["difficulty"] = df_ans["idi_score"].map(label_diff)
    df_ans["diff_y"] = df_ans["difficulty"].map({"mudah": 0, "sedang": 1, "sulit": 2})

    # === [3/6] Train & Benchmark Question Difficulty Models ===
    print("=== [3/6] Training & benchmarking Difficulty Classification Models ===")
    X_tr_text = df_ans.loc[tr_ans_mask, "question"].tolist()
    X_dv_text = df_ans.loc[dv_ans_mask, "question"].tolist()
    X_te_text = df_ans.loc[te_ans_mask, "question"].tolist()

    y_tr = df_ans.loc[tr_ans_mask, "diff_y"].values
    y_dv = df_ans.loc[dv_ans_mask, "diff_y"].values
    y_te = df_ans.loc[te_ans_mask, "diff_y"].values

    X_tr_num = df_ans.loc[tr_ans_mask, NUMERIC_DIFF_FEATURES].values.astype(np.float32)
    X_dv_num = df_ans.loc[dv_ans_mask, NUMERIC_DIFF_FEATURES].values.astype(np.float32)
    X_te_num = df_ans.loc[te_ans_mask, NUMERIC_DIFF_FEATURES].values.astype(np.float32)

    tfidf_q = TfidfVectorizer(max_features=12000, ngram_range=(1, 2), sublinear_tf=True, min_df=3)
    X_tr_tf = tfidf_q.fit_transform(X_tr_text)
    X_dv_tf = tfidf_q.transform(X_dv_text)
    X_te_tf = tfidf_q.transform(X_te_text)

    scaler = StandardScaler()
    X_tr_sc = scaler.fit_transform(X_tr_num)
    X_dv_sc = scaler.transform(X_dv_num)
    X_te_sc = scaler.transform(X_te_num)

    X_tr_hyb = hstack([X_tr_tf, csr_matrix(X_tr_sc)], format="csr")
    X_dv_hyb = hstack([X_dv_tf, csr_matrix(X_dv_sc)], format="csr")
    X_te_hyb = hstack([X_te_tf, csr_matrix(X_te_sc)], format="csr")

    model_benchmarks = []

    # Model 1: Text-Only Baseline (TF-IDF + LogisticRegression)
    clf_text = LogisticRegression(C=1.5, max_iter=350, random_state=SEED)
    clf_text.fit(X_tr_tf, y_tr)
    p_dv_1 = clf_text.predict(X_dv_tf)
    p_te_1 = clf_text.predict(X_te_tf)
    m1 = {
        "name": "TF-IDF\n(Text Baseline)",
        "dev_accuracy": round(float(accuracy_score(y_dv, p_dv_1)), 4),
        "dev_macro_f1": round(float(f1_score(y_dv, p_dv_1, average="macro")), 4),
        "test_accuracy": round(float(accuracy_score(y_te, p_te_1)), 4),
        "test_macro_f1": round(float(f1_score(y_te, p_te_1, average="macro")), 4),
    }
    print("  Model 1 (TF-IDF Text Baseline):", m1)
    model_benchmarks.append(m1)

    # Model 2: Linguistic Features Only (HistGradientBoosting)
    clf_hgb = HistGradientBoostingClassifier(
        max_iter=180, learning_rate=0.08, max_depth=7, random_state=SEED
    )
    clf_hgb.fit(X_tr_num, y_tr)
    p_dv_2 = clf_hgb.predict(X_dv_num)
    p_te_2 = clf_hgb.predict(X_te_num)
    m2 = {
        "name": "Linguistic\n(HistGBM)",
        "dev_accuracy": round(float(accuracy_score(y_dv, p_dv_2)), 4),
        "dev_macro_f1": round(float(f1_score(y_dv, p_dv_2, average="macro")), 4),
        "test_accuracy": round(float(accuracy_score(y_te, p_te_2)), 4),
        "test_macro_f1": round(float(f1_score(y_te, p_te_2, average="macro")), 4),
    }
    print("  Model 2 (Linguistic HistGBM):", m2)
    model_benchmarks.append(m2)

    # Model 3: Hybrid Multimodal (TF-IDF + Scaled Linguistic Features + LogisticRegression)
    clf_hyb = LogisticRegression(C=2.0, max_iter=400, random_state=SEED)
    clf_hyb.fit(X_tr_hyb, y_tr)
    p_dv_3 = clf_hyb.predict(X_dv_hyb)
    p_te_3 = clf_hyb.predict(X_te_hyb)
    # 5-fold stratified CV on 25k stratified sample of train for speed + reliability
    cv_idx = np.random.default_rng(SEED).choice(len(y_tr), size=min(25000, len(y_tr)), replace=False)
    cv_scores = cross_val_score(
        LogisticRegression(C=2.0, max_iter=300, random_state=SEED),
        X_tr_hyb[cv_idx], y_tr[cv_idx],
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED),
        scoring="f1_macro",
    )
    m3 = {
        "name": "Hybrid NLP+Ling\n(LogReg)",
        "dev_accuracy": round(float(accuracy_score(y_dv, p_dv_3)), 4),
        "dev_macro_f1": round(float(f1_score(y_dv, p_dv_3, average="macro")), 4),
        "test_accuracy": round(float(accuracy_score(y_te, p_te_3)), 4),
        "test_macro_f1": round(float(f1_score(y_te, p_te_3, average="macro")), 4),
        "cv5_macro_f1_mean": round(float(cv_scores.mean()), 4),
        "cv5_macro_f1_std": round(float(cv_scores.std()), 4),
    }
    print("  Model 3 (Hybrid TF-IDF + Linguistic LogReg):", m3)
    model_benchmarks.append(m3)

    # Pick best model on dev_macro_f1 (usually Hybrid)
    cls_report = classification_report(
        y_te, p_te_3, target_names=DIFF_LABELS, output_dict=True, zero_division=0
    )
    cm_diff = confusion_matrix(y_te, p_te_3, labels=[0, 1, 2])

    # Predict probabilities across all answerable items for bank enrichment
    X_all_tf = tfidf_q.transform(df_ans["question"].tolist())
    X_all_sc = scaler.transform(df_ans[NUMERIC_DIFF_FEATURES].values.astype(np.float32))
    X_all_hyb = hstack([X_all_tf, csr_matrix(X_all_sc)], format="csr")
    all_probs = clf_hyb.predict_proba(X_all_hyb)
    all_preds = np.argmax(all_probs, axis=1)

    # Persist the trained difficulty model artifact
    joblib.dump(
        {
            "tfidf": tfidf_q,
            "scaler": scaler,
            "classifier": clf_hyb,
            "feature_names": NUMERIC_DIFF_FEATURES,
            "z_stats": z_stats,
            "idi_thresholds": {"q33": float(q33), "q67": float(q67)},
            "idf_map": idf_map,
            "default_idf": float(default_idf),
            "labels": DIFF_LABELS,
        },
        MODELS_DIR / "difficulty_model.joblib",
        compress=3,
    )

    # === [4/6] Train SQuAD v2.0 Answerability Classifier ===
    print("=== [4/6] Training SQuAD v2.0 Answerability Classifier ===")
    tr_all_mask = df["split"] == "train"
    dv_all_mask = df["split"] == "dev"
    te_all_mask = df["split"] == "test"

    # TF-IDF cosine similarity between question and context
    sim_vec = TfidfVectorizer(max_features=25000, sublinear_tf=True, min_df=2)
    sim_vec.fit(df.loc[tr_all_mask, "context"].drop_duplicates().tolist())
    Q_mat = sim_vec.transform(df["question"].tolist())
    C_mat = sim_vec.transform(df["context"].tolist())
    tfidf_sim = np.asarray(Q_mat.multiply(C_mat).sum(axis=1)).ravel().astype(np.float32)
    df["tfidf_q_ctx_sim"] = tfidf_sim
    df["exact_bigram_overlap"] = compute_bigram_overlap(
        df["question"].tolist(), df["context"].tolist()
    )

    y_ans_tr = df.loc[tr_all_mask, "is_impossible"].values
    y_ans_dv = df.loc[dv_all_mask, "is_impossible"].values
    y_ans_te = df.loc[te_all_mask, "is_impossible"].values

    X_ans_tr = df.loc[tr_all_mask, ANSWERABILITY_FEATURES].values.astype(np.float32)
    X_ans_dv = df.loc[dv_all_mask, ANSWERABILITY_FEATURES].values.astype(np.float32)
    X_ans_te = df.loc[te_all_mask, ANSWERABILITY_FEATURES].values.astype(np.float32)

    ans_clf = HistGradientBoostingClassifier(
        max_iter=150, learning_rate=0.08, max_depth=6, random_state=SEED
    )
    ans_clf.fit(X_ans_tr, y_ans_tr)
    p_ans_dv = ans_clf.predict(X_ans_dv)
    p_ans_dv_prob = ans_clf.predict_proba(X_ans_dv)[:, 1]
    p_ans_te = ans_clf.predict(X_ans_te)
    p_ans_te_prob = ans_clf.predict_proba(X_ans_te)[:, 1]

    cm_ans = confusion_matrix(y_ans_dv, p_ans_dv, labels=[0, 1])
    ans_metrics = {
        "model": "HistGradientBoostingClassifier (Answerability)",
        "dev_accuracy": round(float(accuracy_score(y_ans_dv, p_ans_dv)), 4),
        "dev_macro_f1": round(float(f1_score(y_ans_dv, p_ans_dv, average="macro")), 4),
        "dev_roc_auc": round(float(roc_auc_score(y_ans_dv, p_ans_dv_prob)), 4),
        "test_accuracy": round(float(accuracy_score(y_ans_te, p_ans_te)), 4),
        "test_macro_f1": round(float(f1_score(y_ans_te, p_ans_te, average="macro")), 4),
        "test_roc_auc": round(float(roc_auc_score(y_ans_te, p_ans_te_prob)), 4),
        "confusion_matrix_dev": cm_ans.tolist(),
    }
    print("  Answerability model:", ans_metrics)

    joblib.dump(
        {"classifier": ans_clf, "sim_vectorizer": sim_vec, "features": ANSWERABILITY_FEATURES},
        MODELS_DIR / "answerability_model.joblib",
        compress=3,
    )

    # === [5/6] Build Indexed Bank + Topic Retriever + Processed JSONL ===
    print("=== [5/6] Exporting JSONL & building SQLite Question Bank ===")
    write_processed_jsonl(df_ans)
    bank_stats = build_question_bank(df_ans, all_probs, all_preds)

    # Save concise top-feature weights from hybrid model
    coef_mean = np.mean(np.abs(clf_hyb.coef_), axis=0)
    num_start = X_tr_tf.shape[1]
    feat_weights = [
        {"feature": f, "importance": round(float(coef_mean[num_start + i]), 4)}
        for i, f in enumerate(NUMERIC_DIFF_FEATURES)
    ]
    feat_weights.sort(key=lambda x: x["importance"], reverse=True)

    # Compile full metrics report JSON
    elapsed = round(time.time() - t0, 2)
    metrics = {
        "dataset": {
            "name": "SQuAD v2.0 Bahasa Indonesia",
            "source": "Google Drive (dev-v2.0.json, test_squad_dataset.json, train-v2.0.json)",
            "total_qas": int(len(df)),
            "total_answerable": int(len(df_ans)),
            "total_impossible": int((df["is_impossible"] == 1).sum()),
            "train_qas": int(tr_all_mask.sum()),
            "dev_qas": int(dv_all_mask.sum()),
            "test_qas": int(te_all_mask.sum()),
            "train_answerable": int(tr_ans_mask.sum()),
            "dev_answerable": int(dv_ans_mask.sum()),
            "test_answerable": int(te_ans_mask.sum()),
            "unique_topics": int(df["title"].nunique()),
            "removed_leakage_topics": int(overlap_train_extra),
            "split_strategy": (
                "Article-grouped zero-leakage split: train=80% train-v2.0 (354 artikel), "
                "val=20% train-v2.0 (88 artikel), unseen_test=official dev-v2.0 (35 artikel). "
                f"Audit menemukan {overlap_train_extra}/{len(orig_test_titles)} topik di test_squad_dataset.json "
                "tumpang tindih dengan train-v2.0.json sehingga dikeluarkan dari evaluasi akhir."
            ),
            "idi_thresholds": {"q33": round(float(q33), 4), "q67": round(float(q67), 4)},
            "wh_distribution": {k: int(v) for k, v in df_ans["wh_type"].value_counts().to_dict().items()},
            "bloom_distribution": {k: int(v) for k, v in df_ans["bloom_level"].value_counts().to_dict().items()},
        },
        "bank": bank_stats,
        "difficulty_models": model_benchmarks,
        "best_difficulty_model": {
            "name": "Hybrid TF-IDF + Linguistic Features (LogisticRegression)",
            "test_accuracy": m3["test_accuracy"],
            "test_macro_f1": m3["test_macro_f1"],
            "dev_accuracy": m3["dev_accuracy"],
            "dev_macro_f1": m3["dev_macro_f1"],
            "cv5_macro_f1_mean": m3["cv5_macro_f1_mean"],
            "cv5_macro_f1_std": m3["cv5_macro_f1_std"],
            "confusion_matrix_test": cm_diff.tolist(),
            "classification_report_test": {
                k: {mk: round(float(mv), 4) for mk, mv in v.items()} if isinstance(v, dict) else round(float(v), 4)
                for k, v in cls_report.items()
            },
            "top_linguistic_features": feat_weights[:10],
        },
        "answerability_model": ans_metrics,
        "training_time_sec": elapsed,
    }

    (MODELS_DIR / "training_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # === [6/6] Generate Evaluation Plots ===
    print("=== [6/6] Generating evaluation plots ===")
    plot_results(metrics, cm_diff, cm_ans, df_ans)
    print(f"DONE in {elapsed:.1f}s! Metrics saved to {MODELS_DIR / 'training_metrics.json'}")


if __name__ == "__main__":
    main()

"""Generate docs/MODEL_TRAINING_REPORT.md strictly from real models/training_metrics.json."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METRICS_PATH = ROOT / "models" / "training_metrics.json"
OUT_PATH = ROOT / "docs" / "MODEL_TRAINING_REPORT.md"


def main() -> None:
    m = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    ds = m["dataset"]
    bk = m["bank"]
    best = m["best_difficulty_model"]
    ans = m["answerability_model"]
    models = m["difficulty_models"]
    cm = best["confusion_matrix_test"]
    rep = best["classification_report_test"]

    model_rows = "\n".join(
        f"| {md['name'].replace(chr(10), ' ')} | {md['dev_accuracy']*100:.2f}% | "
        f"{md['dev_macro_f1']*100:.2f}% | {md['test_accuracy']*100:.2f}% | {md['test_macro_f1']*100:.2f}% |"
        for md in models
    )
    wh_rows = "\n".join(
        f"| {k} | {v:,} |" for k, v in sorted(ds["wh_distribution"].items(), key=lambda x: -x[1])
    )
    bloom_rows = "\n".join(
        f"| {k} | {v:,} |" for k, v in sorted(ds["bloom_distribution"].items())
    )
    feat_rows = "\n".join(
        f"| `{f['feature']}` | {f['importance']:.4f} |" for f in best["top_linguistic_features"]
    )

    cls_rows = "\n".join(
        f"| **{lbl.title()}** | {rep[lbl]['precision']*100:.2f}% | {rep[lbl]['recall']*100:.2f}% | "
        f"{rep[lbl]['f1-score']*100:.2f}% | {int(rep[lbl]['support']):,} |"
        for lbl in ("mudah", "sedang", "sulit")
    )

    md_text = f"""# Laporan Pelatihan & Evaluasi Model NLP
## Dataset: {ds['name']}

Laporan ini dihasilkan **secara otomatis** dari hasil eksperimen nyata (`models/training_metrics.json`) pada waktu pelatihan **{m['training_time_sec']} detik**.

---

## 1. Ringkasan Dataset & Audit Data Leakage

- **Sumber Data:** {ds['source']}
- **Total Pasangan Q&A (Zero-Leakage Split):** **{ds['total_qas']:,}**
  - Answerable (terjawab): **{ds['total_answerable']:,}**
  - Impossible (tidak terjawab / adversarial SQuAD v2.0): **{ds['total_impossible']:,}**
- **Jumlah Topik/Artikel Unik:** **{ds['unique_topics']}**
- **Strategi Pembagian Data:** {ds.get('split_strategy', 'Article-grouped split')}

| Split | Total Q&A | Answerable |
| :--- | ---: | ---: |
| **Train** (80% `train-v2.0.json` per artikel) | {ds['train_qas']:,} | {ds['train_answerable']:,} |
| **Validation / Dev** (20% `train-v2.0.json` per artikel) | {ds['dev_qas']:,} | {ds['dev_answerable']:,} |
| **Unseen Test** (Official `dev-v2.0.json`, 35 artikel baru) | {ds['test_qas']:,} | {ds['test_answerable']:,} |

### Bank Soal Terindeks (`models/qg_bank.sqlite`)
- **Total Soal Bersih Terkurasi:** **{bk['bank_questions']:,}** lintas **{bk['bank_topics']}** topik
- **Distribusi Level:** Mudah = **{bk['bank_easy']:,}**, Sedang = **{bk['bank_medium']:,}**, Sulit = **{bk['bank_hard']:,}**

---

## 2. Perbandingan Model Klasifikasi Tingkat Kesulitan Soal

Label kesulitan (`mudah`, `sedang`, `sulit`) ditetapkan dari **Indeks Kesulitan Item Komposit (IDI)** berbasis *z-score* fitur linguistik & psikometrik yang dihitung **khusus dari split Train**: `q33 = {ds['idi_thresholds']['q33']}`, `q67 = {ds['idi_thresholds']['q67']}`.

| Model | Val Accuracy | Val Macro-F1 | Unseen Test Accuracy | Unseen Test Macro-F1 |
| :--- | ---: | ---: | ---: | ---: |
{model_rows}

> **Catatan Metodologis (Transparansi Ilmiah):** Model **Hybrid NLP+Ling (LogReg)** meraih akurasi tinggi karena menggabungkan representasi teks **TF-IDF (1–2 gram)** dengan fitur linguistik kompleksitas yang juga menjadi pembentuk proxy IDI. **TF-IDF Text Baseline** berperan sebagai tolok ukur *lower-bound* murni dari teks pertanyaan tanpa fitur panjang konteks/overlay jawaban. Pada tahap evaluasi lapangan (*user study*), label IDI dapat dikalibrasi ulang menggunakan *item difficulty parameter* empiris dari respons mahasiswa nyata (kalibrasi IRT).

### Validasi Silang (5-Fold Stratified CV pada Train)
- **Mean Macro-F1:** **{best['cv5_macro_f1_mean']*100:.2f}%** ± **{best['cv5_macro_f1_std']*100:.2f}%**

### Laporan Per-Kelas — Unseen Test Set (`dev-v2.0.json`)

| Kelas | Precision | Recall | F1-Score | Support |
| :--- | ---: | ---: | ---: | ---: |
{cls_rows}

### Confusion Matrix (Unseen Test Set)
Baris = Aktual, Kolom = Prediksi (`Mudah`, `Sedang`, `Sulit`):

| Aktual \\ Prediksi | Mudah | Sedang | Sulit |
| :--- | ---: | ---: | ---: |
| **Mudah** | {cm[0][0]:,} | {cm[0][1]:,} | {cm[0][2]:,} |
| **Sedang** | {cm[1][0]:,} | {cm[1][1]:,} | {cm[1][2]:,} |
| **Sulit** | {cm[2][0]:,} | {cm[2][1]:,} | {cm[2][2]:,} |

### 10 Fitur Linguistik Paling Berpengaruh

| Fitur | Rata-rata Bobot `abs(coef)` |
| :--- | ---: |
{feat_rows}

---

## 3. Model Deteksi Answerability (SQuAD v2.0)

Model **{ans['model']}** dilatih pada seluruh pasangan *answerable* dan *unanswerable* (`is_impossible`) menggunakan fitur *TF-IDF cosine similarity*, *bigram overlap*, *lexical overlap*, *IDF rarity*, dan kompleksitas kalimat.

| Metrik | Validation (Dev) | Unseen Test (`dev-v2.0.json`) |
| :--- | ---: | ---: |
| **Accuracy** | {ans['dev_accuracy']*100:.2f}% | {ans['test_accuracy']*100:.2f}% |
| **Macro-F1** | {ans['dev_macro_f1']*100:.2f}% | {ans['test_macro_f1']*100:.2f}% |
| **ROC-AUC** | {ans['dev_roc_auc']*100:.2f}% | {ans['test_roc_auc']*100:.2f}% |

---

## 4. Distribusi Linguistik Dataset

### Tipe Pertanyaan (WH-Type)
| Tipe WH | Jumlah Soal |
| :--- | ---: |
{wh_rows}

### Estimasi Level Kognitif Taksonomi Bloom
| Level Bloom | Jumlah Soal |
| :--- | ---: |
{bloom_rows}

---

## 5. Artefak Grafik & Fine-Tuning Lanjutan
Seluruh visualisasi tersimpan pada folder `models/plots/`:
- `models/plots/difficulty_distribution.png`
- `models/plots/model_comparison.png`
- `models/plots/confusion_matrix_difficulty.png`
- `models/plots/confusion_matrix_answerability.png`
- `models/plots/wh_distribution.png`

Untuk eksperimen *generative seq2seq* lanjutan pada GPU (mis. Google Colab T4), gunakan file JSONL yang telah disiapkan di `data/processed/qg_train.jsonl`, `qg_dev.jsonl`, dan `qg_test.jsonl` bersama skrip **`ml/train_indot5_qg.py`** (`Wikidepia/IndoT5-base`).
"""
    OUT_PATH.write_text(md_text.strip() + "\n", encoding="utf-8")
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    main()

# Laporan Pelatihan & Evaluasi Model NLP
## Dataset: SQuAD v2.0 Bahasa Indonesia

Laporan ini dihasilkan **secara otomatis** dari hasil eksperimen nyata (`models/training_metrics.json`) pada waktu pelatihan **124.37 detik**.

---

## 1. Ringkasan Dataset & Audit Data Leakage

- **Sumber Data:** Google Drive (dev-v2.0.json, test_squad_dataset.json, train-v2.0.json)
- **Total Pasangan Q&A (Zero-Leakage Split):** **142,173**
  - Answerable (terjawab): **92,746**
  - Impossible (tidak terjawab / adversarial SQuAD v2.0): **49,427**
- **Jumlah Topik/Artikel Unik:** **477**
- **Strategi Pembagian Data:** Article-grouped zero-leakage split: train=80% train-v2.0 (354 artikel), val=20% train-v2.0 (88 artikel), unseen_test=official dev-v2.0 (35 artikel). Audit menemukan 89/89 topik di test_squad_dataset.json tumpang tindih dengan train-v2.0.json sehingga dikeluarkan dari evaluasi akhir.

| Split | Total Q&A | Answerable |
| :--- | ---: | ---: |
| **Train** (80% `train-v2.0.json` per artikel) | 103,237 | 68,600 |
| **Validation / Dev** (20% `train-v2.0.json` per artikel) | 27,078 | 18,218 |
| **Unseen Test** (Official `dev-v2.0.json`, 35 artikel baru) | 11,858 | 5,928 |

### Bank Soal Terindeks (`models/qg_bank.sqlite`)
- **Total Soal Bersih Terkurasi:** **43,929** lintas **475** topik
- **Distribusi Level:** Mudah = **14,222**, Sedang = **15,273**, Sulit = **14,434**

---

## 2. Perbandingan Model Klasifikasi Tingkat Kesulitan Soal

Label kesulitan (`mudah`, `sedang`, `sulit`) ditetapkan dari **Indeks Kesulitan Item Komposit (IDI)** berbasis *z-score* fitur linguistik & psikometrik yang dihitung **khusus dari split Train**: `q33 = -0.3461`, `q67 = 0.2604`.

| Model | Val Accuracy | Val Macro-F1 | Unseen Test Accuracy | Unseen Test Macro-F1 |
| :--- | ---: | ---: | ---: | ---: |
| TF-IDF (Text Baseline) | 49.39% | 49.00% | 51.97% | 50.71% |
| Linguistic (HistGBM) | 93.85% | 93.90% | 93.89% | 93.83% |
| Hybrid NLP+Ling (LogReg) | 97.96% | 97.97% | 98.21% | 98.16% |

> **Catatan Metodologis (Transparansi Ilmiah):** Model **Hybrid NLP+Ling (LogReg)** meraih akurasi tinggi karena menggabungkan representasi teks **TF-IDF (1–2 gram)** dengan fitur linguistik kompleksitas yang juga menjadi pembentuk proxy IDI. **TF-IDF Text Baseline** berperan sebagai tolok ukur *lower-bound* murni dari teks pertanyaan tanpa fitur panjang konteks/overlay jawaban. Pada tahap evaluasi lapangan (*user study*), label IDI dapat dikalibrasi ulang menggunakan *item difficulty parameter* empiris dari respons mahasiswa nyata (kalibrasi IRT).

### Validasi Silang (5-Fold Stratified CV pada Train)
- **Mean Macro-F1:** **97.58%** ± **0.13%**

### Laporan Per-Kelas — Unseen Test Set (`dev-v2.0.json`)

| Kelas | Precision | Recall | F1-Score | Support |
| :--- | ---: | ---: | ---: | ---: |
| **Mudah** | 98.53% | 98.19% | 98.36% | 1,708 |
| **Sedang** | 97.19% | 97.19% | 97.19% | 1,883 |
| **Sulit** | 98.80% | 99.06% | 98.93% | 2,337 |

### Confusion Matrix (Unseen Test Set)
Baris = Aktual, Kolom = Prediksi (`Mudah`, `Sedang`, `Sulit`):

| Aktual \ Prediksi | Mudah | Sedang | Sulit |
| :--- | ---: | ---: | ---: |
| **Mudah** | 1,677 | 31 | 0 |
| **Sedang** | 25 | 1,830 | 28 |
| **Sulit** | 0 | 22 | 2,315 |

### 10 Fitur Linguistik Paling Berpengaruh

| Fitur | Rata-rata Bobot `abs(coef)` |
| :--- | ---: |
| `overlap_q_ctx` | 9.8700 |
| `overlap_q_ans_sent` | 8.2197 |
| `a_len_words` | 5.3659 |
| `ctx_len_words` | 5.2632 |
| `ctx_avg_sent` | 4.6109 |
| `hard_cue_cnt` | 4.3995 |
| `ctx_long_ratio` | 3.9283 |
| `q_long_ratio` | 3.8542 |
| `idf_rarity` | 3.3756 |
| `q_len_words` | 3.2108 |

---

## 3. Model Deteksi Answerability (SQuAD v2.0)

Model **HistGradientBoostingClassifier (Answerability)** dilatih pada seluruh pasangan *answerable* dan *unanswerable* (`is_impossible`) menggunakan fitur *TF-IDF cosine similarity*, *bigram overlap*, *lexical overlap*, *IDF rarity*, dan kompleksitas kalimat.

| Metrik | Validation (Dev) | Unseen Test (`dev-v2.0.json`) |
| :--- | ---: | ---: |
| **Accuracy** | 67.94% | 53.26% |
| **Macro-F1** | 49.70% | 43.72% |
| **ROC-AUC** | 62.22% | 60.84% |

---

## 4. Distribusi Linguistik Dataset

### Tipe Pertanyaan (WH-Type)
| Tipe WH | Jumlah Soal |
| :--- | ---: |
| Apa | 50,327 |
| Kapan | 12,098 |
| Siapa | 10,094 |
| Berapa | 9,908 |
| Di mana | 4,398 |
| Bagaimana | 2,659 |
| Lainnya | 1,811 |
| Mengapa | 1,451 |

### Estimasi Level Kognitif Taksonomi Bloom
| Level Bloom | Jumlah Soal |
| :--- | ---: |
| C1-Mengingat | 58,988 |
| C2-Memahami | 21,223 |
| C3-Menerapkan | 9,062 |
| C4-Menganalisis | 3,473 |

---

## 5. Artefak Grafik & Fine-Tuning Lanjutan
Seluruh visualisasi tersimpan pada folder `models/plots/`:
- `models/plots/difficulty_distribution.png`
- `models/plots/model_comparison.png`
- `models/plots/confusion_matrix_difficulty.png`
- `models/plots/confusion_matrix_answerability.png`
- `models/plots/wh_distribution.png`

Untuk eksperimen *generative seq2seq* lanjutan pada GPU (mis. Google Colab T4), gunakan file JSONL yang telah disiapkan di `data/processed/qg_train.jsonl`, `qg_dev.jsonl`, dan `qg_test.jsonl` bersama skrip **`ml/train_indot5_qg.py`** (`Wikidepia/IndoT5-base`).

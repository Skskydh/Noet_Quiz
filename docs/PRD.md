# Product Requirements Document (PRD)
## Qubo — Agent NLP Generator Soal Adaptif Berbasis Personalization Matrix

| Atribut | Detail |
| :--- | :--- |
| **Nama Produk** | **Qubo** (*Adaptive Quiz Buddy*) |
| **Judul Tugas Akhir** | Pengembangan Agent NLP Generator Soal Adaptif Berbasis Personalization Matrix untuk Penyesuaian Tingkat Kesulitan Real-Time |
| **Versi Dokumen** | 1.0 (Production Prototype) |
| **Dataset Utama** | SQuAD v2.0 Bahasa Indonesia (`train-v2.0.json`, `dev-v2.0.json`, `test_squad_dataset.json`) |
| **Platform** | Web Application (Responsive Desktop & Mobile) |
| **Bahasa** | Bahasa Indonesia |

---

## 1. Latar Belakang & Rumusan Masalah

Proses latihan soal konvensional umumnya bersifat **statis** dan seragam bagi seluruh pelajar: soal terlalu mudah bagi pelajar mahir sehingga menimbulkan kebosanan, atau terlalu sulit bagi pemula sehingga menurunkan motivasi belajar. Selain itu, sistem kuis tradisional jarang menyimpan memori longitudinal lintas materi (*Personalization Matrix*) untuk mengkalibrasi tingkat kesulitan secara **real-time** berdasarkan akurasi, kemiripan semantik jawaban, waktu respons, dan *streak* pengguna.

**Qubo** hadir sebagai chatbot edukasi berbasis *Natural Language Processing* (NLP) yang menggabungkan:
1. **Model Klasifikasi Tingkat Kesulitan Soal** yang dilatih pada dataset SQuAD v2.0 Bahasa Indonesia menggunakan pendekatan *Hybrid TF-IDF + Linguistic Features*.
2. **Model Deteksi Answerability (SQuAD v2.0)** untuk memverifikasi apakah pertanyaan dapat dijawab dari konteks.
3. **Personalization Matrix** per pengguna × topik × tingkat kesulitan × level kognitif Bloom.
4. **Mesin Penyesuaian Kesulitan Real-Time** berbasis *Item Response Theory (IRT 2PL)* / *Elo hybrid update*.

---

## 2. Tujuan Produk & Indikator Keberhasilan

| Tujuan | Metrik Keberhasilan |
| :--- | :--- |
| Menghasilkan soal adaptif berkualitas dalam Bahasa Indonesia | Bank soal terindeks > 25.000 pasangan soal-jawaban bersih lintas 400+ topik + QG otomatis dari paragraf bebas |
| Menyesuaikan tingkat kesulitan secara real-time | Perubahan skor kemampuan (`θ`) dan level (`Mudah` / `Sedang` / `Sulit`) terjadi otomatis < 300 ms setelah jawaban dikirim |
| Menyediakan evaluasi NLP objektif & terukur | Benchmark 3 model (Text Baseline vs Linguistic HistGBM vs Hybrid NLP+Ling) dengan *zero-leakage article-grouped split* |
| Pengalaman belajar personal & menyenangkan | Autentikasi akun, histori chat tersimpan per sesi, dashboard heatmap Personalization Matrix, maskot Qubo Squad interaktif |

---

## 3. Target Pengguna & Persona

1. **Mahasiswa / Pelajar (Primary User):** Membutuhkan latihan soal interaktif sesuai materi yang sedang dipelajari, dengan umpan balik instan, petunjuk (*hint*) bertahap, dan visualisasi perkembangan.
2. **Dosen / Penguji Tugas Akhir (Secondary User):** Membutuhkan dokumentasi PRD, alur sistem, audit *data leakage*, metrik evaluasi model (Accuracy, Macro-F1, Confusion Matrix, ROC-AUC), serta skrip *fine-tuning* lanjutan (`IndoT5`).

---

## 4. Fitur Utama (Functional Requirements)

### FR-01: Autentikasi & Manajemen Sesi Pengguna
- Registrasi akun baru (`nama`, `email`, `password` di-hash dengan **PBKDF2-HMAC-SHA256** + salt acak 16-byte).
- Login dengan token bertanda tangan **HMAC-SHA256** (masa berlaku 7 hari).
- Endpoint `/api/auth/me` untuk mempertahankan sesi pengguna secara aman.

### FR-02: Chatbot Pembelajaran Adaptif & Histori Percakapan
- Setiap pengguna memiliki daftar **histori sesi chat** tersimpan di SQLite (dapat dilanjutkan kapan saja atau dihapus).
- Mendukung **3 mode interaksi percakapan**:
  1. **Pencarian Topik Alami:** Contoh *"Buatkan soal tentang Oksigen"* atau *"Latihan Mesin Uap"* → dicocokkan dengan *TF-IDF Topic Retriever*.
  2. **Generasi Soal dari Materi Mandiri:** Pengguna menempel paragraf catatan kuliah (≥ 140 karakter / ≥ 26 kata) → Qubo mengekstrak kandidat pertanyaan (`Kapan`, `Apa`, `Mengapa`, `Bagaimana`, atau *cloze*), memprediksi kesulitannya dengan model terlatih, lalu menyajikannya sebagai kuis.
  3. **Kontrol Percakapan:** Perintah `"lanjut"`, `"soal berikutnya"`, `"progres saya"`, atau pemilihan level manual (`Auto`, `Mudah`, `Sedang`, `Sulit`).

### FR-03: Kartu Soal Interaktif (MCQ & Esai Singkat)
- **Pilihan Ganda (MCQ):** 1 jawaban benar + 3 pengecoh (*distractors*) cerdas bertipe entitas/topik serupa (mis. tahun dengan tahun, nama dengan nama).
- **Esai Singkat:** Dinilai dengan kombinasi metrik NLP: **SQuAD Exact Match (EM)**, **Token-level F1**, dan **Character n-gram TF-IDF Cosine Similarity**.
- **Progressive Hint:** Menampilkan jumlah kata, huruf awal, dan kalimat kunci yang disamarkan (`[ . . . ]`).
- **Tampilan Konteks Fleksibel:** Paragraf sumber otomatis terbuka untuk level Mudah dan dapat dibuka/tutup di level Sedang/Sulit.

### FR-04: Personalization Matrix & Penyesuaian Kesulitan Real-Time
- Setiap jawaban memperbarui baris matriks `(user_id, topic)` secara atomik:
  - Skor kemampuan `θ ∈ [-2.2, +2.2]`
  - Skor penguasaan *mastery* (`0% – 100%`)
  - Akurasi spesifik pada masing-masing level (`Mudah`, `Sedang`, `Sulit`)
  - *Streak* jawaban benar/salah berturut-turut
  - Rata-rata skor F1 & waktu respons
- Level soal berikutnya ditentukan otomatis berdasarkan `θ` efektif + momentum *streak*.

### FR-05: Dashboard Perkembangan & Rekomendasi Materi
- Kartu KPI: Materi Dipelajari, Akurasi Keseluruhan, Skor Kemampuan `θ`, Topik Dikuasai (`mastery ≥ 75%`).
- **Kurva Adaptasi `θ` Real-Time** (*line chart*).
- **Akurasi per Tingkat Kesulitan** (*bar chart* warna Mili/Bimo/Roka).
- **Heatmap Personalization Matrix** (Topik × Mudah/Sedang/Sulit + *Mastery Progress Bar* + tombol latihan ulang).
- **Rekomendasi Qubo** untuk topik dengan skor terendah.

### FR-06: Transparansi Evaluasi Model & Dokumentasi Terintegrasi
- Modal **PRD, Alur Sistem, Maskot, & Evaluasi NLP** dapat dibuka langsung dari navbar landing page maupun workspace chat.
- Menampilkan grafik evaluasi nyata hasil training (`model_comparison.png`, `confusion_matrix_difficulty.png`, `difficulty_distribution.png`, `wh_distribution.png`).

---

## 5. Non-Functional Requirements (NFR)

| Aspek | Target |
| :--- | :--- |
| **Performa Inferensi** | Pengambilan soal & prediksi kesulitan < 150 ms; evaluasi jawaban & update matriks < 100 ms |
| **Keamanan** | Password di-hash PBKDF2-SHA256; token bertanda tangan HMAC; jawaban benar tidak dikirim ke klien sebelum soal dijawab |
| **Ketersediaan Offline** | Seluruh model (`.joblib`), bank soal (`.sqlite`), dan database pengguna berjalan lokal tanpa ketergantungan API eksternal |
| **Responsivitas UI** | Tampilan ramah desktop (`1440px`), tablet, dan mobile (`390px`) |
| **Reproduksibilitas Akademik** | Random seed tetap (`SEED = 42`), audit *data leakage* terdokumentasi, skrip *fine-tuning* GPU (`IndoT5`) disertakan |

---

## 6. Batasan & Pengembangan Selanjutnya (Roadmap)

1. **Saat ini (v1.0):** Inferensi lokal cepat berbasis model terlatih scikit-learn (*Hybrid TF-IDF + Linguistic Features*), bank soal SQuAD v2.0 Indonesia, dan generator soal berbasis pola linguistik untuk paragraf bebas.
2. **Pengembangan v2.0 (Opsional GPU):** Menjalankan `ml/train_indot5_qg.py` pada Google Colab T4 GPU untuk mengganti/melengkapi generasi soal paragraf bebas dengan model seq2seq `Wikidepia/IndoT5-base` memakai file `data/processed/qg_*.jsonl` yang sudah siap pakai.
3. **Pengembangan v3.0:** Penambahan *Spaced Repetition (SM-2)*, mode ujian berwaktu, serta ekspor laporan PDF perkembangan belajar mahasiswa.

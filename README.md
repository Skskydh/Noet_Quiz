# Noet — Teman Belajar & Generator Kuis Adaptif Berbasis Personalization Matrix

[![CI/CD Pipeline](https://github.com/Skskydh/noet-quiz/actions/workflows/ci.yml/badge.svg)](https://github.com/Skskydh/noet-quiz/actions/workflows/ci.yml)
![Release](https://img.shields.io/badge/Release-v1.1.0-3B4D9B)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Starlette](https://img.shields.io/badge/Backend-Starlette%20ASGI-009688)
![React](https://img.shields.io/badge/Frontend-React%2018%20%2B%20TypeScript-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Build-Vite%206-646CFF?logo=vite&logoColor=white)
![QA](https://img.shields.io/badge/QA%20Regression-42%2F42%20(100%25)-22C55E)
![License](https://img.shields.io/badge/License-MIT-green)

**Noet** adalah aplikasi web chatbot edukasi adaptif yang dikembangkan sebagai bagian dari Tugas Akhir Program Studi **Teknik Informatika, Fakultas Sains dan Teknologi, UIN Sunan Gunung Djati Bandung** dengan judul:

> *"Pengembangan Agent NLP Generator Soal Adaptif Berbasis Personalization Matrix untuk Penyesuaian Tingkat Kesulitan Real-Time"*

Kalau diibaratkan sebagai teman belajar, Noet bukan sekadar aplikasi kuis biasa yang melempar pertanyaan acak. Kamu bisa mengunggah catatan kuliah (`.pdf`, `.docx`, `.txt`, `.md`, bahkan foto catatan), berdiskusi dulu untuk memahami konsep atau meminta tabel perbandingan, lalu mengerjakan kuis pilihan ganda yang tingkat kesulitannya ikut menyesuaikan kemampuanmu. Setelah selesai, Noet tidak hanya memberi tahu *benar* atau *salah*, tetapi juga menjelaskan **kenapa** jawabanmu kurang tepat dan bagian mana yang sebaiknya diulang.

---

## 🧠 Cara Kerja Sistem (Arsitektur Hybrid — Penting Buat Diskusi Teknis & Sidang)

```mermaid
flowchart LR
    U["Pengguna\n(Web React 18 + Vite 6)"] -->|REST JSON + JWT| API["Backend Starlette ASGI\n(Auth, Intent Router, Guardrail)"]
    API --> DOC["Ekstraktor Materi\n(PDF / DOCX / TXT / OCR)"]
    API --> NLP["Model NLP Lokal\n(SQuAD v2.0 ID · 98,21% Acc)"]
    API --> LLM["Failover Multi-LLM (.env)\nGroq -> Gemini -> Grok -> OpenAI"]
    API --> PM["Personalization Matrix\n(IRT / Elo Hybrid Real-Time)"]
    API <--> DB[("SQLite app.db\n9 Tabel Relasional")]
    NLP <--> BANK[("SQLite qg_bank.sqlite\n43.929 Soal · 475 Topik")]
```

Salah satu pertanyaan yang paling sering muncul dari mahasiswa Teknik Informatika saat melihat proyek seperti ini adalah: *"Apakah aplikasi ini melakukan training setiap kali user upload PDF, atau sepenuhnya memakai LLM?"*

Jawabannya: **Noet menggunakan arsitektur *hybrid*** yang membagi tugas ke **tiga lapisan** berbeda agar tetap akurat, cepat, dan masuk akal secara komputasi:

### 1. Model NLP Lokal yang Benar-Benar Di-training Sendiri (Offline Training)
Proses pelatihan dilakukan **satu kali secara offline** menggunakan skrip [`ml/preprocess_and_train.py`](ml/preprocess_and_train.py) pada dataset **SQuAD v2.0 Bahasa Indonesia (142.173 pasangan tanya-jawab)** dengan pembagian data berbasis artikel (*article-grouped split*) agar tidak terjadi kebocoran data (*zero-leakage*). Hasilnya berupa tiga artefak model lokal di folder `models/`:

- **`difficulty_model.joblib` (Hybrid TF-IDF + Fitur Linguistik, `LogisticRegression`)** — mengklasifikasikan tingkat kesulitan sebuah soal ke dalam tiga kelas (*Mudah*, *Sedang*, *Sulit*) berdasarkan struktur kata, kompleksitas kalimat, serta tipe pertanyaan.
- **`answerability_model.joblib` (`HistGradientBoostingClassifier`)** — menilai apakah sebuah pertanyaan layak dan memiliki jawaban eksplisit di dalam konteks bacaan.
- **`topic_retriever.joblib` (TF-IDF Retriever)** — mencocokkan topik pilihan pengguna dengan bank soal terkurasi **`qg_bank.sqlite`** berisi **43.929 soal** dari **475 topik**.

> **Catatan teknis:** Saat pengguna mengunggah file PDF atau catatan baru, aplikasi **tidak melatih ulang bobot model dari nol**, karena proses tersebut lambat dan mahal secara komputasi.

### 2. Pretrained LLM via API (Inference, Tanpa Training Ulang Bobot)
Untuk menghasilkan pertanyaan yang luwes, memahami konteks dokumen panjang, dan memberi penjelasan layaknya tutor, [`ml/llm_qg.py`](ml/llm_qg.py) memanggil **pretrained Large Language Model (LLM)** lewat API dengan skema *prompt engineering* terstruktur dan **failover otomatis** (`Groq → Gemini → xAI Grok → OpenAI`):

- Membuat soal pilihan ganda kontekstual (bilingual **Bahasa Indonesia & English**) dari materi pengguna.
- Menjawab pertanyaan bebas, membuat rangkuman, atau menyusun **tabel perbandingan Markdown** lengkap dengan *guardrail* agar kunci jawaban tidak bocor selama kuis sedang aktif.
- Menyusun **pop-up pembahasan detail** (alasan jawaban kurang tepat, alasan jawaban benar, serta poin pengingat singkat), lalu menyimpannya sebagai cache di kolom `answers_json` SQLite agar pembukaan ulang terasa instan.
- Menggunakan *thread-safe client pooling* supaya koneksi HTTP *keep-alive* dipakai ulang, serta tetap memiliki **fallback ekstraksi konsep lokal** ([`ml/concept_qg.py`](ml/concept_qg.py)) apabila semua API sedang tidak tersedia.

> **Keamanan kredensial:** Seluruh API key hanya disimpan di berkas `.env` pada sisi server dan **tidak pernah dikirim ke browser maupun diunggah ke GitHub**.

### 3. Personalization Matrix (Adaptasi Real-Time, Bukan Retraining)
Di balik layar, [`ml/personalization.py`](ml/personalization.py) menjalankan pembaruan profil belajar pengguna secara real-time menggunakan rumus matematis **IRT/Elo hybrid**. Setiap kali kamu menjawab sebuah soal:

- Nilai kemampuan pengguna **`θ` (*theta*)** diperbarui sesuai tingkat kesulitan soal, ketepatan jawaban, dan *streak*.
- Persentase penguasaan (*mastery score*) dan statistik akurasi per level (*Mudah / Sedang / Sulit*) langsung tersimpan di tabel `personalization_matrix` pada SQLite (`data/app.db`).
- Tingkat kesulitan soal berikutnya dan fokus konsep pada tombol **Tes Lagi (Diacak)** ikut menyesuaikan hasil tersebut secara otomatis.

*(Di luar jalur utama aplikasi web, repo ini juga menyertakan [`ml/train_indot5_qg.py`](ml/train_indot5_qg.py) sebagai skrip opsional untuk eksperimen **fine-tuning IndoT5** di lingkungan GPU seperti Google Colab.)*

---

## 📊 Evaluasi Model NLP & Hasil Pengujian QA

### Performa Model Klasifikasi Kesulitan (Unseen Test Set, Zero-Leakage)

| Model | Dev Accuracy | Dev Macro-F1 | Test Accuracy | Test Macro-F1 |
|---|---:|---:|---:|---:|
| TF-IDF Baseline | `49,39%` | `49,00%` | `51,97%` | `50,71%` |
| Linguistic (`HistGBM`) | `93,85%` | `93,90%` | `93,89%` | `93,83%` |
| **Hybrid NLP + Linguistik (`LogReg`)** | **`97,96%`** | **`97,97%`** | **`98,21%`** | **`98,16%`** |

- **5-Fold Cross Validation (Model Terbaik):** `97,58% ± 0,13%`
- **Bank Soal Terkurasi (`qg_bank.sqlite`):** `43.929` soal dari `475` topik *(disimpan terpisah / dibangun ulang melalui skrip `ml/` agar ukuran repositori tetap ringan)*
- Visualisasi lengkap evaluasi model tersedia di folder [`models/plots/`](models/plots/) dan data mentahnya ada di [`models/training_metrics.json`](models/training_metrics.json).

### Hasil Pengujian Quality Assurance (Black Box Regression)

Aplikasi telah melewati dua siklus pengujian fungsional yang didokumentasikan lengkap di folder [`docs/reports/`](docs/reports/):

| Siklus Pengujian | Kasus Uji Lulus | Temuan Utama |
|---|---:|---|
| **QA Part 1** | `39 / 42` (`92,9%`) | Ditemukan 5 perbaikan (`QA-01` s.d. `QA-05`): tombol *Ganti Materi*, validasi panjang sandi di klien, ikon menu desktop, render tabel Markdown HTML, dan pembersihan tanda pisah panjang. |
| **QA Part 2 (Pasca-Perbaikan)** | **`42 / 42` (`100%`)** | Seluruh 5 perbaikan berstatus **Pass**, `0` *console error*, dan `0` respons HTTP `4xx/5xx` saat pengujian. |

- 📄 [Laporan Pengujian QA Part 2 (`LAPORAN_PENGUJIAN_QA_NOET_PART2.pdf`)](docs/reports/LAPORAN_PENGUJIAN_QA_NOET_PART2.pdf)
- 🗄️ [Entity Relationship Diagram Basis Data (`ERD_NOET.png`)](docs/assets/ERD_NOET.png)

---

## ✨ Fitur Utama Aplikasi

- **Alur Chat & Upload Materi Tanpa Auto-Kirim:** Mendukung `.pdf`, `.docx`, `.txt`, `.md`, serta gambar (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp` via OCR bawaan Windows) dengan pratinjau langsung di input bar sebelum tombol kirim ditekan.
- **Kuis Pilihan Ganda Adaptif:** Jumlah soal fleksibel sesuai permintaan pengguna atau estimasi panjang materi, penilaian `/100`, tanpa hint, dan tetap menjaga urutan percakapan terbaru di bagian bawah layar.
- **Guardrail Anti-Bocor Jawaban:** Saat kuis sedang berlangsung, pengguna tetap boleh berdiskusi soal konsep materi atau meminta rangkuman/tabel, tetapi asisten menolak membocorkan kunci jawaban soal aktif.
- **Pop-Up Pembahasan Interaktif:** Klik nomor soal pada kartu skor untuk membuka modal pembahasan berisi perbandingan jawaban, alasan benar/salah, poin inti, serta tombol navigasi *Sebelumnya / Berikutnya*.
- **Live Step Rendering Kontekstual:** Menampilkan animasi status proses sesuai jenis permintaan pengguna (*Memproses file*, *Menyusun tabel*, *Menyiapkan penjelasan*, *Menyusun latihan*, atau *Menyiapkan tes ulang*).
- **Dashboard Perkembangan & Matrix:** Menampilkan kartu KPI, kurva adaptasi kemampuan `θ` real-time, grafik akurasi per tingkat kesulitan, dan tabel *heatmap* penguasaan per topik.
- **Autentikasi Aman & Histori Persisten:** Pendaftaran dan login menggunakan hashing `PBKDF2-HMAC-SHA256` serta token `HMAC-SHA256`, dengan seluruh riwayat percakapan tersimpan per akun di SQLite (`WAL` mode).

---

## 🧸 Maskot & Identitas Visual (Tim Noet)

| Maskot | Bentuk | Peran |
|---|---|---|
| **Moni** | Komputer CRT biru langit dengan syal berry | Host utama & otak pembuat soal dari materi |
| **Fiko** | Rubah oranye bermata hijau matcha | Pembahasan & evaluasi alasan benar atau salah |
| **Zapi** | Bintang percikan (*starburst*) kuning mentega | Level sulit & tantangan penalaran |
| **Buka** | Topi menara bata dengan hati pink | Level sedang & penyemangat saat salah |
| **Tiko** | Karakter hijau matcha bertelinga lebar | Level mudah & fokus membaca fondasi catatan |

---

## 🗂️ Struktur Folder

```text
.
├── backend/
│   ├── app.py                  # Server Starlette ASGI, routing REST API, SPA fallback
│   ├── auth.py                 # Hashing PBKDF2-HMAC-SHA256 & token HMAC-SHA256
│   └── db.py                   # Skema SQLite (WAL + Foreign Keys) & layer CRUD
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AuthModal.tsx       # Modal Login & Daftar Akun
│   │   │   ├── ChatWorkspace.tsx   # Ruang chat, composer file, QuizizzBoard & modal pembahasan
│   │   │   ├── LandingPage.tsx     # Halaman beranda & showcase Tim Noet
│   │   │   ├── LiveStatusCard.tsx  # Indikator proses kontekstual & deteksi aksi
│   │   │   ├── ProgressView.tsx    # Dashboard Personalization Matrix & grafik perkembangan
│   │   │   └── NoetMascot.tsx      # Komponen ilustrasi SVG 5 karakter maskot
│   │   ├── lib/
│   │   │   ├── api.ts              # HTTP client, upload helper & tipe TypeScript
│   │   │   └── textFormat.tsx      # Normalisasi teks & parser tabel Markdown HTML
│   │   ├── App.tsx                 # State utama aplikasi & navigasi
│   │   ├── index.css               # Design system & layout responsif
│   │   └── main.tsx                # Entry point React
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts
├── ml/
│   ├── concept_qg.py           # Ekstraksi konsep & fallback generator soal lokal
│   ├── doc_extractor.py        # Ekstraksi teks PDF, DOCX, TXT/MD, & OCR gambar (Windows)
│   ├── download_dataset.py     # Unduh dataset SQuAD v2.0 Bahasa Indonesia
│   ├── generate_report.py      # Menyusun laporan evaluasi model
│   ├── llm_qg.py               # Failover LLM, guardrail, client pooling & pembahasan
│   ├── nlp_engine.py           # Inferensi model lokal & retrieval bank soal
│   ├── ocr_winrt.ps1           # Skrip OCR offline Windows.Media.Ocr
│   ├── personalization.py      # Rumus IRT/Elo hybrid & Personalization Matrix
│   ├── preprocess_and_train.py # Pipeline preprocessing & training zero-leakage
│   └── train_indot5_qg.py      # Skrip opsional fine-tuning IndoT5 (GPU/Colab)
├── models/
│   ├── *.joblib                # Model terlatih (difficulty, answerability, retriever)
│   ├── training_metrics.json   # Metrik evaluasi kuantitatif
│   └── plots/                  # Grafik evaluasi model
├── docs/
│   ├── assets/ERD_NOET.png     # Diagram ERD basis data SQLite (notasi Crow's Foot)
│   ├── reports/                # Laporan Pengujian QA Part 2 (PDF)
│   ├── GITHUB_SETUP.md         # Panduan manajemen repositori GitHub
│   ├── MASCOT_BRAND_GUIDE.md
│   ├── MODEL_TRAINING_REPORT.md
│   ├── PRD.md
│   └── SYSTEM_ARCHITECTURE.md
├── .env.example                # Template variabel lingkungan
├── .gitignore
├── LICENSE
├── requirements.txt
└── run_app.bat                 # Skrip jalankan cepat (Windows)
```

> **Catatan repositori:** File sensitif dan dataset berukuran besar (`.env`, `data/.secret_key`, `data/app.db*`, `data/raw/`, `data/processed/`, serta `models/qg_bank.sqlite`) otomatis diabaikan oleh `.gitignore` agar repositori tetap aman dan ringan.

---

## 🚀 Cara Menjalankan di Lokal

### 1. Clone Repositori & Pasang Dependensi Backend
```powershell
git clone https://github.com/Skskydh/noet-quiz.git
cd noet-quiz

python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Siapkan API Key di `.env`
Salin `.env.example` menjadi `.env`, lalu isi minimal **satu** API key (pilihan gratis yang direkomendasikan: `GROQ_API_KEY` atau `GEMINI_API_KEY`):
```powershell
copy .env.example .env
```

### 3. Build Frontend
```powershell
cd frontend
npm install
npm run build
cd ..
```

### 4. Jalankan Server
Klik dua kali `run_app.bat` (Windows), atau jalankan melalui terminal:
```powershell
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```
Setelah itu buka **`http://127.0.0.1:8000`** di browser.

---

## 🔄 Melatih Ulang Model & Membangun Bank Soal (Opsional)

Jika ingin mereproduksi proses training dan membangun kembali `models/qg_bank.sqlite` dari dataset SQuAD v2.0 Bahasa Indonesia:
```powershell
python ml/download_dataset.py
python ml/preprocess_and_train.py
python ml/generate_report.py
```

Untuk eksperimen lanjutan *fine-tuning* **IndoT5** di lingkungan GPU (misalnya Google Colab):
```powershell
python ml/train_indot5_qg.py --model Wikidepia/IndoT5-base --epochs 3
```

---

## 🔄 CI/CD, Pengujian Otomatis & Riwayat Rilis

Repositori ini menggunakan **GitHub Actions** (`.github/workflows/ci.yml`) yang berjalan otomatis pada setiap `push`, `pull_request`, dan tag rilis (`v*`):
- **Backend Compile & Smoke Tests:** `compileall` + unit/integration test di [`tests/test_smoke.py`](tests/test_smoke.py) (autentikasi PBKDF2/JWT, Personalization Matrix IRT/Elo, parser jumlah soal `1–20`, SQLite sementara, dan endpoint `/api/health`).
- **Frontend Type-Check & Build:** `tsc --noEmit` + `vite build` serta upload artefak `frontend-dist`.
- **Docker Image Build Check:** memverifikasi `Dockerfile` produksi siap dijalankan di Railway/cloud container.

Riwayat perubahan lengkap per versi tersedia di [`CHANGELOG.md`](CHANGELOG.md) (menggunakan standar *Semantic Versioning*: `v1.0.0`, `v1.1.0`).

---

## 📖 Dokumentasi Tambahan

- [`docs/PRD.md`](docs/PRD.md) — Product Requirements Document
- [`docs/SYSTEM_ARCHITECTURE.md`](docs/SYSTEM_ARCHITECTURE.md) — Arsitektur sistem & alur data
- [`docs/MODEL_TRAINING_REPORT.md`](docs/MODEL_TRAINING_REPORT.md) — Laporan pelatihan & evaluasi NLP
- [`docs/MASCOT_BRAND_GUIDE.md`](docs/MASCOT_BRAND_GUIDE.md) — Panduan maskot & identitas visual
- [`docs/assets/ERD_NOET.png`](docs/assets/ERD_NOET.png) — Entity Relationship Diagram SQLite (Crow's Foot)
- [`docs/reports/LAPORAN_PENGUJIAN_QA_NOET_PART2.pdf`](docs/reports/LAPORAN_PENGUJIAN_QA_NOET_PART2.pdf) — Laporan Pengujian QA Part 2

# Noet — Agent NLP Generator Soal Adaptif Berbasis Personalization Matrix

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Starlette](https://img.shields.io/badge/Backend-Starlette%20ASGI-009688)
![React](https://img.shields.io/badge/Frontend-React%2018%20%2B%20TypeScript-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Build-Vite%206-646CFF?logo=vite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

Aplikasi chatbot edukasi adaptif untuk Tugas Akhir **"Pengembangan Agent NLP Generator Soal Adaptif Berbasis Personalization Matrix untuk Penyesuaian Tingkat Kesulitan Real-Time"**, dibangun dengan pendekatan *hybrid* antara **model NLP lokal terlatih (SQuAD v2.0 Bahasa Indonesia)** dan **failover multi-provider LLM** yang berjalan aman di sisi backend.

---

## ✨ Fitur Utama

- **Chatbot Belajar Bilingual (Indonesia & English):** Memahami perintah natural (membuat latihan, merangkum materi, menyusun tabel perbandingan Markdown, mengubah bahasa, atau tes ulang).
- **Upload Materi Tanpa Auto-Kirim:** Mendukung `.pdf`, `.docx`, `.txt`, `.md`, serta gambar (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`) dengan pratinjau langsung di kolom input sebelum dikirim.
- **Kuis Pilihan Ganda Adaptif (Gaya Quizizz):** Jumlah soal fleksibel (sesuai permintaan pengguna atau estimasi panjang materi), skor `/100`, tanpa hint, plus tombol **Tes Lagi (Diacak)** yang memprioritaskan konsep yang masih keliru.
- **Pop-Up Pembahasan Interaktif:** Klik nomor soal pada ringkasan hasil untuk membuka modal pembahasan berisi alasan jawaban kurang tepat, penjelasan jawaban benar, dan poin pengingat singkat (ter-cache di SQLite).
- **Live Step Rendering Kontekstual:** Menampilkan status proses yang sesuai konteks permintaan (*Memproses file*, *Menyusun tabel*, *Menyiapkan penjelasan*, *Menyusun latihan*, atau *Menyiapkan tes ulang*).
- **Personalization Matrix Real-Time:** Memperbarui skor kemampuan `θ` (IRT/Elo hybrid), akurasi per tingkat kesulitan (*Mudah / Sedang / Sulit*), *streak*, serta rekomendasi topik di halaman **Perkembangan & Matrix**.
- **Autentikasi Aman & Histori Persisten:** Register/Login menggunakan PBKDF2-HMAC-SHA256 + token HMAC-SHA256 (`JWT`-compatible), lengkap dengan histori percakapan tersimpan per akun di SQLite (`WAL` mode).
- **Failover LLM Otomatis & Aman:** Urutan otomatis `Groq → Gemini → xAI Grok → OpenAI` menggunakan client pooling *keep-alive*. API key hanya dibaca dari `.env` di backend dan **tidak pernah dikirim ke browser**.

---

## 🧸 Maskot & Identitas Visual

Noet ditemani 5 karakter maskot bergaya *playful claymorphism* dengan palet warna hangat:

| Maskot | Bentuk | Peran |
|---|---|---|
| **Moni** | Komputer CRT biru langit dengan syal berry | Host utama & otak pembuat soal dari materi |
| **Fiko** | Rubah oranye bermata hijau matcha | Pembahasan & evaluasi alasan benar atau salah |
| **Zapi** | Bintang percikan (*starburst*) kuning mentega | Level sulit & tantangan penalaran |
| **Buka** | Topi menara bata dengan hati pink | Level sedang & penyemangat saat salah |
| **Tiko** | Karakter hijau matcha bertelinga lebar | Level mudah & fokus membaca fondasi catatan |

---

## 📊 Performa Model NLP (Zero-Leakage Evaluation)

Dievaluasi pada split berbasis artikel (*article-grouped split*) dari dataset **SQuAD v2.0 Bahasa Indonesia** (**142.173** pasangan tanya-jawab):

- **Model Terbaik (Klasifikasi Kesulitan):** Hybrid TF-IDF + Fitur Linguistik Indonesia (`LogisticRegression`)
- **Akurasi Unseen Test:** `98.21%`
- **Macro-F1:** `98.16%`
- **5-Fold Cross Validation:** `97.58% ± 0.13%`
- **Bank Soal SQLite (`qg_bank.sqlite`):** `43.929` soal dalam `475` topik

Grafik evaluasi lengkap tersedia di `models/plots/` dan detail metriknya ada di [`models/training_metrics.json`](models/training_metrics.json).

---

## 🗂️ Struktur Folder

```text
.
├── backend/
│   ├── app.py                 # Server Starlette ASGI, routing API, SPA fallback
│   ├── auth.py                # Hashing PBKDF2 & token HMAC-SHA256
│   └── db.py                  # Skema SQLite (WAL) & operasi CRUD
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AuthModal.tsx       # Modal Login & Daftar akun
│   │   │   ├── ChatWorkspace.tsx   # Ruang chat, composer file, QuizizzBoard & modal pembahasan
│   │   │   ├── LandingPage.tsx     # Halaman beranda Noet
│   │   │   ├── LiveStatusCard.tsx  # Indikator proses kontekstual & deteksi aksi
│   │   │   ├── ProgressView.tsx    # Dashboard Personalization Matrix & grafik perkembangan
│   │   │   └── QuboMascot.tsx      # Komponen ilustrasi SVG maskot
│   │   ├── lib/
│   │   │   ├── api.ts              # HTTP client, upload & definisi tipe TypeScript
│   │   │   └── textFormat.tsx      # Formatter Markdown (inline & tabel HTML)
│   │   ├── App.tsx                 # State utama aplikasi & navigasi
│   │   ├── index.css               # Design system & responsive layout
│   │   └── main.tsx                # Entry point React
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts
├── ml/
│   ├── concept_qg.py          # Ekstraksi konsep & generator soal fallback lokal
│   ├── doc_extractor.py       # Ekstraksi teks PDF, DOCX, TXT/MD, & OCR gambar (Windows)
│   ├── download_dataset.py    # Unduh dataset SQuAD v2.0 ID
│   ├── generate_report.py     # Generate ringkasan laporan pelatihan
│   ├── llm_qg.py              # Failover multi-provider LLM, guardrail & client pool
│   ├── nlp_engine.py          # Engine inferensi model lokal & retrieval bank soal
│   ├── ocr_winrt.ps1          # Skrip OCR offline Windows.Media.Ocr
│   ├── personalization.py     # Rumus IRT/Elo hybrid & Personalization Matrix
│   ├── preprocess_and_train.py# Pipeline preprocessing & pelatihan zero-leakage
│   └── train_indot5_qg.py     # Skrip fine-tuning lanjutan IndoT5 (opsional, GPU)
├── models/
│   ├── *.joblib               # Model terlatih (difficulty, answerability, retriever)
│   ├── training_metrics.json  # Hasil evaluasi kuantitatif
│   └── plots/                 # Grafik evaluasi model
├── docs/
│   ├── assets/ERD_NOET.png    # Diagram ERD basis data SQLite (Crow's Foot)
│   ├── reports/               # Laporan Pengujian QA (DOCX)
│   ├── GITHUB_SETUP.md        # Panduan unggah repositori ke GitHub
│   ├── MASCOT_BRAND_GUIDE.md
│   ├── MODEL_TRAINING_REPORT.md
│   ├── PRD.md
│   └── SYSTEM_ARCHITECTURE.md
├── .env.example               # Template variabel lingkungan (tanpa secret)
├── .gitignore
├── LICENSE
├── requirements.txt
└── run_app.bat                # Skrip jalankan cepat (Windows)
```

> Catatan: `.env`, `data/.secret_key`, `data/app.db`, dataset mentah/hasil olahan (`data/raw/`, `data/processed/`), dan `models/qg_bank.sqlite` otomatis dikecualikan lewat `.gitignore` demi keamanan dan ukuran repositori.

---

## 🚀 Cara Menjalankan (Lokal)

### 1. Clone & Pasang Dependensi Backend
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Konfigurasi API Key (`.env`)
Salin `.env.example` menjadi `.env`, lalu isi minimal **satu** API key (rekomendasi gratis: `GROQ_API_KEY` atau `GEMINI_API_KEY`):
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

### 4. Jalankan Aplikasi
Klik dua kali `run_app.bat` (Windows), atau jalankan lewat terminal:
```powershell
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```
Buka browser di **`http://127.0.0.1:8000`**.

---

## 🧠 Melatih Ulang Model & Bank Soal (Opsional)

Jika ingin membangun ulang `models/qg_bank.sqlite` dan seluruh artefak model dari dataset:
```powershell
python ml/download_dataset.py
python ml/preprocess_and_train.py
python ml/generate_report.py
```

Fine-tuning lanjutan **IndoT5** di lingkungan GPU (misalnya Google Colab):
```powershell
python ml/train_indot5_qg.py --model Wikidepia/IndoT5-base --epochs 3
```

---

## 📖 Dokumentasi

- [`docs/PRD.md`](docs/PRD.md) — Product Requirements Document
- [`docs/SYSTEM_ARCHITECTURE.md`](docs/SYSTEM_ARCHITECTURE.md) — Arsitektur sistem & alur data
- [`docs/MODEL_TRAINING_REPORT.md`](docs/MODEL_TRAINING_REPORT.md) — Laporan pelatihan & evaluasi NLP
- [`docs/MASCOT_BRAND_GUIDE.md`](docs/MASCOT_BRAND_GUIDE.md) — Panduan maskot & identitas visual
- [`docs/assets/ERD_NOET.png`](docs/assets/ERD_NOET.png) — Entity Relationship Diagram SQLite (Crow's Foot)
- [`docs/GITHUB_SETUP.md`](docs/GITHUB_SETUP.md) — Panduan unggah repositori ke GitHub

---

## 📄 Lisensi

Proyek ini dirilis di bawah lisensi [MIT](LICENSE) oleh **Salma Nur Oktavia**.

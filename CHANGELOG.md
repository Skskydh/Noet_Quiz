# Changelog

Semua perubahan penting pada proyek **Noet** dicatat di dokumen ini menggunakan standar [Keep a Changelog](https://keepachangelog.com/id-ID/1.1.0/) dan [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-28
### Ditambahkan
- Workflow CI/CD GitHub Actions (`.github/workflows/ci.yml`) untuk validasi otomatis backend Python (`compileall` + unit/smoke test), frontend React/TypeScript (`tsc --noEmit` + `vite build`), dan verifikasi build `Dockerfile`.
- Suite pengujian otomatis ringan di `tests/test_smoke.py` (autentikasi PBKDF2/JWT, Personalization Matrix IRT/Elo, inisialisasi SQLite sementara, parser jumlah soal, dan endpoint kesehatan API).
- Berkas `CHANGELOG.md` untuk dokumentasi rilis versi terstruktur.
- Badge status CI/CD, rilis versi, serta diagram arsitektur Mermaid langsung di `README.md`.

### Diperbaiki
- Batas minimum permintaan jumlah soal diubah dari `3` menjadi `1` agar permintaan `"1 soal"` atau `"2 soal"` (termasuk dari PDF) dipenuhi tepat sesuai jumlah yang diminta pengguna.
- Perbaikan pencocokan topik bahasa Indonesia di `ml/nlp_engine.py` dengan membersihkan kata pengisi (`mengenai`, `seputar`, `terkait`, angka bebas, dll.) serta mempertahankan kata `"sistem"` agar topik seperti **Oksigen** dan **Sistem Imun** terdeteksi akurat.

## [1.0.0] - 2026-12-26
### Ditambahkan
- Rilis perdana aplikasi **Noet**: chatbot belajar dan generator kuis adaptif berbasis **Personalization Matrix (IRT/Elo hybrid)**.
- Model NLP lokal terlatih dari **SQuAD v2.0 Bahasa Indonesia** (`142.173` pasangan Q&A, *zero-leakage split*, akurasi unseen test **`98,21%`**, Macro-F1 **`98,16%`**).
- Failover multi-provider LLM (`Groq → Gemini → xAI Grok → OpenAI`) dengan *client pooling* *keep-alive* dan *guardrail* anti-bocor kunci jawaban.
- Ekstraksi materi multi-format (`.pdf`, `.docx`, `.txt`, `.md`, dan gambar OCR di Windows) dengan pratinjau sebelum kirim.
- Pop-up pembahasan interaktif, tes ulang diacak berbasis konsep keliru, dashboard perkembangan, dan parser tabel Markdown ke HTML `<table>`.
- Laporan Pengujian **QA Part 2 (PDF)** (`42/42` kasus uji lulus — `100%`) dan diagram **ERD (Crow's Foot)**.
- Konfigurasi deployment `Dockerfile`, `.dockerignore`, dan `render.yaml` (siap deploy di Railway/Docker).
- Penyeragaman penuh identitas brand **Noet** dan 5 maskot (**Moni, Fiko, Zapi, Buka, Tiko**) di seluruh kode dan dokumentasi.

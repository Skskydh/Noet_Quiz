# Panduan Upload Repositori Noet ke GitHub

Checklist sebelum menjalankan `git push` agar repositori rapi, aman, dan bebas dari file sensitif atau file raksasa.

## 1. Checklist Keamanan (Otomatis Terlindungi oleh `.gitignore`)
Pastikan file berikut **tidak pernah** ikut ter-commit:
- `.env` (berisi API key pribadi)
- `data/.secret_key` (kunci penandatangan JWT)
- `data/app.db`, `data/app.db-shm`, `data/app.db-wal` (database akun lokal)
- `data/raw/`, `data/processed/` (dataset mentah & olahan ±104 MB)
- `models/qg_bank.sqlite` (bank soal SQLite ±69 MB; bangun ulang via `ml/preprocess_and_train.py` atau unggah memakai Git LFS)
- `node_modules/`, `frontend/dist/`, `__pycache__/`

## 2. Langkah Inisialisasi & Push Pertama
Jalankan perintah berikut di terminal (PowerShell) pada folder utama proyek:

```powershell
# 1. Inisialisasi Git
git init
git branch -M main

# 2. Periksa file yang akan masuk (pastikan .env dan app.db TIDAK muncul!)
git status

# 3. Stage & commit pertama
git add .
git commit -m "feat: initial clean release of Noet adaptive NLP chatbot"

# 4. Hubungkan ke repositori GitHub kamu & push
git remote add origin https://github.com/<USERNAME>/<NAMA-REPO>.git
git push -u origin main
```

## 3. Verifikasi Sebelum Publikasi
Setelah `git status`, cek cepat apakah ada secret yang lolos:
```powershell
git ls-files | Select-String -Pattern "\.env$|\.secret_key|app\.db|llm_settings|qg_bank"
```
Jika tidak ada output sama sekali, repositori **aman untuk dipublikasikan**.

## 4. Opsional: Menyertakan `models/qg_bank.sqlite` dengan Git LFS
Jika dosen atau penguji ingin langsung mencoba bank soal SQuAD v2.0 ID tanpa menjalankan ulang training:
```powershell
git lfs install
git lfs track "models/qg_bank.sqlite"
git add .gitattributes models/qg_bank.sqlite
git commit -m "chore: track qg_bank.sqlite with Git LFS"
git push
```
> Alternatif paling ringan: biarkan `qg_bank.sqlite` di `.gitignore`, lalu cantumkan tautan Google Drive di bagian README agar orang lain tinggal mengunduhnya ke folder `models/`.

## 5. Opsional: Laporan DOCX di `docs/reports/`
File laporan pengujian QA (`.docx`) saat ini berada di `docs/reports/` (`~6.9 MB` total). Jika repositori ingin dibuat khusus kode saja, kamu bisa menambahkan `docs/reports/*.docx` ke `.gitignore` sebelum commit.

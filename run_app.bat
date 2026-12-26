@echo off
title Noet - Adaptive NLP Chatbot Server
echo ========================================================
echo   Noet - Agent NLP Generator Soal Adaptif
echo   Personalization Matrix + SQuAD v2.0 Bahasa Indonesia
echo ========================================================
echo.
if not exist "models\difficulty_model.joblib" (
    echo [INFO] Model belum ditemukan. Menjalankan training NLP...
    python ml\preprocess_and_train.py
    python ml\generate_report.py
)
echo [INFO] Menjalankan server Noet di http://127.0.0.1:8000
echo Tekan Ctrl+C untuk berhenti.
start "" "http://127.0.0.1:8000"
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000

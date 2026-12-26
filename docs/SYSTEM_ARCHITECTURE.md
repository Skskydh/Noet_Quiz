# Arsitektur & Alur Sistem Detail
## Qubo — Agent NLP Generator Soal Adaptif Berbasis Personalization Matrix

Dokumen ini menjelaskan arsitektur teknis, alur data end-to-end, formulasi matematis **Personalization Matrix** & **penyesuaian tingkat kesulitan real-time**, skema database (ERD), serta kontrak API.

---

## 1. Arsitektur Sistem Menyeluruh

```mermaid
flowchart TB
    subgraph Client["Frontend Web (React + Vite + Recharts)"]
        UI1["Landing Page (Warm Clay UI + Qubo Hero)"]
        UI2["Auth Modal (Login / Register)"]
        UI3["Chat Workspace + Histori Sesi + Quiz Card"]
        UI4["Dashboard Progress & Personalization Matrix"]
        UI5["Docs & Evaluasi Model Viewer"]
    end

    subgraph API["Backend API (Starlette ASGI / Python)"]
        AUTH["Auth Layer (PBKDF2 + HMAC-SHA256 JWT)"]
        ROUTER["REST API Endpoints (/api/*)"]
        PM["Personalization Matrix Engine (IRT 2PL / Elo)"]
    end

    subgraph NLP["NLP Engine & Offline Training Pipeline"]
        RETR["TF-IDF Topic Retriever"]
        DIFF["Hybrid Difficulty Classifier (TF-IDF + Linguistic)"]
        ANS["SQuAD v2.0 Answerability Model (HistGBM)"]
        EVAL["Answer Evaluator (EM + Token F1 + Char Cosine)"]
        QG["Custom Passage QG Engine (WH + Cloze + ML Scorer)"]
    end

    subgraph Store["Data & Model Artifacts"]
        APPDB[("SQLite: data/app.db\n(users, sessions, messages,\nattempts, personalization_matrix)")]
        BANK[("SQLite: models/qg_bank.sqlite\n(topics, questions, distractors)")]
        MODELS[("Joblib Artifacts\n(difficulty_model, answerability_model,\ntopic_retriever)")]
    end

    Client <-->|"JSON / Bearer Token"| ROUTER
    ROUTER --> AUTH
    ROUTER --> PM
    ROUTER --> RETR
    ROUTER --> QG
    ROUTER --> EVAL
    DIFF --> BANK
    RETR --> MODELS
    DIFF --> MODELS
    ANS --> MODELS
    ROUTER <--> APPDB
    RETR <--> BANK
```

---

## 2. Alur Pelatihan Model Offline (`ml/preprocess_and_train.py`)

```mermaid
flowchart LR
    A["Google Drive\n(train-v2.0, dev-v2.0,\ntest_squad_dataset)"] --> B["Download & Parsing JSON\n+ Cleaning Teks Indonesia"]
    B --> C["Audit Data Leakage\n(Deteksi 89/89 overlap\ndi test_squad_dataset)"]
    C --> D["Article-Grouped Split\nTrain 80% | Val 20% |\nUnseen Test (dev-v2.0)"]
    D --> E["Ekstraksi Fitur Linguistik\n& WH-Type + Taksonomi Bloom"]
    E --> F["Skor IDI (Z-Score Train-Only)\n→ Tertile Mudah / Sedang / Sulit"]
    F --> G["Training 3 Model Kesulitan\n+ 5-Fold CV + Model Answerability"]
    G --> H["Simpan Model (.joblib),\nBank Soal (.sqlite),\nJSONL IndoT5 & Plot Evaluasi"]
```

### Temuan Penting Audit Data Leakage
Saat memeriksa tumpang tindih judul artikel antar file dataset di Google Drive:
- **`test_squad_dataset.json`** memiliki **89 dari 89 artikel** yang juga terdapat di dalam **`train-v2.0.json`**.
- Untuk menjamin validitas ilmiah tugas akhir tanpa kebocoran data (*data leakage*), evaluasi akhir dilakukan pada **35 artikel benar-benar baru (unseen)** dari **`dev-v2.0.json`**, sementara **`train-v2.0.json`** dipecah berdasarkan artikel (*article-grouped split*) menjadi **80% Train** dan **20% Validation**.

---

## 3. Alur Interaksi Real-Time (Sequence Diagram)

```mermaid
sequenceDiagram
    actor User as Pengguna
    participant UI as Chat UI (React)
    participant API as Backend API
    participant NLP as Qubo NLP Engine
    participant PM as Personalization Matrix
    participant DB as SQLite (app.db)

    User->>UI: Ketik "Buatkan soal tentang Oksigen"
    UI->>API: POST /api/sessions/{id}/chat
    API->>DB: Simpan pesan user
    API->>NLP: match_topic("Oksigen") via TF-IDF
    NLP-->>API: Matched: "Oxygen" (sim > 0.08)
    API->>DB: Ambil state Personalization Matrix (user, Oxygen)
    API->>PM: recommended_difficulty(θ, streak, attempts)
    PM-->>API: target_difficulty (mis. "sedang")
    API->>NLP: pick_adaptive_question(Oxygen, "sedang", excluded_ids)
    NLP-->>API: Soal + 3 Distractor + Hint + Bloom + Confidence
    API->>DB: Simpan pesan kuis (kunci jawaban disembunyikan dari client)
    API-->>UI: Kirim kartu kuis interaktif
    User->>UI: Pilih opsi / ketik jawaban esai
    UI->>API: POST /api/quiz/answer (answer, response_time_ms, hint_used)
    API->>NLP: evaluate_answer (EM, Token F1, Char Cosine)
    NLP-->>API: is_correct, exact_match, token_f1, semantic_sim
    API->>PM: update_matrix_state(state, difficulty, F1, correct, bloom)
    PM-->>API: θ_new, mastery_new, streak_new, next_difficulty
    API->>DB: Simpan attempt + upsert matrix + simpan pesan feedback
    API-->>UI: Feedback NLP + perubahan θ + level berikutnya
```

---

## 4. Formulasi Matematis

### 4.1 Indeks Kesulitan Item Komposit (IDI)
Seluruh fitur numerik distandarisasi menggunakan rata-rata (`μ`) dan simpangan baku (`σ`) **khusus data train**:

```text
IDI = -0.30*z(overlap_q_ctx) - 0.25*z(overlap_q_ans_sent)
      + 0.18*z(a_len_words)  + 0.16*z(ctx_len_words)
      + 0.14*z(ctx_avg_sent) + 0.12*z(q_long_ratio)
      + 0.12*z(ctx_long_ratio) + 0.10*z(idf_rarity)
      + 0.10*z(q_len_words)  + 0.12*z(hard_cue_cnt)
      + 0.08*z(has_comma_a)  + 0.32*w_wh
```

Label kelas diturunkan dari kuantil tertil data train (`q33`, `q67`):
- `IDI <= q33` → **Mudah** (`beta = -0.95`)
- `q33 < IDI <= q67` → **Sedang** (`beta = +0.05`)
- `IDI > q67` → **Sulit** (`beta = +1.05`)

### 4.2 Pembaruan Kemampuan Real-Time (IRT 2PL / Elo Hybrid)
Saat pengguna menjawab sebuah soal dengan kesulitan `beta_q`, probabilitas keberhasilan yang diprediksi dihitung dengan fungsi logistik:

```text
p_hat = sigmoid(a * (theta_t - beta_q)),   dengan a = 1.25
```

Performa efektif `y_eff` menggabungkan kebenaran biner dan skor semantik Token-F1:

```text
y_eff = 0.55 * is_correct + 0.45 * token_f1
```
- Jika pengguna memakai *hint*, `y_eff` dikalikan faktor penalti `0.85`.
- Jika jawaban benar dalam waktu respons efisien (`1.5–12 detik`), ditambah bonus `+0.04`.

Skor kemampuan diperbarui secara adaptif dengan *learning rate* `K` yang meluruh perlahan namun tetap responsif:

```text
K = max(0.28, 0.62 / sqrt(1 + 0.15 * attempts)) * (0.9 + 0.15 * w_bloom)
theta_{t+1} = clip(theta_t + K * (y_eff - p_hat), -2.2, +2.2)
```

### 4.3 Penentuan Level Soal Berikutnya (`next_difficulty`)
```mermaid
stateDiagram-v2
    [*] --> Mudah: Cold Start (attempts = 0)
    Mudah --> Sedang: θ_eff ≥ -0.35 atau streak ≥ +2
    Sedang --> Sulit: θ_eff ≥ +0.55 atau streak ≥ +3
    Sulit --> Sedang: θ_eff < +0.55 atau streak ≤ -2
    Sedang --> Mudah: θ_eff < -0.35 atau streak ≤ -2
```

### 4.4 Evaluasi Jawaban Esai Indonesia
```text
combined_score = 0.45 * Token_F1 + 0.35 * Char_TFIDF_Cosine + 0.20 * Exact_Match
is_correct = (Exact_Match == 1) OR (Token_F1 >= 0.65) OR (combined_score >= 0.68)
```

---

## 5. Skema Database Relasional (ERD)

```mermaid
erDiagram
    USERS ||--o{ CHAT_SESSIONS : has
    USERS ||--o{ QUIZ_ATTEMPTS : logs
    USERS ||--o{ PERSONALIZATION_MATRIX : tracks
    CHAT_SESSIONS ||--o{ MESSAGES : contains
    CHAT_SESSIONS ||--o{ QUIZ_ATTEMPTS : groups

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string avatar_color
        datetime created_at
    }
    CHAT_SESSIONS {
        int id PK
        int user_id FK
        string title
        string topic
        string mode
        string current_difficulty
        datetime updated_at
    }
    MESSAGES {
        int id PK
        int session_id FK
        string role
        text content
        string msg_type
        json metadata_json
    }
    QUIZ_ATTEMPTS {
        int id PK
        int user_id FK
        int session_id FK
        string question_id
        string topic
        string difficulty
        string bloom_level
        float token_f1
        float semantic_sim
        int is_correct
        float theta_after
        string next_difficulty
    }
    PERSONALIZATION_MATRIX {
        int user_id PK,FK
        string topic PK
        float ability_theta
        float mastery_score
        int attempts
        int correct_count
        int streak
        int easy_attempts
        int easy_correct
        int medium_attempts
        int medium_correct
        int hard_attempts
        int hard_correct
        string current_difficulty
    }
```

---

## 6. Spesifikasi REST API

| Method | Endpoint | Auth | Fungsi |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/health` | Publik | Status backend, model siap, jumlah bank soal & topik |
| `GET` | `/api/topics?q=&limit=` | Publik | Daftar & pencarian topik SQuAD Indonesia |
| `GET` | `/api/model-metrics` | Publik | JSON lengkap hasil training & evaluasi model |
| `GET` | `/api/docs/{name}` | Publik | Membaca dokumen `prd`, `architecture`, `mascot`, `training` |
| `POST` | `/api/auth/register` | Publik | Registrasi akun + buat sesi sapaan awal |
| `POST` | `/api/auth/login` | Publik | Login & penerbitan token JWT HMAC-SHA256 |
| `GET` | `/api/auth/me` | Bearer | Data profil user aktif |
| `GET/POST` | `/api/sessions` | Bearer | Daftar histori chat / buat sesi baru |
| `GET/DELETE` | `/api/sessions/{id}` | Bearer | Detail pesan sesi (jawaban pending disamarkan) / hapus sesi |
| `POST` | `/api/sessions/{id}/chat` | Bearer | Kirim pesan alami / paragraf materi bebas |
| `POST` | `/api/quiz/generate` | Bearer | Buat soal adaptif berikutnya pada topik tertentu |
| `POST` | `/api/quiz/answer` | Bearer | Evaluasi jawaban, update Personalization Matrix real-time |
| `GET` | `/api/progress` | Bearer | Ringkasan KPI, kurva `θ`, heatmap matriks & rekomendasi |

# PyJourney Backend

Backend Flask modular untuk bot pemandu belajar Python: retrieval **SBERT** + jawaban natural **Qwen3-4B** (server Instabox), dengan MySQL, phpMyAdmin, dan dokumentasi OpenAPI.

## Stack

| Bagian        | Teknologi                                                             |
| ------------- | --------------------------------------------------------------------- |
| Web framework | Flask 3 + flask-smorest (OpenAPI 3 / Swagger UI)                      |
| Database      | MySQL 8.4, SQLAlchemy 2 + Alembic (Flask-Migrate)                     |
| Auth          | JWT access 15 menit + refresh 7 hari, bcrypt                          |
| Rate limit    | Flask-Limiter (Redis di container)                                    |
| AI retrieval  | Sentence-Transformers fine-tuned, embedding `.npy`, fallback leksikal |
| AI generator  | Qwen3-4B via endpoint OpenAI-compatible di Instabox                   |
| Container     | Docker Compose: `api`, `db`, `phpmyadmin`, `redis`                    |

## Struktur

```
backend/
├── .devcontainer/          # devcontainer.json, compose, Dockerfile, init MySQL
├── app/
│   ├── __init__.py         # create_app()
│   ├── config.py           # config per environment dari env var
│   ├── extensions.py       # db, migrate, jwt, bcrypt, limiter, api
│   ├── cli.py              # seed-corpus, create-admin, openapi
│   ├── api/                # registrasi blueprint + health check
│   ├── common/             # error, envelope, pagination, security, logging
│   ├── models/             # tabel SQLAlchemy
│   └── modules/
│       ├── auth/           # router → controller → service → repository
│       ├── materi/
│       ├── chat/
│       ├── feedback/
│       └── ai/             # pipeline, sbert_router, llm_client, prompt
├── migrations/             # Alembic
├── scripts/wait_for_db.py
├── tests/                  # pytest
└── wsgi.py
```

Arah dependensi selalu `router → controller → service → repository → model`. Modul `ai` dipanggil dari `chat/service.py`, tidak pernah dari router.

## Menjalankan

### Devcontainer (cara utama)

Buka folder `backend` di VS Code → **Reopen in Container**. Yang terjadi otomatis:

1. Compose menyalakan `db`, `redis`, `phpmyadmin`, lalu `api`.
2. `post-create.sh` menunggu MySQL, menjalankan `flask db upgrade`, lalu `flask seed-corpus`.
3. API di `http://localhost:5000`, Swagger di `http://localhost:5000/api/docs`, phpMyAdmin di `http://localhost:8081`.

Port: API `5000`, phpMyAdmin `8081`, MySQL hanya `127.0.0.1:3306` (tidak terbuka ke jaringan).

> Artefak model (~466 MB) sengaja tidak di-bake ke image agar build cepat; devcontainer me-mount `backend/` sehingga `training_model/output_artifacts` tetap terbaca. Untuk deploy tanpa bind mount, mount folder itu ke `/app/training_model/output_artifacts:ro`.

### Stage image

- **`base`** (default devcontainer): hanya dependency core. Build cepat, tidak mengunduh torch. Retrieval memakai fallback leksikal.
- **`ai`**: menambah torch CPU + sentence-transformers untuk SBERT asli.

Aktifkan SBERT di devcontainer yang sedang jalan:

```bash
bash scripts/install_ai_deps.sh
```

Atau build image penuh dari host:

```bash
API_BUILD_TARGET=ai docker compose -f .devcontainer/docker-compose.yml build
```

Untuk VS Code **Reopen in Container**, target dibaca dari `.devcontainer/.env` (lokal, tidak di-commit). Ubah satu baris:

```dotenv
API_BUILD_TARGET=base   # atau ai untuk SBERT
```

Versi `sentence-transformers` di `requirements-ai.txt` disamakan dengan versi yang dipakai saat model di-finetune; kalau artefak diganti, cek `finetuned_sbert/modules.json` lalu sesuaikan versinya.

### Lokal tanpa Docker

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt          # core, tanpa torch
export FLASK_APP=wsgi
flask db upgrade
flask seed-corpus
flask run --debug
```

Tanpa `sentence-transformers`, retrieval otomatis memakai fallback leksikal. Tanpa `LLM_API_KEY` (atau `LLM_MOCK=true`), jawaban memakai template — berguna untuk dev/test.

## Environment

Salin `.env.example` menjadi `.env`. Kunci penting:

| Variabel                                   | Fungsi                                                                                       |
| ------------------------------------------ | -------------------------------------------------------------------------------------------- |
| `DATABASE_URL`                             | DSN MySQL, mis. `mysql+pymysql://user:pass@db:3306/pyjourney?charset=utf8mb4`                |
| `SECRET_KEY`, `JWT_SECRET_KEY`             | wajib diganti di produksi                                                                    |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | endpoint Qwen di Instabox (alias lama `BASE_URL`, `API_KEY_LLM_SERVER`, `MODEL` juga dibaca) |
| `AI_ARTIFACTS_DIR`                         | folder `output_artifacts` (model + embedding)                                                |
| `AI_TOP_K`, `AI_MIN_SCORE`                 | jumlah section dan ambang skor retrieval                                                     |
| `LLM_MOCK`                                 | `true` = tidak memanggil server LLM                                                          |
| `CORS_ORIGINS`                             | origin frontend, pisahkan dengan koma                                                        |

**Jangan commit `.env`.** API key yang pernah tertulis di kode lama sebaiknya di-rotate.

## Endpoint

| Method | Path                           | Auth                    | Keterangan                                                                                                                                                                                                     |
| ------ | ------------------------------ | ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/healthz`                     | —                       | liveness                                                                                                                                                                                                       |
| GET    | `/readyz`                      | —                       | cek DB + status AI                                                                                                                                                                                             |
| POST   | `/auth/register`               | —                       | daftar mahasiswa (NPM, email, nama, kelas), langsung dapat token                                                                                                                                               |
| POST   | `/auth/login`                  | —                       | login pakai `identifier` (email/NPM), atau `email`/`npm`                                                                                                                                                       |
| POST   | `/auth/refresh`                | refresh token           | access token baru                                                                                                                                                                                              |
| GET    | `/auth/me`                     | JWT                     | profil                                                                                                                                                                                                         |
| GET    | `/materi/chapters`             | —                       | daftar bab + jumlah section                                                                                                                                                                                    |
| GET    | `/materi/chapters/{slug}`      | —                       | detail bab + section                                                                                                                                                                                           |
| GET    | `/materi/sections/{label}`     | —                       | detail section (label `bab::section`)                                                                                                                                                                          |
| POST   | `/chat/sessions`               | JWT                     | buat sesi                                                                                                                                                                                                      |
| GET    | `/chat/sessions`               | JWT                     | daftar sesi (paginasi)                                                                                                                                                                                         |
| GET    | `/chat/sessions/{id}`          | JWT                     | detail sesi                                                                                                                                                                                                    |
| GET    | `/chat/sessions/{id}/messages` | JWT                     | riwayat pesan                                                                                                                                                                                                  |
| POST   | `/chat/sessions/{id}/messages` | JWT                     | kirim pertanyaan, dapat jawaban + sumber                                                                                                                                                                       |
| POST   | `/execution/run`               | JWT (30/menit per user) | jalankan + nilai kode Python di sandbox; body `{code, chapterSlug?}`; `chapterSlug` opsional — jika diisi, backend mengambil `requiredNodes` & `expectedOutputSnippet` dari quest internal (bukan dari client) |
| POST   | `/feedback`                    | JWT                     | rating 1–5 untuk jawaban asisten                                                                                                                                                                               |

Semua response memakai envelope:

```json
{ "success": true, "data": {}, "meta": {} }
```

```json
{
  "success": false,
  "error": { "code": "not_found", "message": "...", "details": null }
}
```

Registrasi mahasiswa:

```json
{
  "npm": "22123456",
  "email": "siswa@example.com",
  "name": "Siswa",
  "kelas": "TI-3A",
  "password": "rahasia123"
}
```

- NPM wajib unik, format `^\d{8,12}$` (8–12 digit).
- Email wajib unik, password minimal 8 karakter.
- Login menerima `{"identifier": "22123456", "password": "..."}`; `identifier` boleh email atau NPM. Field `email`/`npm` eksplisit juga didukung.
- NPM/email duplikat → `409 conflict`; format salah → `422 validation_error`.

Contoh kirim pesan:

```bash
curl -X POST http://localhost:5000/chat/sessions/1/messages \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"message": "aku bingung cara kerja if"}'
```

```json
{
  "success": true,
  "data": {
    "session_id": 1,
    "message_id": 2,
    "answer": "If dipakai waktu kamu butuh memilih jalur kode...",
    "sources": [
      {
        "label": "percabangan::if-statements",
        "section_title": "Statements if",
        "chapter_title": "Percabangan",
        "url": "/home/materi/percabangan/if-statements",
        "score": 0.87
      }
    ],
    "status": "ok",
    "latency_ms": 1840,
    "model": "qwen3-4b"
  },
  "meta": {}
}
```

`status` bernilai `ok` (LLM menjawab) atau `degraded` (LLM gagal/di-mock, jawaban fallback dari section). Frontend sebaiknya tetap menampilkan jawaban dan sumber saat `degraded`.

## Alur AI

```
query
  → SBERT encode → cosine ke 31 embedding → Top-3 section
  → prompt (system tetap + konteks dibungkus <materi>)
  → Qwen3-4B /chat/completions (timeout 30s, 1 retry, circuit breaker)
  → jawaban + sumber + latency + usage dicatat
```

- **Top-3, bukan Top-1.** Top-1 section pada evaluasi hanya ~32%, Top-3 ~76%; Top-1 chapter ~90%.
- **Fallback berlapis.** SBERT gagal → retrieval leksikal. LLM gagal → jawaban dari section teratas + URL, bukan HTTP 500.
- **Data evaluasi tersimpan** di `retrieval_events` dan `ai_call_logs` (skor, rank, latency, token, status).
- Prompt menolak instruksi yang disisipkan lewat pertanyaan atau isi materi.

### Sinkron materi dari frontend

Sumber kebenaran materi ada di `../frontend/content/corpus/`. Setelah admin mengedit
materi, artefak backend tidak berubah otomatis. Jalankan:

```bash
python scripts/sync_corpus.py            # dry-run: tampilkan section yang berubah
python scripts/sync_corpus.py --apply    # tulis metadata + embeddings (backup .bak)
flask --app wsgi seed-corpus             # perbarui tabel chapters/sections
```

Di devcontainer folder frontend di-mount read-only ke `/corpus_src`
(`CORPUS_SOURCE_DIR`). Kalau hanya mengubah metadata/judul tanpa perlu retrieval,
pakai `--no-embed` untuk melewati hitung ulang vektor.

## Sandbox Eksekusi Kode (`/execution/run`)

Kode mahasiswa dijalankan di subprocess terisolasi, **bukan** sandbox keras:

- `ulimit`: CPU 4 detik, memori virtual 256 MB, file-size 1 MB, `nproc` dibatasi, plus wall-clock timeout 3,5 detik dengan pembunuhan process-group.
- `python -I -S` dengan environment minimal (tanpa `HOME` asli, tanpa network helper) dan `cwd` direktori sementara yang dihapus setelah selesai.
- Import dibatasi allowlist (`math`, `random`, `string`, `itertools`, `collections`, `functools`, `fractions`, `decimal`, `statistics`, `datetime`, `json`, `re`, `typing`); builtin berbahaya (`eval`, `exec`, `open`, `__import__`, dll.) dan atribut `__dunder__` ditolak di level AST sebelum eksekusi.
- Output dibatasi 20.000 karakter.

**Ini batas isolasi untuk development, bukan jaminan keamanan produksi.** Celah di modul C/CPython masih mungkin lolos. Sebelum produksi, ganti dengan container sandbox (mis. gVisor/Firecracker/nsjail) tanpa network dan dengan kuota CPU/memori yang ketat.

Data penilaian (`required_nodes`, `expected_output_snippet` per `chapterSlug`) disimpan di `app/modules/execution/quests.py` — diduplikasi dari `frontend/lib/quests.ts` dan backend yang menjadi sumber kebenaran. Kalau quest di frontend berubah, **edit dua tempat** sampai ada generator bersama.

## Database

Tabel: `users`, `chapters`, `sections`, `chat_sessions`, `chat_messages`, `retrieval_events`, `ai_call_logs`, `feedback`.

Vektor **tidak** disimpan di MySQL; embedding tetap di `training_model/output_artifacts/*.npy` dan dimuat ke memori. Metadata section di-seed dari `corpus_metadata_v2.json` (5 bab, 31 section).

Perintah:

```bash
flask db upgrade                     # terapkan migrasi
flask db migrate -m "pesan"          # setelah ubah model
flask seed-corpus                    # seed idempotent
flask create-admin                   # buat akun admin
flask openapi --output openapi.json  # ekspor kontrak untuk frontend
```

## Test

```bash
pytest
```

Test memakai SQLite in-memory dan pipeline AI palsu, jadi tidak butuh MySQL, torch, atau server LLM.

## Catatan produksi

- Jalankan `gunicorn --preload -w 2 -k gthread --threads 4 wsgi:app`; `SBERT_PRELOAD=true` agar model dimuat sekali di master lalu di-share ke worker.
- Jangan ekspos phpMyAdmin dan port MySQL ke publik.
- Set `SECRET_KEY`/`JWT_SECRET_KEY` acak; `APP_ENV=production` akan menolak secret default.
- Batasi CORS ke origin frontend sebenarnya.

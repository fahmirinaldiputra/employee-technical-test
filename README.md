# Technical Test — Programmer (AI & Web Developer)

**Durasi: 60 menit** · **Live coding** · AI coding tools boleh dipakai.

---

## Konteks

Perusahaan punya teknisi lapangan yang bekerja berdasarkan Scope of Work (SOW).
Setiap teknisi menulis laporan pekerjaan dalam bentuk teks bebas. Manajemen ingin
laporan tersebut dianalisis otomatis oleh AI menjadi data terstruktur:

- pekerjaan selesai
- pekerjaan berjalan
- pekerjaan belum dikerjakan
- kendala
- rekomendasi tindak lanjut

Contoh laporan ada di [`sample/report.txt`](sample/report.txt).

> Perhatikan: "instalasi 5 unit" **tidak** berarti kelima perangkat berhasil dikonfigurasi.
> Output harus mencerminkan isi laporan, bukan asumsi.

---

## Requirement

**Software**

| Kebutuhan | Versi minimum | Catatan |
| --- | --- | --- |
| Python | 3.10 | 3.11 / 3.12 juga boleh |
| Node.js | 20 (LTS) | termasuk `npm` 10+ |
| Git | sembarang | opsional, untuk versioning |
| Editor | - | VS Code / Cursor / dll, bebas |
| OS | Windows 10 / macOS 12 / Ubuntu 20.04 | apa pun yang bisa jalan Python + Node |

Tidak perlu Docker, database, atau cloud account.

**Akses & kredensial**

- `LLM_API_KEY` untuk testing: disediakan interviewer lewat environment (limit penggunaan terbatas).
- `LLM_BASE_URL` dan `LLM_MODEL` mengikuti provider yang dipakai; lihat `.env.example`.
- Koneksi internet: hanya untuk memanggil endpoint LLM. Dependency sudah bisa di-install dari `requirements.txt` dan `package.json`.

**Pengetahuan yang diasumsikan**

- Python: async/await atau `httpx`/`requests`, class dasar.
- HTTP: method, header, status code, JSON.
- React dasar: component, state, fetch.
- Git dasar (opsional, tidak dinilai).

---

## Yang sudah disediakan

| Disediakan                             | Tidak disediakan           |
| -------------------------------------- | -------------------------- |
| Python 3.10+ & Node 20+                | Fungsi `call_llm()`        |
| `backend/` kosong + `requirements.txt` | Endpoint API               |
| `frontend/` kosong React + Vite + TS   | System prompt              |
| `sample/report.txt`                    | Pydantic schema / validasi |
| `.env.example` (LLM_API_KEY, dll)      | Error handling & retry     |
|                                        | UI aplikasi                |

Implementasi **semuanya** tugas Anda.

---

## Task A — Python & LLM Integration

Backend di `backend/`:

1. REST API yang menerima laporan teks.
2. Integrasi LLM via HTTP API.
3. System prompt.

Contoh output yang diharapkan (bentuk boleh berbeda, isi tidak boleh):

```json
{
  "project": "CIT-30",
  "sow": "CIT-30-001",
  "total_devices": 5,
  "completed": [
    { "task": "Instalasi access point", "quantity": 5 },
    { "task": "Konfigurasi perangkat", "quantity": 4 },
    { "task": "Dokumentasi instalasi", "quantity": 4 }
  ],
  "in_progress": ["Konfigurasi VLAN pada 1 perangkat"],
  "pending": ["Pengujian koneksi akhir"],
  "blockers": ["Menunggu akses dari tim network"]
}
```

## Task B — Frontend

Aplikasi React :

- Textarea input laporan + tombol **Analyze**.
- Integrasi ke backend Anda.
- Hasil ditampilkan per kategori.

## Task C — Problem Solving & AI Reliability

## Task D — Improvement

## Menjalankan

**Backend**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
copy ..\.env.example .env     # lalu isi LLM_API_KEY
uvicorn main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

Frontend jalan di `http://localhost:5173`, backend di `http://localhost:8000`.

---

## Ringkasan Implementasi (`fahmi-test`)

Dikerjakan oleh **fahmirinaldiputra** (`fahmirinaldi3011@gmail.com`).

### Yang Telah Dikerjakan

1. **Backend (`backend/`)**
   - **`POST /api/analyze`** ([`backend/main.py`](backend/main.py)): Menerima `{ "report_text": "..." }`, memvalidasi input kosong/invalid (mengembalikan `HTTP 400`), dan mengembalikan JSON terstruktur (`project`, `completed`, `in_progress`, `pending`, `blockers`).
   - **`POST /api/analyze-pdf`** ([`backend/main.py`](backend/main.py), [`backend/pdf_utils.py`](backend/pdf_utils.py)): Mendukung upload laporan dalam format `.pdf` (validasi ekstensi/MIME, maks 5 MB, ekstraksi teks via `pypdf`).
   - **Integrasi LLM & Reliabilitas** ([`backend/llm.py`](backend/llm.py), [`backend/config.py`](backend/config.py), [`backend/schemas.py`](backend/schemas.py)):
     - System prompt anti-halusinasi (hanya mengekstrak fakta eksplisit dari laporan, `temperature: 0`, `response_format: {"type": "json_object"}`).
     - Defensive JSON parsing (membersihkan markdown code fence jika ada) dan validasi ketat Pydantic.
     - Retry 1x untuk timeout/error transien dan pemetaan error ke `HTTP 502` / `503`.
     - Mendukung `LLM_MOCK_MODE=true` di `backend/.env` untuk simulasi/demo tanpa API key.
   - **Health Check (`GET /health`)** & konfigurasi `CORSMiddleware` untuk `http://localhost:5173`.

2. **Frontend (`frontend/`)**
   - Form input laporan (`textarea`), tombol **Analyze**, **Load Sample**, dan **Clear** ([`frontend/src/App.tsx`](frontend/src/App.tsx), [`frontend/src/App.css`](frontend/src/App.css)).
   - Input upload file `.pdf` yang otomatis mengarahkan request ke `POST /api/analyze-pdf`.
   - Indikator loading state, error banner yang jelas, serta tampilan hasil per kategori (`Completed`, `In Progress`, `Pending`, `Blockers`) dan nama `Project`.
   - Proxy `/api` ke `http://localhost:8000` di [`frontend/vite.config.ts`](frontend/vite.config.ts).

3. **Pengujian (`backend/tests/test_analyze.py`)**
   - 11 unit test `pytest` mencakup kasus sukses, `HTTP 400`, `HTTP 502`, `HTTP 503`, markdown-fenced JSON, mock mode, dan upload PDF.
   - Menjalankan test:
     ```bash
     backend\.venv\Scripts\pytest.exe backend\tests\test_analyze.py -v
     ```
   - Build frontend:
     ```bash
     npm --prefix frontend run build
     ```

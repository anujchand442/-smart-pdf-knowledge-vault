# 📚 Smart PDF Knowledge Vault

> **A NoSQL Mini-Project** · Python · Streamlit · PyMuPDF · MongoDB Atlas

Turn scattered PDF files into a **structured, searchable, reusable knowledge library**.  
Upload PDFs once — the app extracts text, generates summaries, keywords, and topics automatically,  
then stores everything in MongoDB so you never re-process the same file again.

---

## ✨ Features

| Feature | Detail |
|---|---|
| **Multi-PDF Upload** | Upload one or multiple PDFs at once with live progress |
| **Validation** | Rejects non-PDFs, empty files, oversized files, and password-protected PDFs |
| **Text Extraction** | Powered by PyMuPDF — fast, accurate, offline |
| **Auto Summary** | Extractive NLP summarizer — no paid API required |
| **Keyword Extraction** | Top-ranked single words and 2-word phrases |
| **Topic Classification** | Matches documents to 11 subject domains (Databases, ML, Cloud, etc.) |
| **Duplicate Detection** | SHA-256 file fingerprint prevents re-processing identical files |
| **Full-Text Search** | Search keywords, topics, filenames, summaries, and extracted text |
| **CRUD Operations** | Create, Read, Update (manual edit + regenerate), and Delete |
| **Download PDF** | Open or download the original stored PDF |
| **Low-Text Handling** | Blank and scanned PDFs are accepted and flagged gracefully |
| **MongoDB Persistence** | All analysis stored in Atlas — instant retrieval without re-reading PDFs |

---

## 🖥️ Screenshots

> Run the app and open `http://localhost:8501` to see the full interface.

**Dashboard · Upload PDFs · My Documents · Search Knowledge · Document Details · About Project**

---

## 🗄️ MongoDB Schema

Database: `smart_pdf_vault`  
Collection: `documents`

```json
{
  "_id":               "ObjectId (auto-generated)",
  "file_name":         "database_normalization.pdf",
  "stored_file_name":  "20261125_134500_a1b2c3_database_normalization.pdf",
  "file_path":         "storage/uploads/20261125_134500_a1b2c3_database_normalization.pdf",
  "file_size_bytes":   48231,
  "file_hash":         "e3b0c44298fc1c149afbf4c8996fb924...",
  "upload_date":       "2026-11-25T08:15:00Z",
  "last_analyzed_at":  "2026-11-25T08:15:02Z",
  "page_count":        12,
  "char_count":        4820,
  "word_count":        780,
  "extracted_text":    "Database normalization is the process of...",
  "summary":           "Normalization organizes relational tables to reduce redundancy...",
  "keywords":          ["normalization", "primary key", "3NF", "redundancy"],
  "topics":            ["Databases & NoSQL", "Data Science & Analytics"],
  "status":            "processed",
  "pdf_metadata":      { "title": "DB Notes", "author": "Anuj" },
  "notes":             "Revision notes for Unit 3 exam."
}
```

**Indexes created automatically:**
- `documents_text_search` — text index across filename, summary, keywords, topics, extracted text
- `idx_upload_date_desc` — newest-first dashboard sorting
- `idx_keywords` — fast keyword array filtering
- `idx_topics` — fast topic array filtering
- `idx_file_hash` — instant duplicate detection

---

## 📁 Project Structure

```
smart-pdf-knowledge-vault/
│
├── app.py                   # Streamlit web application (all 6 pages)
├── requirements.txt         # Python package dependencies
├── .env.example             # Safe template — copy to .env and fill in your URI
├── .env                     # Private secrets (NOT committed to GitHub)
├── .gitignore               # Excludes .env, .venv, uploads, and cache files
├── README.md                # This file
│
├── src/
│   ├── __init__.py          # Marks src as a Python package
│   ├── config.py            # Loads settings safely from .env
│   ├── db.py                # MongoDB Atlas connection, indexes, CRUD, and search
│   ├── storage.py           # Local PDF file save / read / delete helpers
│   ├── pdf_processor.py     # PDF validation and text extraction (PyMuPDF)
│   ├── nlp_analyzer.py      # Free offline summary, keyword, and topic extraction
│   └── vault_service.py     # Orchestrates upload → extract → analyze → store pipeline
│
├── storage/
│   └── uploads/             # Stored PDF files (ignored by Git — stays local only)
│       └── .gitkeep         # Keeps folder present in Git without uploading PDFs
│
└── tests/
    ├── test_config.py        # Stage 1 — settings and package import checks
    ├── test_stage2_pdf.py    # Stage 2 — PDF validation and storage
    ├── test_stage3_nlp.py    # Stage 3 — NLP summary, keywords, topics
    ├── test_stage4_db.py     # Stage 4 — MongoDB CRUD and search (offline mocks)
    ├── test_stage5_ui.py     # Stage 5 — vault service integration
    └── test_stage6_e2e.py    # Stage 6 — all 8 required end-to-end scenarios
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10 or higher ([python.org](https://www.python.org/downloads/))
- A free **MongoDB Atlas** account ([mongodb.com/atlas](https://www.mongodb.com/cloud/atlas/register))
- A free **GitHub** account (for version control — optional)

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/smart-pdf-knowledge-vault.git
cd smart-pdf-knowledge-vault
```

### 2. Create a Virtual Environment

```bash
# Windows
python -m venv .venv
.\.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Set Up MongoDB Atlas (Free)

1. Sign up at [mongodb.com/atlas](https://www.mongodb.com/cloud/atlas/register)
2. Create a **free M0 cluster**
3. Under **Security → Database Access**, create a database user (letters + numbers password only)
4. Under **Security → Network Access**, add IP `0.0.0.0/0` (Allow from anywhere)
5. Click **Database → Connect → Drivers (Python)** and copy the connection string

### 5. Configure Environment Variables

```bash
# Copy the template
cp .env.example .env
```

Open `.env` and fill in your real values:

```env
MONGODB_URI=mongodb+srv://your_user:your_password@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
MONGODB_DB_NAME=smart_pdf_vault
MONGODB_COLLECTION_NAME=documents
MAX_PDF_SIZE_MB=20
UPLOAD_DIR=storage/uploads
```

> ⚠️ **Never commit `.env` to GitHub.** It is already listed in `.gitignore`.

### 6. Run the Application

```bash
# Windows
.\.venv\Scripts\streamlit.exe run app.py

# macOS / Linux
streamlit run app.py
```

Open **`http://localhost:8501`** in your browser.

---

## 🧪 Running Tests

```bash
# Windows
.\.venv\Scripts\python.exe -m pytest -v

# macOS / Linux
python -m pytest -v
```

**Expected output: 28 passed**

The test suite covers all 8 required scenarios:
- Normal PDF upload and analysis
- Multiple PDFs in one batch
- Low-text / scanned PDFs
- Invalid file rejection (5 sub-cases)
- Duplicate upload detection
- Search with matching results
- Search with no results
- Full update + regenerate + delete cycle

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **UI** | Streamlit 1.67 | Web interface — all Python, no HTML/JS needed |
| **PDF Reading** | PyMuPDF 2.1 | Text extraction, page count, metadata |
| **NLP** | Custom Python (free) | Summary, keywords, topics — no paid API |
| **Database** | MongoDB Atlas (free M0) | NoSQL document storage and full-text search |
| **DB Driver** | PyMongo 4.20 | Python ↔ MongoDB communication |
| **Config** | python-dotenv | Safe `.env` loading |
| **Testing** | pytest 9.2 | 28 automated tests across 6 stages |

---

## 🔒 Security Notes

- MongoDB credentials are stored only in `.env` (never in code)
- `.env` is excluded from Git via `.gitignore`
- Uploaded PDFs are stored locally in `storage/uploads/` — excluded from Git
- File validation rejects non-PDFs, empty files, oversized files, and locked PDFs
- Only safe, whitelisted fields can be updated via the edit form
- Error messages never expose database credentials or file paths

---

## 👤 Author

**Anuj** — NoSQL Mini-Project · Final Year / Mini-Project Demonstration  
Built with Python 3.14 · Streamlit · PyMuPDF · MongoDB Atlas

---

## 📄 License

This project is submitted as an academic mini-project and is intended for educational purposes.

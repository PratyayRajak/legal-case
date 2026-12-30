# Bilingual Case-Brief & Rule-Check Engine for Indian Courts

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/release/python-3110/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111.0-teal.svg)](https://fastapi.tiangolo.com/)
[![Next.js 14](https://img.shields.io/badge/Next.js-14.2-black.svg)](https://nextjs.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
> ⚖️ **Mandatory Disclaimer:**  
> **"AI-assisted summary. Verify against the source document."**  
> *"एआई-सहायता प्राप्त सारांश। मूल दस्तावेज़ से सत्यापन करें।"*  
> *This system is a judicial assistant; it never decides cases or issues legal rulings.*

---

## Research question

Can a case brief cite text that appears on the right page and still get the
decision wrong? In Hindi, **दाखिल खारिज** can name a land-record proceeding.
The word खारिज also appears in orders rejecting applications. This prototype
tests how well a Hindi and English extractor can distinguish those uses,
identify the operative sentence and defer uncertain cases to a reviewer.

[Development results](docs/system_report.md) · [Reproduction steps](docs/eval.md) · [Limitations](docs/known-limitations.md)

**[Paired OCR experiment](docs/paired-ocr.md) · [Follow-up study](docs/status-followup.md) · [MSc project report](docs/msc-project-report-2026-12-28.md)**

A historical dismissal used to become a current decision when the sentence moved
to the next page. The revised matcher preserves section context. It passes all
16 report checks and 120 constructed development variants. It still misses
a paraphrase in a separate eight-item diagnostic. These tests exercise text
extraction only. They do not update the PDF evaluation below.

In the original run on the six synthetic development PDFs, the local extractor got 50 of 66 fields
correct. All 48 predicted values had quotations located in OCR text. Only
34 of the 59 positive reference fields had both the right value and the
annotated evidence. Four digital cases had the correct status and quote.
The extractor deferred both scanned cases. The field and language scores remain below the original targets.

## What runs by default

The application processes PDFs, extracts structured fields, displays source
citations and exposes a review workflow. The default path uses deterministic
patterns and BM25 indexing. Callers can inject a model or embedder. The
evaluation uses neither. The application evaluates only active rules. All
supplied rules are drafts, so no legal compliance finding is available.

Use synthetic or authorized de-identified material. Review any output against
the original document. This research prototype has not been validated for
judicial deployment.

## Architecture & Data Flow

```mermaid
flowchart LR
    A[Court PDF] --> B[Ingest & Hardening]
    B --> C[Hybrid OCR & PII Masker]
    C --> D[Chunker and BM25 index]
    D --> E[Evidence-based extraction]
    E --> F[Canonical Normalizer]
    F --> G[Deterministic Rules Engine]
    F --> H[Conflict Detector]
    G & H --> I[FastAPI Services & Jobs]
    I --> J[Next.js Bilingual UI]
```

### Core System Modules

| Layer | Module | Key Capabilities |
| :---: | :--- | :--- |
| **Data Layer** | **Schemas & Data Models** | Pydantic canonical court schemas, pipeline interfaces, versioned models |
| **Ingestion** | **Court OCR & PII Masker** | OpenCV deskew/binarization, Tesseract, Fernet-encrypted Indian PII masking |
| **Retrieval** | **Structure-Aware Retriever** | Section-aware chunks, BM25, optional dense ranking via an injected embedder |
| **Extraction** | **Field extractor** | Candidate extraction with verbatim Unicode NFKC citation verification |
| **Normalization** | **Ontology & Conflict Engine** | Concept ontology mapper, cross-document temporal & party conflict detector |
| **Reasoning** | **Deterministic Rules Engine** | Declarative rules with active-only application checks |
| **Backend API** | **FastAPI Async Engine** | Async REST API endpoints, 10-stage background job runner, SHA-256 audit logs |
| **Frontend UI** | **Judicial Web Interface** | Next.js 14 + Tailwind split-screen viewer, bidirectional citation jumping, PDF/Text exports |
| **Evaluation** | **Benchmark & SMT Suite** | Synthetic field evaluation, measured OCR errors, optional IL-TUR party-name diagnostic and separate Z3 examples |
| **Security** | **Data Sovereignty & Defense** | PII masking and input sanitization for development |
| **Deployment** | **Containerized Infrastructure** | Multi-stage Docker, AWS Mumbai (`ap-south-1`) production spec, operations runbook |

---

## Quick Start (Development)

### 1. Prerequisites
- Python 3.11+
- Node.js 18+ (for frontend)
- Tesseract OCR (with `tessdata` including `hin` and `eng`)

### 2. Backend Setup
```bash
git clone https://github.com/PratyayRajak/legal-case.git
cd legal-case

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies in editable mode
python -m pip install -e ".[dev]"
python -m spacy download en_core_web_lg

# Configure environment
test -f .env || cp .env.example .env

# Run FastAPI backend server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Backend API will be accessible at `http://localhost:8000`.  
Swagger documentation available at `http://localhost:8000/docs`.

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Frontend application will be accessible at `http://localhost:3000`.

---

## Deployment examples (Docker Compose)

The deployment files are examples. Check configuration, credentials, data handling and access controls before use.

```bash
# Configure production secrets
cp .env.production.example .env.production
nano .env.production

# Build and start services
docker compose -f docker-compose.prod.yml up -d --build

# Check health
docker compose -f docker-compose.prod.yml ps
```

See [`docs/deployment.md`](docs/deployment.md) and [`deploy/aws-ecs-mumbai.md`](deploy/aws-ecs-mumbai.md) for detailed cloud architecture in AWS `ap-south-1` (Mumbai).

---

## Running Verification & Tests

### Run Unit & Integration Tests
```bash
pytest tests/unit/ tests/integration/ -v
```

### Run Linters & Type Checking
```bash
# Code style and formatting
ruff check .

# Static type checking
mypy app/ pipeline/ rules/ eval/
```

### Reproduce the development scores

The final command exits with status 1 while the original quality thresholds remain unmet.
```bash
python -m eval.run_eval
python -m eval.run_eval --ci-gate
```

---

## Documentation Index

- **[System Architecture & Design Principles](docs/architecture.md)**
- **[Research question and measured results](docs/system_report.md)**
- **[Production Operations & Deployment Runbook](docs/deployment.md)**
- **[AWS ap-south-1 (Mumbai) Deployment Specification](deploy/aws-ecs-mumbai.md)**
- **[Data Privacy & DPDPA 2023 Handling](docs/data-handling.md)**
- **[Security Architecture & Threat Model](docs/security.md)**
- **[Rules Authoring & Legal Verification](docs/rules-authoring.md)**
- **[Bilingual Glossary Authoring](docs/glossary-authoring.md)**
- **[Known Limitations](docs/known-limitations.md)**

---

## License

This project is licensed under the MIT License.

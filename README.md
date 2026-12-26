<p align="center">
  <img src="docs/media/mizan-cover.png" alt="Mizān — Zakat, grounded in sources. Geometric Mizān wordmark and a luminous jade sculpture." width="100%">
</p>

# Mizān · ميزان

**A source-first, multilingual AI assistant for exploring Zakat, with a particular focus on corporate and financial Zakat.** Mizān combines retrieval-augmented generation (RAG), traceable PDF citations and a calm, immersive interface.

> **Public portfolio edition.** This repository contains a curated copy of the application code and approved brand assets. The full development repository, original documents, extracted text, OCR fixtures and vector index remain private and are not included. This is not a hosted chatbot, and corpus rights must be obtained independently. See [rights and attribution](RIGHTS.md).

<p>
  <a href="#visual-identity">Visual identity</a> ·
  <a href="#product-experience">Product experience</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#evaluation">Evaluation</a> ·
  <a href="#local-setup">Local setup</a>
</p>

| Reference works | Indexed passages | Languages | Embedding dimensions |
| :---: | :---: | :---: | :---: |
| **7** | **2,545** | **FR · EN · AR** | **384** |

## Visual identity

*Mizān* means balance. The geometric wordmark incorporates a pair of scales, connecting the name to the project's emphasis on careful attribution and measured knowledge. The organic jade sculpture introduces movement without overwhelming the reading experience; it is echoed by a small animated assistant avatar.

<p align="center">
  <a href="docs/media/mizan-motion.mp4">
    <img src="docs/media/mizan-motion.gif" alt="Animated jade sculpture rotating in a dark green environment with subtle glimmering particles." width="720">
  </a>
  <br>
  <sub>Motion study — excerpt from the original art-direction concept, not a live application recording.</sub>
</p>

<p align="center">
  <a href="docs/media/mizan-motion.mp4">View the motion study (MP4)</a> ·
  <a href="frontend/public/brand/mizan-entete.svg">View the final wordmark</a>
</p>

### Colour system

![Mizān palette: Pine #071F20, Malachite #164D40, Jade #89DBAD, Citron #DCF69C and Ivory #F5F3E8](docs/media/mizan-palette.png)

The palette uses deep **Pine** and **Malachite** as its foundation, luminous **Jade** for movement, **Citron** for emphasis, and **Ivory** for text and reading surfaces.

| Typeface | Application |
|---|---|
| Fraunces | Editorial headlines and a distinctive, expressive voice |
| DM Sans | Interface controls and readable documentary responses |
| IBM Plex Sans Arabic | Arabic typography and right-to-left reading |

The implemented interface uses a procedurally rendered Three.js sculpture inspired by the motion study; it is not the exact 3D object shown in that concept.

## Product demo

[![Watch the Mizān product demo](docs/media/mizan-demo-thumbnail.png)](docs/media/mizan-demo.mp4)

A live application demonstration showcasing Mizān's interface,
multilingual capabilities, 3D animation and traceable citations.

## Product experience

- **Ask in three languages.** A multilingual interface supports French, English and Arabic, including right-to-left typography.
- **Read with context.** Responses include linked source passages, PDF filenames, page numbers and excerpts.
- **Explore the library.** Seven reference works are indexed, and authorized local PDF files can be consulted directly.
- **Follow the evidence.** The RAG pipeline supports source-aware retrieval, targeted calendar comparisons and bounded model fallback.
- **Keep the interface calm.** Procedural 3D motion, soft ambient lighting, responsive layouts, and mathematical equation rendering reinforce the documentary experience.

Mizān is a documentary MVP, not a fatwa service, certified Zakat calculator or production multi-user service.

## Architecture

```mermaid
flowchart LR
    UI["Next.js interface"] -->|POST /api/chat| API["FastAPI"]
    API --> RAG["RAG orchestration"]
    RAG --> E5["Multilingual E5"]
    E5 --> DB[("ChromaDB · zakat_v1")]
    DB -->|Relevant passages| RAG
    RAG --> LLM["OpenRouter · model + fallback"]
    LLM --> RAG
    RAG -->|Answer + citations| API
    API --> UI
    UI -->|PDF consultation| API
```

| Layer | Technology |
|---|---|
| Frontend | Next.js · TypeScript · Tailwind CSS |
| Visual experience | Three.js · React Three Fiber · Motion |
| Backend | Python · FastAPI · Uvicorn |
| Information retrieval | Sentence Transformers · multilingual E5 · ChromaDB |
| Language generation | OpenRouter via OpenAI-compatible SDK |

### Retrieval workflow

1. Encode the question with multilingual E5.
2. Retrieve relevant passages from the persistent vector index. For named calendar questions, apply a more targeted, source-aware search.
3. Supply the selected evidence and page references to the configured language model.
4. Validate the response format and citation references. Comparative calendar requests additionally enforce source-scoped citations and check explicitly stated percentages. If the synthesis fails those checks, return clearly labelled original excerpts instead.

## Evaluation

**Development snapshot — 26 December 2026**

| Metric | Observed result |
|---|---:|
| Corpus size | 2,545 unique indexed passages |
| API evaluation | 12/12 questions executed |
| Valid API response contracts | 12/12 |
| Technical errors during the full run | 0 |
| Automatic controls | 9/12 passed |
| Documentary responses with recognized citations | 6/7 |
| Median response latency | 7.12 s |
| Frontend production build | Passed, including TypeScript |

The three flagged responses were reviewed: two correctly refused an unrelated or insufficient-data request; the other exposed a language mismatch and alternative citation brackets. A final output-format correction normalizes those brackets and strengthens the language instruction, but post-correction model behaviour has not yet been re-evaluated.

**These metrics describe technical behaviour, not verified religious accuracy.** The full set of twelve responses was not independently validated on semantic or religious grounds.

## Local setup

<details>
<summary><strong>Run the local development environment</strong></summary>

The verified development environment is Windows with Python 3.11. Run the frontend and backend in separate terminals.

### 1. Python environment

In the repository root, activate your existing virtual environment or create a new one.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-runtime.txt
```

The runtime requirements are a starting list, not a frozen set of the original environment's versions. Corpus preparation/OCR has additional requirements. Use the previously tested environment when available.

Copy the configuration template to `.env` **only if the file does not already exist**, and fill in your own OpenRouter API key.

```powershell
Copy-Item .env.example .env
```

No API key belongs in the Next.js frontend or in Git.

### 2. Local corpus and model

The repository code alone does not include the licensed PDFs, processed passages, or vector database. Keep your authorized local corpus and existing processed files in:

```text
data/
  raw/           # Authorized PDF reference works
  processed/     # Prepared passages and evaluation artifacts
  chromadb/      # Existing persistent vector index, zakat_v1
```

The multilingual E5 model must be available in the local Sentence Transformers cache. The indexing workflow uses `src/indexer_corpus.py` with the verified processed corpus. A fresh empty data directory is not sufficient to run the existing RAG. The original corpus-preparation pipeline and exact verified corpus are not distributed in this portfolio edition. The included indexing and evaluation scripts are provided to document the method and require separately authorized, correctly prepared inputs.

### 3. Start the API

From the root, with the virtual environment active:

```powershell
python -m uvicorn api:app --app-dir src --host 127.0.0.1 --port 8000
```

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Service and collection status |
| `POST /api/chat` | JSON body `{"question":"..."}` |
| `GET /api/documents/{filename}` | Allowlisted local PDF consultation |

### 4. Start the frontend

```powershell
cd frontend
npm ci
npm run dev
```

Copy `frontend/.env.example` to `frontend/.env.local` only if it does not already exist. The default local API URL is `http://127.0.0.1:8000`. Open `http://localhost:3000`.

### 5. Production build

```powershell
npm run build
npm run start
```

The frontend build does not deploy or start the Python service. Keep FastAPI running locally.

### 6. Evaluation suite

From the project root, with the backend running:

```powershell
python src/test_rag.py --suite full
```

</details>

## Scope, privacy and next steps

- Mizān is a documentary assistant, not a fatwa service or certified Zakat calculation authority. The corpus and answers require expert review before being relied upon for religious or financial decisions.
- Model availability, output and latency may vary with the provider. Questions and retrieved excerpts are sent to the configured external OpenRouter model; avoid entering confidential personal or financial data.
- The local backend has no authentication, persistent server-side conversation memory or production rate limiting. Do not expose it directly to the public internet without appropriate safeguards.
- The PDF endpoint is intended for authorized local consultation only. Do not publish copyrighted reference material or derived corpus data without redistribution rights. The publication of this repository does not grant permission to use, index, distribute, or transmit third-party documents.
- Git ignore rules do not remove previously tracked files or secrets from history. See the project's `.gitignore` for exclusions.

**Roadmap:** expert validation, more consistent multilingual generation, improved citation quality, secure deployment, and optional authenticated conversation persistence.

---

<p align="center">
  <img src="frontend/public/brand/monogramme.svg" width="42" alt="Mizān monogram">
  <br>
  <sub>Mizān · Documentary knowledge, with care and traceability.</sub>
</p>

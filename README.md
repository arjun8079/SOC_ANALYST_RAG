# AI SOC Analyst

**Playbook-grounded security log triage with local semantic retrieval and an optional LLM.**

![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?logo=streamlit&logoColor=white)
![FAISS](https://img.shields.io/badge/Vector%20search-FAISS-00599C)
![Hugging Face](https://img.shields.io/badge/Embeddings-Hugging%20Face-FFD21E?logo=huggingface&logoColor=black)
[![CI](https://github.com/arjun8079/SOC_ANALYST_RAG/actions/workflows/ci.yml/badge.svg)](https://github.com/arjun8079/SOC_ANALYST_RAG/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## Overview

Security teams need to connect incoming logs to relevant response guidance without losing the context of each event.
This project extracts playbook sections from a PDF, embeds them locally, and retrieves the closest sections for a parsed log.
A configured Gemini or OpenAI provider can produce a five-field triage response grounded in those sections.
If there is no usable API key or a live request fails, the application uses a local playbook fallback; below-threshold results are marked for manual review.

The bundled PDF and `new_logs.txt` contain **fabricated demonstration data**, not real organization telemetry.

## Key Features

- **Heading-based PDF ingestion:** Extracts sections under `Quick Reference`, `Severity Guide`, and `Alert N: ...` headings, with alert type, severity, and page metadata.
- **Local semantic embeddings:** Uses `sentence-transformers/all-MiniLM-L6-v2`; inference runs locally after the model is available in the Hugging Face cache.
- **FAISS retrieval:** Uses normalized `float32` vectors with `IndexFlatIP`, which gives cosine similarity for these vectors. Returns up to three chunks by default.
- **Log parsing:** Extracts core fields (`user`, `event`, `src_ip`, `host`, `process`, `size`) and additional `key=value` fields from log lines.
- **Two run modes:** `src.main` runs the ingest-and-triage CLI pipeline; `app.py` provides a Streamlit dashboard for pasted or uploaded text logs.
- **Analyst dashboard:** The dark SOC-themed UI supports single- and multi-log triage, a batch summary table, severity and response cards, report downloads, and sidebar downloads for the bundled PDF and TXT logs.
- **Five-field triage format:** Prompts for `Severity`, `Analysis`, `Recommended Response`, `Do`, and `Don't`.
- **No-match handling:** A score below the configured threshold returns `Needs Review`, skips LLM triage, and requires human assessment instead of guessing severity.
- **LLM fallback:** Gemini `429` and `503` responses are retried three times with 2, 4, and 8 second waits. If a live request still fails, a playbook-based response is returned with a note.
- **Publishable synthetic logs:** `docs/sample_logs.txt` uses documentation-only IP addresses and the reserved `.invalid` domain.
- **Local artifacts:** Saves the FAISS index, chunk metadata, and embedder model identifier under `vectorstore/`; these generated store files are ignored by Git and can be rebuilt.

## Architecture

```mermaid
flowchart LR
    PDF["Playbook PDF"] --> EXTRACT["PDF text extraction<br/>pypdf"]
    EXTRACT --> CHUNK["Heading-based chunking<br/>type, severity, page"]
    CHUNK --> EMBED["Local embeddings<br/>Sentence Transformers"]
    EMBED --> STORE["FAISS IndexFlatIP<br/>+ JSON chunk metadata"]

    LOG["Pasted or uploaded logs<br/>or new_logs.txt"] --> PARSE["Key-value log parser"]
    PARSE --> RETRIEVE["Retriever<br/>top-k + threshold"]
    STORE --> RETRIEVE

    RETRIEVE -->|Match: retrieved chunks| PROMPT["Prompt + system rules<br/>+ few-shot examples"]
    RETRIEVE -->|Below threshold| NO_MATCH["Needs Review<br/>No LLM call"]
    NO_MATCH --> OUTPUT
    PROMPT -->|Key configured| API["Configured Gemini or OpenAI API"]
    PROMPT -->|No usable key| FALLBACK["Local playbook fallback"]
    API -->|Successful response| OUTPUT["Five-field triage output"]
    API -->|Request failure| FALLBACK
    FALLBACK --> OUTPUT
```

## Tech Stack

| Area | Technology | Role |
|---|---|---|
| Runtime | Python 3.12+ | CLI, ingestion, parsing, and triage orchestration |
| Dashboard | Streamlit | Interactive log input, TXT upload, results, and report download |
| PDF ingestion | pypdf | Extracts text from the bundled playbook PDF |
| Embeddings | Hugging Face Sentence Transformers, `all-MiniLM-L6-v2` | Creates local normalized text embeddings |
| Vector search | `faiss-cpu`, `IndexFlatIP` | Ranks vectors by inner product / cosine similarity |
| Numerical arrays | NumPy | Stores and passes `float32` embedding vectors |
| LLM transport | Requests | Calls the configured Gemini or OpenAI API |
| Configuration | python-dotenv + JSON | Loads local environment variables and `config.json` |
| Tests | unittest-compatible tests, runnable with pytest | Checks chunking, retrieval, triage, persistence, and Gemini retries |

## Project Structure

Source files and publishable sample data are shown below. `.env` files, Python caches, generated chunks, and the generated vector store are omitted.

```text
soc-rag-analyst/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   └── bug_report.yml
│   ├── workflows/
│   │   └── ci.yml
│   └── pull_request_template.md
├── .editorconfig
├── .env.example
├── .gitattributes
├── .gitignore
├── .pre-commit-config.yaml
├── app.py
├── config.json
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── SECURITY.md
├── docs/
│   ├── sample_logs.txt
│   └── screenshots/
│       └── README.md             # Placeholder for a future Streamlit screenshot
├── new_logs.txt                  # Fabricated demonstration logs
├── prompts/
│   ├── chat_template.txt
│   ├── few_shot_examples.json
│   └── system_prompt.txt
├── pyproject.toml
├── requirements-dev.txt
├── requirements.txt
├── data/
│   └── raw/
│       └── AI SOC Analyst Fake Alerts.pdf
├── src/
│   ├── config.py
│   ├── ingest/
│   │   ├── load_pdf.py
│   │   └── chunker.py
│   ├── llm/
│   │   └── llm_client.py
│   ├── main.py
│   ├── models.py
│   ├── rag/
│   │   ├── embedder.py
│   │   ├── retriever.py
│   │   └── vector_store.py
│   └── triage/
│       ├── analyst.py
│       └── log_parser.py
├── tests/
│   ├── test_chunker.py
│   ├── test_llm_client.py
│   ├── test_log_parser.py
│   ├── test_retriever.py
│   └── test_triage.py
```

## Quick Start

Python 3.12 or later is required. Run commands from the project root.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

The development requirements include the runtime requirements, pytest, Ruff, Black, and pre-commit. The embedding model is downloaded from Hugging Face on first use; subsequent embedding and retrieval run locally.

### Optional LLM configuration

Without an API key, matched logs use the local playbook fallback. To enable live responses, create `.env` from the example if needed and add the key for the provider selected in `config.json`.

Windows PowerShell:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Linux:

```bash
[ -f .env ] || cp .env.example .env
${EDITOR:-nano} .env
```

The default provider is Gemini (`GEMINI_API_KEY`). If `llm.provider` is changed to `openai`, set `OPENAI_API_KEY` and configure an appropriate model. Keep `.env` private; never commit it or include real credentials in issues, logs, or documentation.

### CLI

```console
python -m src.main
```

The CLI extracts the configured PDF, rebuilds the chunks and vector store, then triages each non-empty, non-comment line in `new_logs.txt`.

To create heading-based chunks without running triage:

```console
python -m src.ingest.chunker
```

### Streamlit dashboard

```console
python -m streamlit run app.py
```

The dashboard accepts pasted log entries or an uploaded `.txt` file. It displays match status, score, threshold, severity, and response fields; multiple results are summarized in a table. The selected incident report can be downloaded, as can the bundled PDF and `new_logs.txt` from the sidebar.

### Tests

For an offline test run, disable `.env` loading and clear any provider keys first.

Windows PowerShell:

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
$env:GEMINI_API_KEY = ""
$env:OPENAI_API_KEY = ""
python -m pytest
python -m ruff check app.py src tests
python -m black --check app.py src tests
```

Linux:

```bash
PYTHON_DOTENV_DISABLED=1 GEMINI_API_KEY= OPENAI_API_KEY= python -m pytest
python -m ruff check app.py src tests
python -m black --check app.py src tests
```

## Configuration

`config.json` is non-secret configuration. API keys belong in `.env` or the process environment.

| Setting | Current value | Description |
|---|---|---|
| `llm.provider` | `gemini` | Active provider; the client also supports `openai` |
| `llm.model` | `gemini-3.5-flash-lite` | Model name sent to the active provider |
| `llm.temperature` | `0.4` | Generation temperature |
| `rag.embedding_backend` | `sentence-transformers` | Describes the embedding implementation |
| `rag.embedding_model` | `sentence-transformers/all-MiniLM-L6-v2` | Model identifier; the current default is also defined in `src/rag/embedder.py` |
| `rag.top_k` | `3` | Maximum retrieved chunks |
| `rag.similarity_threshold` | `0.3524` | Scores below this are marked `no match` |
| `paths.pdf_path` | `data/raw/AI SOC Analyst Fake Alerts.pdf` | Source playbook |
| `paths.chunks_path` | `data/chunks/chunks.json` | Generated chunk JSON |
| `paths.vectorstore_dir` | `vectorstore` | FAISS index and metadata directory |
| `paths.new_logs_path` | `new_logs.txt` | CLI demonstration log input |
| `paths.system_prompt_path` | `prompts/system_prompt.txt` | Analyst rules |
| `paths.few_shot_examples_path` | `prompts/few_shot_examples.json` | Prompt examples |
| `paths.chat_template_path` | `prompts/chat_template.txt` | Prompt template |

The app and CLI use the configured similarity threshold. The Streamlit dashboard does not currently expose threshold or `top_k` sliders.

## Example

This is the unmatched printer-jam example and deterministic response observed in an offline `py -m src.main` run. The bundled input is fabricated demonstration data.

**Input log**

```text
2026-12-25 18:00:00 | user=guest.sensor | event=PRINTER_JAM | host=FLOOR2-PRINTER | status=paper_empty
```

Observed retrieval result: `no match`, best score `0.1837`, threshold `0.3524`.

**Observed five-field output**

```text
Severity: Needs Review
Analysis: No relevant playbook match was found, so severity cannot be assigned automatically. Log reviewed: 2026-12-25 18:00:00 | user=guest.sensor | event=PRINTER_JAM | host=FLOOR2-PRINTER | status=paper_empty
Recommended Response: Route this alert to a SOC analyst for manual triage.
Do: Preserve the original log and collect related user, host, and event context.
Don't: Do not infer a severity or close the alert based on this result.
```

Live LLM wording can vary between runs. No-match responses are generated locally and do not call the LLM.

## Playbook Coverage

The bundled PDF produces seven chunks: two reference sections and the five alert playbooks below.

| Alert type | Playbook severity |
|---|---|
| Brute Force Login | High |
| Suspicious Data Upload | Critical |
| Encoded PowerShell Command | High |
| Phishing Email | Medium |
| Normal Login (False Alarm) | Low |

These entries describe the bundled demo playbook, not comprehensive production detection coverage. Unmatched log types are not represented as additional playbooks.

## Design Decisions

- **Chunk on headings:** The source PDF is organized into named reference and alert sections. Keeping each section intact preserves its response guidance and associates it with its alert type, severity, and page.
- **Use normalized vectors with FAISS inner product:** The embedder returns normalized `float32` vectors, so `IndexFlatIP` provides cosine-similarity ranking without a separate vector database.
- **Use a sample-calibrated threshold:** On the bundled `new_logs.txt` run, the lowest score among the five playbook examples was about `0.5210`, while the printer-jam example scored about `0.1837`. The configured `0.3524` separates those examples; it is not a general-purpose accuracy guarantee.
- **Prefer manual review to a guessed severity:** A below-threshold result is labeled `no match` and returns `Needs Review` without calling the LLM or assigning an unsupported severity.
- **Keep the fallback local:** If the configured provider has no usable key or its request fails, a response is built from retrieved playbook content. Gemini `429` and `503` failures receive three retries before this fallback is used.

## Limitations and Roadmap

### Limitations

- The bundled knowledge base has five alert playbooks and two reference sections. It is a demonstration corpus, not a complete SOC taxonomy.
- Heading recognition is tailored to `Quick Reference`, `Severity Guide`, and `Alert N: ...` sections; arbitrary PDF layouts may not produce useful chunks.
- The single threshold is calibrated against the bundled examples. New logs and playbooks should be evaluated before using a different corpus.
- No formal accuracy benchmark or production evaluation dataset is included.
- When an API key is configured, the corresponding provider receives the prompt and log content. Review data-handling requirements before sending real telemetry.
- The dashboard has no built-in authentication or authorization.

### Roadmap

- Evaluate retrieval thresholds against a larger, labeled set of representative logs.
- Add validation and diagnostics for PDFs with unsupported heading structures.
- Add deployment controls such as authentication and operational monitoring before broader use.

## License

This project is distributed under the [MIT License](LICENSE). The checked-in `LICENSE` file contains the full MIT terms.

# Contributing

Thanks for helping improve AI SOC Analyst. Contributions should keep the project
accurate, testable, and safe to share publicly.

## Before opening an issue or pull request

- Search existing issues and pull requests for related work.
- For suspected security vulnerabilities, follow [SECURITY.md](SECURITY.md)
  instead of opening a public issue.
- Use synthetic logs only. Do not submit real telemetry, personal data, API keys,
  or other secrets.

## Local setup

Use Python 3.12 or later. From the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

On Linux, create and activate the environment with:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

The embedding model is downloaded from Hugging Face the first time it is needed.
Tests and the local playbook fallback do not require an LLM API key.

## Checks

Run the same checks used by CI before submitting. The test command below disables
`.env` loading and clears provider keys so tests do not make live LLM requests.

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

Add or update focused tests when changing behavior. Keep sample logs synthetic
and avoid adding generated chunks, vector indexes, caches, or local environment
files.

## Pull requests

Keep changes focused, describe user-visible behavior and limitations, and include
the commands used to verify the change. Update documentation when behavior or
configuration changes.

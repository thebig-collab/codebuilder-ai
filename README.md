# CodeBuilder AI

A Windows desktop starter for creating and editing web projects with AI assistance.

Features: a refreshed dark desktop UI, project file filtering, create-file and create-folder tools, project-wide text search, in-file find, keyboard shortcuts, code-selection context for AI, HTML preview, selectable AI providers (OpenAI, Google Gemini, and local Ollama), connection testing, safe project-root file access, and Windows EXE build via GitHub Actions.

## Run from source
Python 3.11+ is required only for development:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m codebuilder
```

## AI setup
Open **Settings → AI Settings** and choose a provider:

- **OpenAI** — enter an OpenAI API key and a model. API billing/credits are separate from ChatGPT subscriptions.
- **Google Gemini** — create an API key in [Google AI Studio](https://aistudio.google.com/apikey), then paste it into the API key field.
- **Ollama (Local)** — install [Ollama](https://ollama.com), start a model such as `ollama run llama3.2`, and leave Ollama running. No cloud API key is required; the default local address is `http://localhost:11434`.

Use **Test connection** in AI Settings to check the selected provider before saving. In the editor, use the project filter to narrow the file list, **Search project** to find text across files, **Find in file** or `Ctrl+F` to locate text, and `Ctrl+S` to save. Create nested folders with **New folder**. When code is selected, it is included as extra context in your next AI prompt. For Ollama, the model name in the app must match a model installed in Ollama.

The app does not bundle API keys. Keep keys private and do not commit them to the repository.

## Tests
`python -m unittest discover -s tests -v`

## Build
GitHub Actions builds a standalone CodeBuilderAI.exe on Windows and uploads CodeBuilderAI-Windows.zip. The target PC does not need Python.

## Security
Generated code is not executed automatically. File operations are restricted to the selected project directory. Preview untrusted HTML only if you trust its contents.

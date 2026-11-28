# CodeBuilder AI

A Windows desktop starter for creating and editing web projects with AI assistance.

Features: PySide6 desktop interface, project file list, editor, HTML preview, OpenAI-compatible API settings, safe project-root file access, and Windows EXE build via GitHub Actions.

## Run from source
Python 3.11+ is required only for development:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m codebuilder
```

## AI setup
Open Settings in the app and enter an OpenAI-compatible API base URL, model name and API key. The app does not bundle an API key.

## Tests
`python -m unittest discover -s tests -v`

## Build
GitHub Actions builds a standalone CodeBuilderAI.exe on Windows and uploads CodeBuilderAI-Windows.zip. The target PC does not need Python.

## Security
Generated code is not executed automatically. File operations are restricted to the selected project directory. Preview untrusted HTML only if you trust its contents.

# Resume Screening System

A local Flask application for extracting information from resume images, ranking candidates with a transparent rule-based score, filtering by skills, and asking questions about the scanned results.

> **Prototype only:** This project is an educational screening aid, not an employment decision system. Its OCR and scoring heuristics can be inaccurate or biased. Review every result manually; do not use scores as the sole basis for hiring decisions.

## Features

- Upload and scan PNG, JPG, and JPEG resume images with Tesseract OCR.
- Extract candidate name, email, years of experience, education keywords, and skills.
- Rank and filter candidates using a simple heuristic score.
- Browse results in a Flask dashboard with search and summary cards.
- Ask basic questions about scanned candidate data using the built-in rule-based assistant.
- Optional command-line Q&A using Ollama and the `llama3` model.

## Requirements

- Python 3.10 or newer
- Tesseract OCR installed separately and available on `PATH`
- Ollama and the `llama3` model only if using the optional command-line assistant

## Run locally

Create and activate a virtual environment, then install Python dependencies:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

macOS/Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000**. The app creates a local `resumes/` folder for uploaded images. By default, candidate files stay in that folder and are ignored by Git.

If Tesseract is not on `PATH`, set `TESSERACT_CMD` to its executable path. To store uploaded resumes elsewhere, set `RESUME_FOLDER` before starting the app.

Windows PowerShell example:

```powershell
$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
$env:RESUME_FOLDER = "C:\local-private-data\resumes"
python app.py
```

## Optional command-line assistant

Install and start Ollama, then download the model:

```bash
ollama pull llama3
```

Set `RESUME_FOLDER` if your images are not in the project’s default `resumes/` folder, then run:

```bash
python resume_screening.py
```

## Scoring and limitations

The score is a basic heuristic based on detected experience, recognized skills, education keywords, and a few resume terms. OCR can misread text, and the skill list and scoring weights are intentionally simple. This is not a validated hiring model.

The web app is intended for local development and has no authentication or production deployment hardening. Resume files may contain sensitive personal information: use synthetic test files, keep uploaded resumes private, and do not expose the app to the public internet.

## Project files

- `app.py` — Flask API and local web server
- `templates/index.html` — dashboard markup
- `static/` — frontend styles and JavaScript
- `resume_screening.py` — command-line OCR, scoring, and optional Ollama assistant
- `resume_screening.ipynb` — notebook version of the exploration; saved outputs are cleared to avoid publishing candidate data
- `requirements.txt` — Python dependencies

## License

No license is currently specified. Add a license before permitting reuse or redistribution.

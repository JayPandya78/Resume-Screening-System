"""
app.py — Flask backend for the Resume Screening UI
Run:  python app.py
Then open: http://localhost:5000
"""

import os
import re
import json
import threading
import cv2
import numpy as np
import pytesseract
from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_cors import CORS
from PIL import Image
from werkzeug.utils import secure_filename

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TESSERACT_CMD = os.environ.get("TESSERACT_CMD")
if TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

RESUME_FOLDER = os.environ.get("RESUME_FOLDER", os.path.join(BASE_DIR, "resumes"))
UPLOAD_FOLDER = RESUME_FOLDER          # uploads go to same folder
ALLOWED_EXT   = {"png", "jpg", "jpeg"}

app = Flask(__name__)
CORS(app)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024   # 16 MB

# ─────────────────────────────────────────────
# IN-MEMORY CACHE
# ─────────────────────────────────────────────
_cache: dict = {"ranked": [], "context": "", "scanning": False, "scan_error": ""}
_cache_lock = threading.Lock()

SKILLS_DB = [
    "python","machine learning","sql","tensorflow","deep learning","nlp","data visualization",
    "java","javascript","spring boot","react","node.js","rest apis","mongodb","html","css",
    "git","aws","kotlin",
    "project management","risk management","agile","scrum","waterfall","stakeholder communication",
    "leadership","process improvement","process optimization","budgeting","scheduling",
    "sales planning","sales forecasting","strategic planning","market analysis",
    "revenue growth","team leadership",
    "financial modeling","forecasting","financial reporting","excel","vba",
    "digital marketing","seo","sem","email marketing","content creation","social media management",
    "crm","salesforce","hubspot","negotiation","contract negotiation","communication",
    "lean six sigma","inventory management","data analysis","cost reduction",
    "ethical hacking","network security","cryptography","penetration testing",
    "kali linux","cybersecurity",
]

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def extract_text(path: str) -> str:
    return pytesseract.image_to_string(Image.open(path))


def extract_name(text: str) -> str:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for line in lines[:6]:
        words = line.split()
        if 2 <= len(words) <= 4 and all(w[0].isupper() for w in words if w):
            return line
    return "Unknown Candidate"


def extract_email(text: str) -> str:
    m = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    return m.group(0) if m else "Not Found"


def extract_experience(text: str) -> int:
    for pattern in [r"(\d+)\+?\s*years", r"(\d+)\s*yrs", r"(\d+)\s*year"]:
        m = re.search(pattern, text.lower())
        if m:
            return int(m.group(1))
    return 0


def extract_skills(text: str) -> list:
    t = text.lower()
    return sorted(set(s for s in SKILLS_DB if s in t))


def extract_education(text: str) -> list:
    keywords = ["b.tech","b.e","m.tech","mba","phd",
                 "computer science","engineering","bachelor","master","degree"]
    t = text.lower()
    return list(set(e for e in keywords if e in t))


def score_resume(text: str) -> int:
    score  = extract_experience(text) * 5
    score += len(extract_skills(text)) * 8
    if extract_education(text):
        score += 10
    for word in ["project","internship","certification","award"]:
        if word in text.lower():
            score += 5
    return score


def process_all_resumes() -> list:
    if not os.path.exists(RESUME_FOLDER):
        return []
    results = []
    for f in os.listdir(RESUME_FOLDER):
        if f.lower().endswith((".png", ".jpg", ".jpeg")):
            path = os.path.join(RESUME_FOLDER, f)
            try:
                text = extract_text(path)
                results.append({
                    "file":       f,
                    "name":       extract_name(text),
                    "email":      extract_email(text),
                    "experience": extract_experience(text),
                    "skills":     extract_skills(text),
                    "education":  extract_education(text),
                    "score":      score_resume(text),
                    "_text":      text[:3000],
                })
            except Exception as e:
                results.append({"file": f, "name": f, "email": "—",
                                 "experience": 0, "skills": [], "education": [],
                                 "score": 0, "_text": "", "error": str(e)})

    # ── Deduplicate by email (or name fallback) — keep highest score ──
    seen: dict = {}
    for r in sorted(results, key=lambda x: x["score"], reverse=True):
        key = r["email"] if r["email"] not in ("Not Found", "—") else r["name"].lower().strip()
        if key not in seen:
            seen[key] = r
    return sorted(seen.values(), key=lambda x: x["score"], reverse=True)


def refresh_cache():
    """Run OCR scan and update the in-memory cache. Thread-safe."""
    with _cache_lock:
        _cache["scanning"] = True
        _cache["scan_error"] = ""
    try:
        ranked = process_all_resumes()
        context = build_context(ranked)
        with _cache_lock:
            _cache["ranked"]  = ranked
            _cache["context"] = context
    except Exception as e:
        with _cache_lock:
            _cache["scan_error"] = str(e)
    finally:
        with _cache_lock:
            _cache["scanning"] = False


def build_context(ranked: list) -> str:
    """Compact structured summary — fast for Llama 3."""
    lines = ["Resume screening results:\n"]
    for i, r in enumerate(ranked, 1):
        skills_str = ", ".join(r["skills"][:8]) or "none"
        edu_str    = ", ".join(r["education"][:3]) or "not specified"
        lines.append(
            f"{i}. {r['name']} | Score: {r['score']} | Exp: {r['experience']} yrs"
            f" | Email: {r['email']} | Skills: {skills_str} | Education: {edu_str}"
        )
    return "\n".join(lines)


# ─────────────────────────────────────────────
# RULE-BASED AI ENGINE (instant, no Ollama)
# ─────────────────────────────────────────────

def smart_answer(query: str, ranked: list) -> str:
    """Answer resume questions instantly from structured data."""
    if not ranked:
        return "No resumes scanned yet. Click 'Scan Resumes' in the sidebar."

    # ── Split compound questions on "and", "also", "plus", "," ───────────────
    parts = re.split(r'\s+and\s+|\s+also\s+|\s+plus\s+|,\s*', query.strip(), flags=re.IGNORECASE)
    parts = [p.strip() for p in parts if p.strip()]
    if len(parts) > 1:
        answers = []
        for p in parts:
            ans = _single_answer(p, ranked)
            answers.append(f"**Q: {p}**\n{ans}")
        return "\n\n---\n\n".join(answers)

    return _single_answer(query, ranked)


def _single_answer(query: str, ranked: list) -> str:
    """Answer a single question from resume data."""
    q = query.lower().strip().rstrip("?")

    def fmt(r, rank=None):
        prefix = f"#{rank}. " if rank else ""
        skills = ", ".join(r["skills"][:6]) or "none found"
        return (f"{prefix}**{r['name']}**\n"
                f"Score: {r['score']} | Exp: {r['experience']} yrs | {r['email']}\n"
                f"Skills: {skills}")

    all_known = sorted(set(s for r in ranked for s in r["skills"]))

    # ── PRIORITY 1: Experience questions ──────────────────────────────────────
    if re.search(r"least.{0,20}exp|fewest.{0,20}exp|minimum.{0,20}exp|lowest.{0,20}exp", q):
        bot = min(ranked, key=lambda r: r["experience"])
        return f"Candidate with the least experience:\n\n{fmt(bot)}"

    if re.search(r"most.{0,20}exp|maximum.{0,20}exp|most experienced", q):
        top = max(ranked, key=lambda r: r["experience"])
        return f"Most experienced candidate:\n\n{fmt(top)}"

    # ── PRIORITY 2: Score questions ────────────────────────────────────────────
    if re.search(r"least.{0,20}score|lowest.{0,20}score|worst.{0,20}score|minimum.{0,20}score", q):
        bot = min(ranked, key=lambda r: r["score"])
        return f"Candidate with the lowest score:\n\n{fmt(bot, len(ranked))}"

    if re.search(r"(?:most|highest|best|maximum).{0,20}score", q):
        top = max(ranked, key=lambda r: r["score"])
        return f"Highest-scoring candidate:\n\n{fmt(top, 1)}"

    # ── PRIORITY 3: General worst/bottom ──────────────────────────────────────
    if any(w in q for w in ["worst", "lowest", "bottom", "weakest"]):
        return f"Lowest-scoring candidate:\n\n{fmt(ranked[-1], len(ranked))}"

    # ── 1. Skill query ────────────────────────────────────────────────────────
    skip_words = ["least", "most", "best", "worst", "highest", "lowest",
                  "minimum", "maximum", "experience", "score", "qualification"]
    skill_re = re.compile(
        r"(?:who\s+(?:know[s]?|use[s]?|can)|skilled\s+in|experience\s+in|know[s]?\s+)\s*(.+)$"
    )
    m = skill_re.search(q)
    if not m:
        has_m = re.search(r"who\s+has\s+(.+)$", q)
        if has_m:
            candidate = has_m.group(1).strip()
            if (not any(sw in candidate for sw in skip_words)
                    and any(candidate in s or s in candidate for s in all_known)):
                m = has_m
    # Also match bare skill word/phrase if it directly matches a known skill
    if not m:
        for s in all_known:
            if s in q and not any(sw in q for sw in skip_words):
                # Treat the whole query as a skill lookup
                hits = [r for r in ranked if s in r["skills"]]
                if hits:
                    out = [f"Candidates with **{s}** ({len(hits)} found):\n"]
                    for i, r in enumerate(hits, 1):
                        out.append(fmt(r, i))
                    return "\n\n".join(out)
    if m:
        sp = m.group(1).strip()
        if not any(sw in sp for sw in skip_words):
            found = [s for s in all_known if sp in s or s in sp]
            target = found[0] if found else sp
            hits = [r for r in ranked if target in r["skills"] or any(sp in s for s in r["skills"])]
            if hits:
                out = [f"Candidates with **{target}** ({len(hits)} found):\n"]
                for i, r in enumerate(hits, 1):
                    out.append(fmt(r, i))
                return "\n\n".join(out)
            return f"No candidates found with **'{sp}'**.\n\nKnown skills: {', '.join(all_known[:10])}."


    # ── 2. Best for role ───────────────────────────────────────────────────────
    ROLES = {
        "manager":   ["leadership", "project management", "budgeting", "agile", "communication"],
        "developer": ["python", "java", "javascript", "react", "sql", "git"],
        "data":      ["python", "machine learning", "sql", "data visualization"],
        "marketing": ["digital marketing", "seo", "content creation", "social media management"],
        "finance":   ["financial modeling", "excel", "forecasting", "financial reporting"],
        "security":  ["cybersecurity", "network security", "ethical hacking"],
        "sales":     ["negotiation", "salesforce", "crm", "sales planning"],
    }
    if any(w in q for w in ["best", "top", "recommend", "strongest", "suitable", "fit"]):
        for role, rskills in ROLES.items():
            if role in q:
                ordered = sorted(ranked,
                    key=lambda r: (sum(1 for s in rskills if s in r["skills"]), r["score"]),
                    reverse=True)
                lines = [f"Best for **{role}** role:\n\n{fmt(ordered[0], 1)}"]
                for i, r in enumerate(ordered[1:3], 2):
                    lines.append(fmt(r, i))
                return "\n\n".join(lines)
        return f"Top candidate overall:\n\n{fmt(ranked[0], 1)}\n\nLeads all {len(ranked)} candidates."

    # ── 3. List all ────────────────────────────────────────────────────────────
    if any(w in q for w in ["list", "all", "everyone", "show", "rank"]):
        lines = [f"All {len(ranked)} candidates:\n"]
        for i, r in enumerate(ranked, 1):
            lines.append(f"{i}. **{r['name']}** - Score: {r['score']}, {r['experience']} yrs")
        return "\n".join(lines)

    # ── 4. Summary ─────────────────────────────────────────────────────────────
    if any(w in q for w in ["summary", "overview", "how many", "count", "total", "stats"]):
        avg_s = sum(r["score"] for r in ranked) // len(ranked)
        avg_e = sum(r["experience"] for r in ranked) // len(ranked)
        top3  = ", ".join(r["name"] for r in ranked[:3])
        return (f"**Pool Summary**\n\n"
                f"- Candidates: **{len(ranked)}**\n"
                f"- Avg score: **{avg_s}** | Avg exp: **{avg_e} yrs**\n"
                f"- Top 3: {top3}\n"
                f"- Unique skills: **{len(all_known)}**")

    # ── 5. Default: top 5 ──────────────────────────────────────────────────────
    lines = [f"Top candidates for '{query}':\n"]
    for i, r in enumerate(ranked[:5], 1):
        lines.append(fmt(r, i))
    lines.append('\nTry: "who knows python?" · "best for manager?" · "who has least experience?" · "summary"')
    return "\n\n".join(lines)


@app.route("/")
def index():
    return render_template("index.html")


# ─────────────────────────────────────────────
# ROUTES — API
# ─────────────────────────────────────────────

@app.route("/api/scan", methods=["POST"])
def api_scan():
    """(Re-)scan the resumes folder and return ranked list."""
    refresh_cache()
    with _cache_lock:
        ranked = _cache["ranked"]
    safe = [{k: v for k, v in r.items() if k != "_text"} for r in ranked]
    return jsonify({"ok": True, "count": len(safe), "ranked": safe})


@app.route("/api/resumes", methods=["GET"])
def api_resumes():
    """Return cached ranked list (or trigger first scan if empty)."""
    with _cache_lock:
        ranked = _cache["ranked"]
    if not ranked:
        refresh_cache()
        with _cache_lock:
            ranked = _cache["ranked"]
    safe = [{k: v for k, v in r.items() if k != "_text"} for r in ranked]
    return jsonify({"ok": True, "count": len(safe), "ranked": safe})


@app.route("/api/upload", methods=["POST"])
def api_upload():
    """Upload resume images, then trigger a background OCR scan."""
    if "files" not in request.files:
        return jsonify({"ok": False, "error": "No files part"}), 400
    files   = request.files.getlist("files")
    saved   = []
    skipped = []
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    for f in files:
        if f and f.filename and allowed_file(f.filename):
            name = secure_filename(f.filename)
            f.save(os.path.join(UPLOAD_FOLDER, name))
            saved.append(name)
        else:
            if f.filename:
                skipped.append(f.filename)
    if not saved:
        return jsonify({"ok": False, "error": "No valid image files uploaded", "skipped": skipped}), 400
    # Kick off OCR in background — return immediately
    t = threading.Thread(target=refresh_cache, daemon=True)
    t.start()
    return jsonify({"ok": True, "saved": saved, "skipped": skipped, "scanning": True})


@app.route("/api/scan_status", methods=["GET"])
def api_scan_status():
    """Poll this to check if a background scan is still running."""
    with _cache_lock:
        scanning  = _cache["scanning"]
        scan_err  = _cache["scan_error"]
        count     = len(_cache["ranked"])
    return jsonify({"scanning": scanning, "count": count, "error": scan_err})


@app.route("/api/filter", methods=["GET"])
def api_filter():
    """Filter candidates by skill query param."""
    skill = request.args.get("skill", "").strip().lower()
    if not skill:
        return jsonify({"ok": False, "error": "skill param required"}), 400
    with _cache_lock:
        ranked = _cache["ranked"]
    if not ranked:
        refresh_cache()
        with _cache_lock:
            ranked = _cache["ranked"]
    matched = [
        {k: v for k, v in r.items() if k != "_text"}
        for r in ranked if skill in r["skills"]
    ]
    return jsonify({"ok": True, "skill": skill, "count": len(matched), "results": matched})


@app.route("/api/ollama_status", methods=["GET"])
def api_ollama_status():
    """Quick health-check — is Ollama reachable?"""
    try:
        import httpx
        r = httpx.get("http://localhost:11434/api/tags", timeout=3)
        return jsonify({"ok": True, "models": r.json()})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 503


@app.route("/api/ask_stream", methods=["POST"])
def api_ask_stream():
    """
    Streaming SSE — answers instantly using the rule-based engine.
    Streams character-by-character for a natural typing effect.
    """
    from flask import Response, stream_with_context
    import time

    data  = request.get_json(silent=True) or {}
    query = data.get("query", "").strip()
    if not query:
        return jsonify({"ok": False, "error": "query field required"}), 400

    with _cache_lock:
        ranked = list(_cache["ranked"])

    # Generate answer instantly
    answer = smart_answer(query, ranked)

    def generate():
        # Stream character-by-character for typing effect
        chunk = ""
        for char in answer:
            chunk += char
            # Flush every 4 chars for smooth streaming
            if len(chunk) >= 4 or char in (" ", "\n", ".", ",", "!"):
                yield f"data: {json.dumps({'token': chunk})}\n\n"
                chunk = ""
                time.sleep(0.008)   # ~125 chars/sec — readable but fast
        if chunk:
            yield f"data: {json.dumps({'token': chunk})}\n\n"
        yield "data: [DONE]\n\n"

    return Response(
        stream_with_context(generate()),
        content_type="text/event-stream",
        headers={
            "Cache-Control":     "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ─────────────────────────────────────────────
if __name__ == "__main__":
    os.makedirs(RESUME_FOLDER, exist_ok=True)
    print("Resume Screening UI  ->  http://localhost:5000")
    app.run(debug=True, port=5000)

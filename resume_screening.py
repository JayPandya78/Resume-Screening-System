import os
import re
import cv2
import numpy as np
import pytesseract
from PIL import Image
from langchain_ollama import OllamaLLM

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TESSERACT_CMD = os.environ.get("TESSERACT_CMD")
if TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

RESUME_FOLDER = os.environ.get("RESUME_FOLDER", os.path.join(BASE_DIR, "resumes"))

SKILLS_DB = [
    "python", "machine learning", "sql", "tensorflow", "deep learning", "nlp", "data visualization",
    "java", "javascript", "spring boot", "react", "node.js", "rest apis", "mongodb", "html", "css",
    "git", "aws", "kotlin",
    "project management", "risk management", "agile", "scrum", "waterfall",
    "stakeholder communication", "leadership", "process improvement", "process optimization",
    "budgeting", "scheduling",
    "sales planning", "sales forecasting", "strategic planning", "market analysis",
    "revenue growth", "team leadership",
    "financial modeling", "forecasting", "financial reporting", "excel", "vba",
    "digital marketing", "seo", "sem", "email marketing", "content creation", "social media management",
    "crm", "salesforce", "hubspot", "negotiation", "contract negotiation", "communication",
    "lean six sigma", "inventory management", "data analysis", "cost reduction",
    "ethical hacking", "network security", "cryptography", "penetration testing",
    "kali linux", "cybersecurity",
]


# ─────────────────────────────────────────────
# IMAGE PREPROCESSING
# ─────────────────────────────────────────────
def clean_resume_image(image_path: str) -> np.ndarray:
    """Grayscale + denoise + threshold for better OCR accuracy."""
    img = cv2.imread(image_path)
    img = cv2.resize(img, (1200, int(img.shape[0] * 1200 / img.shape[1])))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    thresh = cv2.adaptiveThreshold(
        blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
    )
    return thresh


# ─────────────────────────────────────────────
# OCR
# ─────────────────────────────────────────────
def extract_text(image_path: str) -> str:
    """Run Tesseract OCR on a resume image and return raw text."""
    img = Image.open(image_path)
    return pytesseract.image_to_string(img)


# ─────────────────────────────────────────────
# EXTRACTORS
# ─────────────────────────────────────────────
def extract_name(text: str) -> str:
    """Heuristic: first short all-caps or title-case line near the top."""
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for line in lines[:6]:
        words = line.split()
        if 2 <= len(words) <= 4 and all(w[0].isupper() for w in words if w):
            return line
    return "Unknown Candidate"


def extract_email(text: str) -> str:
    match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    return match.group(0) if match else "Not Found"


def extract_experience(text: str) -> int:
    patterns = [
        r"(\d+)\+?\s*years",
        r"(\d+)\s*yrs",
        r"(\d+)\s*year",
        r"experience.*?(\d+)\s*years",
    ]
    for pattern in patterns:
        match = re.search(pattern, text.lower())
        if match:
            return int(match.group(1))
    return 0


def extract_skills(text: str) -> list:
    text_lower = text.lower()
    return sorted(set(skill for skill in SKILLS_DB if skill in text_lower))


def extract_education(text: str) -> list:
    keywords = ["b.tech", "b.e", "m.tech", "mba", "phd",
                 "computer science", "engineering", "bachelor", "master", "degree"]
    text_lower = text.lower()
    return list(set(edu for edu in keywords if edu in text_lower))


# ─────────────────────────────────────────────
# SCORING
# ─────────────────────────────────────────────
def score_resume(text: str) -> int:
    score = 0
    score += extract_experience(text) * 5          # 5 pts per year
    score += len(extract_skills(text)) * 8         # 8 pts per skill
    if extract_education(text):
        score += 10                                # education bonus
    bonus_words = ["project", "internship", "certification", "award"]
    for word in bonus_words:
        if word in text.lower():
            score += 5
    return score


# ─────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────
def process_all_resumes(folder: str) -> list:
    results = []
    files = [
        os.path.join(folder, f) for f in os.listdir(folder)
        if f.lower().endswith((".png", ".jpg", ".jpeg"))
    ]
    for path in files:
        text = extract_text(path)
        results.append({
            "File": os.path.basename(path),
            "Name": extract_name(text),
            "Email": extract_email(text),
            "Experience": extract_experience(text),
            "Skills": extract_skills(text),
            "Education": extract_education(text),
            "Score": score_resume(text),
            "_text": text,          # kept for AI context, not printed
        })
    return sorted(results, key=lambda x: x["Score"], reverse=True)


def print_rankings(ranked: list):
    print("\n🏆 FINAL RANKING — BEST TO WORST\n")
    for i, res in enumerate(ranked, start=1):
        print(f"Rank {i:>2}: {res['Name']:<25} | Score: {res['Score']:<4} | Experience: {res['Experience']} yrs")


def filter_by_skill(ranked: list, skill: str):
    skill = skill.lower()
    print(f"\n🎯 CANDIDATES WITH SKILL: '{skill}'\n")
    found = False
    for res in ranked:
        if skill in res["Skills"]:
            print(f"  {res['Name']}  =>  {res['Skills']}")
            found = True
    if not found:
        print("  No candidates found with that skill.")


# ─────────────────────────────────────────────
# AI Q&A (requires Ollama + llama3 running)
# ─────────────────────────────────────────────
def build_context(ranked: list) -> str:
    context = ""
    for res in ranked:
        context += f"\nCandidate: {res['Name']}\nResume:\n{res['_text'][:2000]}\n\n"
    return context


def run_ai_assistant(context: str):
    print("\n🤖 AI Resume Assistant Ready! (type 'exit' to stop)\n")
    llm = OllamaLLM(model="llama3")
    while True:
        query = input("Ask AI: ").strip()
        if query.lower() == "exit":
            break
        response = llm.invoke(context + "\n" + query)
        print(f"\n🔥 Answer:\n {response}\n")


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("📂 Scanning resumes in:", RESUME_FOLDER)
    ranked = process_all_resumes(RESUME_FOLDER)

    print_rankings(ranked)

    # Example skill filter — change as needed
    filter_by_skill(ranked, "process optimization")

    # Build AI context and start chat
    context = build_context(ranked)
    run_ai_assistant(context)

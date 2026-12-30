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

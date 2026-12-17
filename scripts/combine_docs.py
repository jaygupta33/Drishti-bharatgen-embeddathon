"""Combine the project documentation into one file: DRISHTI.md (repository root).

Part 1 is the complete guide; Part 2 the current status, issues and to-do (from PROJECT_SUMMARY.md); Part 3 how to run
it (from README.md); the appendices are the detailed documents, copied verbatim with their headings nested and their
relative links rewritten to work from the repository root. Regenerate after editing any source document:
  python scripts/combine_docs.py
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
APPENDICES = [
    ("docs/organizer_questions.md", "Questions for the organizers and the pre-start disclosure"),
    ("docs/param2_capability_evaluation.md", "Param 2 capability evaluation (all experiments)"),
    ("evaluation/README.md", "Evaluation method and results"),
    ("docs/model_calls.md", "Every model call"),
    ("docs/limitations.md", "Limitations, decisions and trade-offs"),
    ("docs/licenses.md", "Data and software licences"),
    ("docs/data_sources.md", "Data sources"),
    ("docs/offline_mode.md", "Offline mode and API expiry"),
    ("docs/architecture.md", "Architecture diagram"),
    ("docs/demo_examples_mumbai.md", "Mumbai showcase examples (real API outputs)"),
]


def demote(md: str, by: int) -> str:
    """Add `by` levels to every heading outside fenced code blocks."""
    out, fence = [], False
    for line in md.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and re.match(r"^#{1,6} ", line):
            hashes = len(line) - len(line.lstrip("#"))
            line = "#" * min(6, hashes + by) + line[hashes:]
        out.append(line)
    return "\n".join(out)


def relink(md: str, src_dir: str) -> str:
    """Rewrite relative markdown links so they resolve from the repository root."""
    def fix(m):
        text, target = m.group(1), m.group(2)
        if re.match(r"^(https?:|mailto:|#)", target):
            return m.group(0)
        p = (Path(src_dir) / target).as_posix() if src_dir else target
        parts = []
        for seg in p.split("/"):
            if seg == "..":
                parts.pop() if parts else None
            elif seg not in ("", "."):
                parts.append(seg)
        return f"[{text}]({'/'.join(parts)})"
    return re.sub(r"\[([^\]]*)\]\(([^)\s]+)\)", fix, md)


def section(md: str, start: str, end: str | None) -> str:
    a = md.index(start)
    b = md.index(end, a) if end else len(md)
    return md[a:b].rstrip()


def main():
    now = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %H:%M IST")
    guide = (ROOT / "docs/DRISHTI_COMPLETE_GUIDE.md").read_text()
    guide = relink(guide.split("\n", 1)[1], "docs")           # drop its title line
    summary = (ROOT / "PROJECT_SUMMARY.md").read_text()
    status = relink(section(summary, "## 2. Current status", None), "")
    readme = (ROOT / "README.md").read_text()
    run = relink(section(readme, "## Run it", "## Data and licenses"), "")

    out = [f"# Drishti (दृष्टि): everything in one file",
           "",
           f"*Generated {now} by `scripts/combine_docs.py` from the project documents. Part 1 is the complete guide;",
           "Part 2 is the current status and to-do list; Part 3 is how to run it; the appendices are the detailed documents",
           "copied verbatim. Drishti was called **Pata** until 17 Dec 2026, so older documents in the appendices use that name.*",
           "",
           "**Contents:** [Part 1: Complete guide](#part-1-complete-guide) · [Part 2: Status, issues and to-do](#part-2-status-issues-and-to-do) · "
           "[Part 3: Run it](#part-3-run-it) · Appendices: "
           + " · ".join(f"[{chr(65 + i)}. {t}](#appendix-{chr(97 + i)}-{re.sub(r'[^a-z0-9 -]', '', t.lower()).replace(' ', '-')})"
                        for i, (_, t) in enumerate(APPENDICES)),
           "",
           "---",
           "",
           "# Part 1: Complete guide",
           "",
           demote(guide, 0).replace("## Contents", "## Contents of Part 1", 1),
           "",
           "---",
           "",
           "# Part 2: Status, issues and to-do",
           "",
           "*From `PROJECT_SUMMARY.md`.*",
           "",
           demote(status, 0),
           "",
           "---",
           "",
           "# Part 3: Run it",
           "",
           "*From `README.md`.*",
           "",
           run,
           ""]
    for i, (path, title) in enumerate(APPENDICES):
        md = (ROOT / path).read_text()
        md = relink(md, str(Path(path).parent) if "/" in path else "")
        md = md.split("\n", 1)[1] if md.startswith("# ") else md       # the appendix heading replaces the title
        out += ["---", "", f"# Appendix {chr(65 + i)}: {title}", "", f"*Verbatim from `{path}`.*", "", demote(md.strip(), 1), ""]
    (ROOT / "DRISHTI.md").write_text("\n".join(out).rstrip() + "\n")
    print("wrote DRISHTI.md", sum(1 for _ in (ROOT / "DRISHTI.md").open()), "lines")


if __name__ == "__main__":
    main()

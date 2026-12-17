"""Regression tests enforcing verified citations and honest synthetic-vs-human labeling."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

ROOT_DIR = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".tmp", "__pycache__", "node_modules", ".private", ".research"}
SELF_PATH = Path(__file__).resolve()
REFERENCES_DOC = (ROOT_DIR / "docs" / "references-ko.md").resolve()

# Patterns prohibited anywhere in tracked docs/code/HTML
GLOBAL_PROHIBITED = {
    "affonso_plural_author": re.compile(r"Affonso\s+(?:et\s+al\.?|등)"),
    "ilagan_first_order": re.compile(r"Ilagan\s*(?:&|and|외)\s*Falk"),
    "trackd_synthetic_as_human": re.compile(
        r"60명\s*(?:비협조\s*)?인간\s*(?:기준선|코호트|풀)|인간\s*60명\s*(?:오탐률|기준선|코호트|풀)"
    ),
    "journal_submission_framing": re.compile(
        r"이중맹검|투고\s*(?:예정|목표|목적|일정)|with\s+Prompt\s+Injection"
    ),
    "affonso_mixed_range_without_illusion_note": re.compile(
        r"Affonso\s*2026[^)\n]*50~99%"
    ),
}

# Unverified references intentionally excluded outside docs/references-ko.md
EXCLUDED_UNVERIFIED = {
    "zhang_conrad_2014": re.compile(r"Zhang\s*(?:&|and)\s*Conrad"),
    "aust_2013": re.compile(r"\bAust\s*(?:et\s+al\.?|외)\s*\(?2013"),
    "leiner_2013": re.compile(r"\bLeiner\s*\(?2013"),
    "case_2020do16062": re.compile(r"2020도16062"),
}


def _iter_tracked_text_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT_DIR.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.resolve() == SELF_PATH:
            continue
        if path.suffix.lower() not in {".md", ".py", ".html", ".cjs", ".js"}:
            continue
        files.append(path)
    return sorted(files)


class CitationAndLabelIntegrityTests(unittest.TestCase):
    def test_global_citation_and_synthetic_label_rules(self) -> None:
        violations: list[str] = []
        for path in _iter_tracked_text_files():
            text = path.read_text(encoding="utf-8", errors="ignore")
            rel = path.relative_to(ROOT_DIR).as_posix()
            # In docs/references-ko.md, lines from "## 확인하지 못해 뺀 것" onward document
            # excluded items and prior mistakes to fix elsewhere in the repo.
            if path.resolve() == REFERENCES_DOC:
                marker = "## 확인하지 못해 뺀 것"
                scan_text = text.split(marker, 1)[0]
                is_ref_main = True
            else:
                scan_text = text
                is_ref_main = False

            for name, pattern in GLOBAL_PROHIBITED.items():
                for match in pattern.finditer(scan_text):
                    violations.append(f"{rel} [{name}]: {match.group(0)!r}")
            if not is_ref_main:
                for name, pattern in EXCLUDED_UNVERIFIED.items():
                    for match in pattern.finditer(scan_text):
                        violations.append(f"{rel} [{name}]: {match.group(0)!r}")
        self.assertEqual(violations, [], f"Citation/label violations found: {violations}")

    def test_references_doc_has_103_verified_entries_and_is_linked(self) -> None:
        ref_text = REFERENCES_DOC.read_text(encoding="utf-8")
        # Count bulleted bibliographic references in sections 1..18 (lines starting with '- ' inside numbered sections)
        entries = re.findall(r"^- .+ \[확인:", ref_text, flags=re.M)
        self.assertEqual(len(entries), 103)
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        roadmap = (ROOT_DIR / "docs" / "research-roadmap-ko.md").read_text(encoding="utf-8")
        self.assertIn("docs/references-ko.md", readme)
        self.assertIn("references-ko.md", roadmap)


if __name__ == "__main__":
    unittest.main()

"""Generic repository hygiene & zero-PII/secret/local-path audit tests."""

from __future__ import annotations

from pathlib import Path
import re
import unittest
import zipfile

ROOT_DIR = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".tmp", "__pycache__", "node_modules"}
SELF_PATH = Path(__file__).resolve()

PATTERNS = {
    "user_home_path": re.compile(r"[A-Za-z]:\\Use" + r"rs\\|/Use" + r"rs/|/ho" + r"me/", re.I),
    "runtime_cache_path": re.compile(r"codex" + r"-runtimes", re.I),
    "internal_host_email": re.compile(r"[A-Za-z0-9._%+-]+@(?:local" + r"host|[A-Za-z0-9.-]+\.inva" + r"lid)\b", re.I),
    "private_or_overlay_ip": re.compile(
        r"\b(?:100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])|192\.168|10\.(?:25[0-5]|2[0-4]\d|[1-9]?\d))\."
        r"(?:25[0-5]|2[0-4]\d|[1-9]?\d)\.(?:25[0-5]|2[0-4]\d|[1-9]?\d)\b"
    ),
    "kr_phone": re.compile(r"\b01[016789][-\s]\d{3,4}[-\s]\d{4}\b"),
    "api_token": re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{15,})\b"),
}

ALLOWED_EMAIL_SUFFIXES = ("@users.noreply.github.com",)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def _iter_tracked_like_files() -> list[Path]:
    files: list[Path] = []
    for p in ROOT_DIR.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file():
            files.append(p)
    return sorted(files)


class PrivacyAuditTests(unittest.TestCase):
    def test_no_paths_ips_tokens_or_personal_emails_in_text_files(self) -> None:
        violations: list[str] = []
        for p in _iter_tracked_like_files():
            if p.resolve() == SELF_PATH or p.suffix.lower() in (".png", ".pdf", ".xlsx", ".zip", ".gguf"):
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            cleaned = re.sub(r"data:image/png;base64,[A-Za-z0-9+/=]+", "BASE64_IMG", txt)
            cleaned = re.sub(r"\bSG[12]\.[0-9A-Za-z.]+\b", "SG_TOK", cleaned)
            rel = p.relative_to(ROOT_DIR).as_posix()
            for name, rx in PATTERNS.items():
                m = rx.search(cleaned)
                if m:
                    violations.append(f"{rel} [{name}]: {m.group(0)!r}")
            for em in EMAIL_RE.findall(cleaned):
                if not em.lower().endswith(ALLOWED_EMAIL_SUFFIXES):
                    violations.append(f"{rel} [email]: {em!r}")
        self.assertEqual(violations, [], f"Privacy/path violations found: {violations}")

    def test_xlsx_docprops_have_empty_creator(self) -> None:
        for p in _iter_tracked_like_files():
            if p.suffix.lower() != ".xlsx":
                continue
            with zipfile.ZipFile(p) as z:
                if "docProps/core.xml" in z.namelist():
                    core = z.read("docProps/core.xml").decode("utf-8", errors="replace")
                    self.assertNotRegex(core, r"<dc:creator>[^<]+</dc:creator>", f"Non-empty dc:creator in {p}")
                    self.assertNotRegex(core, r"<cp:lastModifiedBy>[^<]+</cp:lastModifiedBy>", f"Non-empty lastModifiedBy in {p}")

    def test_license_terms_and_no_mit_leak(self) -> None:
        license_text = (ROOT_DIR / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("No Commercial", license_text)
        self.assertIn("Public-Sector Direct Official Use", license_text)
        self.assertIn("대한민국 공공기관 직접 공무 이용 특례", license_text)
        self.assertIn("CC BY-NC-ND 4.0", license_text)
        self.assertNotIn("MIT" + " License", license_text)
        forbidden = (
            re.compile(r"\bMIT" + r"\s+License\b", re.I),
            re.compile(r"MIT" + r"\s*라이선스"),
            re.compile(r"\bCC\s+BY\s+4\.0\b"),
        )
        violations: list[str] = []
        for p in _iter_tracked_like_files():
            if p.resolve() == SELF_PATH or p.suffix.lower() in (".png", ".pdf", ".xlsx", ".zip", ".gguf"):
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            rel = p.relative_to(ROOT_DIR).as_posix()
            for rx in forbidden:
                m = rx.search(txt)
                if m:
                    violations.append(f"{rel}: {m.group(0)!r}")
        self.assertEqual(violations, [], f"Legacy permissive license wording found: {violations}")


if __name__ == "__main__":
    unittest.main()

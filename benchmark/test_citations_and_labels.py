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
    "stale_current_iphone_n13": re.compile(r"n\s*=\s*13\s*\(\s*현재\s*아이폰"),
    "mixed_initial_iphone_15": re.compile(r"초기\s*실측\s*15\s*(?:명|건)"),
    "stale_zero_human_cohort_claim": re.compile(
        r"현재\s*인간\s*코호트는\s*시뮬레이션|인간\s*대조가\s*합성인\s*현재\s*상태"
    ),
    "pseudoreplicated_25_as_people": re.compile(
        r"(?:누적|실인간|실표본|인간\s*응답)\s*(?:실표본\s*)?`?(?:25|26|30)\s*명`?|\b(?:21|25|26|30)\s+unique\s+respondents\b",
        re.IGNORECASE,
    ),
    "synthetic_google_forms_34_as_real_students": re.compile(
        r"google_forms_sample_export\.csv`?\s*재학생\s*`?n\s*=\s*34"
    ),
    "synthetic_habitual_as_real_respondents": re.compile(
        r"자연\s*선호\s*응답자\s*\(\s*`?habitual60"
    ),
    "trackb_b2_sim_as_real_human_reaction": re.compile(
        r"모의실험에서[^\n]*반면\s*사람은[^\n]*반응했습니다"
    ),
    "stale_cohort_collection_paused_claim": re.compile(
        r"(?:추가\s*)?(?:모집|수집)\s*보류|(?:실인간|인간|코호트|표본|응답)\s*추가\s*확보[^\n]{0,8}?보류"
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

    def test_collection_paused_wording_prohibited_without_false_positives(self) -> None:
        paused_rx = GLOBAL_PROHIBITED["stale_cohort_collection_paused_claim"]
        for bad in (
            "R4 추가 모집 보류 상태",
            "모집 보류",
            "수집 보류",
            "추가 수집 보류",
            "실인간 추가 확보는 보류",
        ):
            self.assertRegex(bad, paused_rx)
        for allowed in (
            "SG2.1 정식 승격을 보류합니다",
            "오탐률 확정 보류",
            "30건+까지 자동 면제 보류",
            "지급 일시 보류(Hold)",
            "기억나지 않아 판단을 보류합니다",
        ):
            self.assertNotRegex(allowed, paused_rx)

    def test_cohort_timestamps_use_coarse_resolution(self) -> None:
        # Owner decision 2026-12-18 (COH-R30b): public cohort baselines say "12/18 밤 기준" /
        # "2026-12-18 evening" instead of minute-level KST times (avoids exposing submit times).
        minute_rx = re.compile(r"(?:12/18|2026-12-18)[^\n]{0,20}?\d{1,2}:\d{2}")
        cohort_ctx_rx = re.compile(
            r"R2[6-9]|R30|n(?:_indep)?\s*=\s*(?:2[6-9]|30)|누적|코호트|cohort|격리|실인간|real-human",
            re.IGNORECASE,
        )
        self.assertRegex("`2026-12-18 00:00 KST` 기준 누적 30건", minute_rx)
        self.assertRegex("12/18 00:00 KST 격리 5건", minute_rx)
        self.assertNotRegex("`12/18 밤 기준` 누적 30건", minute_rx)

        paths = _iter_tracked_text_files() + sorted((ROOT_DIR / "detector").glob("*.csv"))
        violations: list[str] = []
        for path in paths:
            rel = path.relative_to(ROOT_DIR).as_posix()
            for idx, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if minute_rx.search(line) and cohort_ctx_rx.search(line):
                    violations.append(f"{rel}:{idx}")
        self.assertEqual(violations, [], f"Minute-level cohort timestamps found (use '12/18 밤 기준'): {violations}")

    def test_references_doc_has_131_verified_entries_and_is_linked(self) -> None:
        ref_text = REFERENCES_DOC.read_text(encoding="utf-8")
        # Count bulleted bibliographic references in sections 1..18 (lines starting with '- ' inside numbered sections)
        entries = re.findall(r"^- .+ \[확인:", ref_text, flags=re.M)
        self.assertEqual(len(entries), 131)
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        roadmap = (ROOT_DIR / "docs" / "research-roadmap-ko.md").read_text(encoding="utf-8")
        synthesis = (ROOT_DIR / "docs" / "literature-insights-synthesis-ko.md").read_text(encoding="utf-8")
        exposure_doc = ROOT_DIR / "docs" / "public-survey-exposure-evidence-ko.md"
        self.assertIn("docs/references-ko.md", readme)
        self.assertIn("references-ko.md", roadmap)
        self.assertTrue(exposure_doc.exists())
        self.assertIn("public-survey-exposure-evidence-ko.md", synthesis)

    def test_small_sample_external_priors_and_aihub_exclusion_documented(self) -> None:
        ref_text = REFERENCES_DOC.read_text(encoding="utf-8")
        ss_text = (ROOT_DIR / "docs" / "small-sample-distribution-inference-ko.md").read_text(encoding="utf-8")
        required_tokens = (
            "10.2196/80094",
            "10.5281/zenodo.12528163",
            "10.1145/3338286.3340120",
            "10.1214/aoms/1177731788",
            "71560",
        )
        for tok in required_tokens:
            self.assertIn(tok, ref_text, f"{tok} missing from docs/references-ko.md")
            self.assertIn(tok, ss_text, f"{tok} missing from docs/small-sample-distribution-inference-ko.md")
        self.assertIn("하한 절단", ref_text)
        self.assertIn("하한 절단", ss_text)
        self.assertIn("Zero-PII", ref_text)

    def test_historical_cohort_counts_require_timestamp_or_conformal_context(self) -> None:
        stale_cohort_n_re = re.compile(
            r"(?:"
            r"(?:실인간|실제\s*사람|실측\s*인간|인간\s*(?:응답|표본|실측|코호트|기준선)|사람\s*(?:응답|표본|기준선)|누적\s*(?:표본|실측|실인간)?|코호트\s*표본)[^\n]{0,25}?(?<!\d)(?:19|21)\s*(?:건|명)|"
            r"(?<!\d)(?:19|21)\s*(?:건|명)\s*(?:의\s*)?(?:실인간|실제\s*사람|인간\s*(?:응답|표본|실측|코호트)|사람\s*(?:응답|표본))|"
            r"(?<![A-Za-z0-9_])n\s*=\s*(?:19|21)(?!\d)|"
            r"\b(?:0|1|18|19|20|21)/(?:19|21)(?!\d)|"
            r"^\|\s*`?(?:19|21)`?(?:\s*\([^|\n]{0,80}\))?\s*\|"
            r")",
            re.IGNORECASE,
        )
        stale_doc_n22_n25_re = re.compile(
            r"(?:"
            r"(?:실인간|실제\s*사람|실측\s*인간|인간\s*(?:응답|표본|실측|코호트|기준선)|사람\s*(?:응답|표본|기준선)|누적\s*(?:표본|실표본|실측|실인간)?|외부\s*독립(?:\s*표본)?)[^\n]{0,25}?(?<!\d)(?:22|25)\s*(?:건|명)|"
            r"(?<![A-Za-z0-9_])n(?:_indep)?\s*=\s*(?:22|25)(?!\d)|"
            r"\b(?:0|22|25)/(?:22|25)(?!\d)|"
            r"^\|\s*`?(?:22|25)`?(?:\s*\([^|\n]{0,80}\))?\s*\|"
            r")",
            re.IGNORECASE,
        )
        historical_or_conformal_qual_re = re.compile(
            r"12/16|12/17|2026-12-16|2026-12-17|1216|1217|"
            r"초기(?!\s*(?:음성|키보드))|\binitial\b|스냅샷|snapshot|historical|LOCKED_N25|real25|"
            r"주변부|marginal|1/\(n\+1\)|1/20|Beta\}?\(1,\s*(?:19|n)\)|컨포멀|conformal|교환가능성",
            re.IGNORECASE,
        )
        paren_span_re = re.compile(r"\([^()\n]{1,80}\)|\[[^\[\]\n]{1,80}\]")

        def _has_nearby_qualifier(line: str, match: re.Match[str]) -> bool:
            sub = re.search(r"19|21|22|25", match.group(0))
            ns = match.start() + (sub.start() if sub else 0)
            ne = match.start() + (sub.end() if sub else len(match.group(0)))

            # (1) Same innermost (...) or [...] group (<= 80 chars)
            for open_ch, close_ch in (("(", ")"), ("[", "]")):
                left = line.rfind(open_ch, 0, ns)
                if left != -1 and close_ch not in line[left:ns]:
                    right = line.find(close_ch, ne)
                    if right != -1 and open_ch not in line[ne:right] and (right - left) <= 80:
                        if historical_or_conformal_qual_re.search(line[left : right + 1]):
                            return True

            # (1b) Immediately trailing parenthetical explanation on a count/table cell, e.g. "| 21 (12/17 오전 스냅샷) |"
            trailing_paren = re.match(r"[\s`]*(\([^()\n]{1,80}\)|\[[^\[\]\n]{1,80}\])", line[ne:])
            if trailing_paren and historical_or_conformal_qual_re.search(trailing_paren.group(1)):
                return True

            # (2) Tight +-25-char local window around the 19/21 digits, bounded by '|' and ';',
            #     masking unrelated closed (...)/[...] groups unless immediately trailing the digits.
            chars = list(line)
            for pm in paren_span_re.finditer(line):
                ps, pe = pm.span()
                encloses = ps <= ns and ne <= pe
                immediately_trails = 0 <= (ps - ne) <= 3
                is_math_paren = ps > 0 and line[max(0, ps - 6) : ps].endswith(("Beta", "Beta}", "1/"))
                if not (encloses or immediately_trails or is_math_paren):
                    for idx in range(ps, pe):
                        chars[idx] = " "
            masked = "".join(chars)

            w_left = max(0, ns - 25)
            for sep in ("|", ";"):
                pos = masked.rfind(sep, w_left, ns)
                if pos != -1:
                    w_left = pos + 1
            w_right = min(len(masked), ne + 25)
            for sep in ("|", ";"):
                pos = masked.find(sep, ne, w_right)
                if pos != -1:
                    w_right = pos

            return bool(historical_or_conformal_qual_re.search(masked[w_left:w_right]))

        # Self-check positive/negative detection rules
        for bad_line in (
            "실제 사람 응답 19건",
            "실인간 누적 표본 n=21",
            "| 21 | 13.3% |",
            "12/16에 도구를 처음 배포했으며, 현재 실인간 누적 표본은 19건이다.",
            "초기 음성 1건을 포함해 현재 실인간 표본 21건을 확보했다.",
            "컨포멀 예측 문헌을 검토한 뒤 현재 실제 사람 응답 19건을 기준으로 삼았다.",
            "실인간 표본(12/16 초기 19건) 이후 현재 기준선은 n=21이다.",
            "| 12/16 초기 설계 | n=21 | 현재 누적 표본 |",
            "| 21 (현재 누적 표본) | 13.3% |",
        ):
            self.assertTrue(
                any(not _has_nearby_qualifier(bad_line, m) for m in stale_cohort_n_re.finditer(bad_line)),
                f"Expected unqualified/distant-qualifier failure for: {bad_line!r}",
            )
        for bad_doc_line in (
            "| 25 (설명만 있는 행) | 11.3% |",
            "현재 실인간 누적 표본은 25건이고 외부 독립 표본은 22건이다.",
        ):
            self.assertTrue(
                any(not _has_nearby_qualifier(bad_doc_line, m) for m in stale_doc_n22_n25_re.finditer(bad_doc_line)),
                f"Expected unqualified doc n=22/25 failure for: {bad_doc_line!r}",
            )
        for good_line in (
            "12/16 초기 인간 실측 19건",
            "12/17 오전 스냅샷 n=21",
            "| 21 (12/17 오전 누적 스냅샷) | 13.3% |",
            "주변부 n=19",
            "|`n=19` (12/16 초기 스냅샷)|`14.59%`|",
            "(12/16 n=19 + 12/17 2 independent Android -> cumulative n=21)",
            "\\text{Beta}(1, n)$을 따르므로, $n=19$에서 하위 극단값을 컷오프로 쓰면",
        ):
            matches = list(stale_cohort_n_re.finditer(good_line))
            self.assertTrue(matches, f"Expected count match in: {good_line!r}")
            self.assertTrue(
                all(_has_nearby_qualifier(good_line, m) for m in matches),
                f"Expected nearby-qualifier pass for: {good_line!r}",
            )
        for good_doc_line in (
            "| 25 (12/17 스냅샷 누적 전체) | 11.3% |",
            "12/17 스냅샷 누적 25건(12/17 외부 독립 22건)",
        ):
            matches = list(stale_doc_n22_n25_re.finditer(good_doc_line))
            self.assertTrue(matches, f"Expected doc count match in: {good_doc_line!r}")
            self.assertTrue(
                all(_has_nearby_qualifier(good_doc_line, m) for m in matches),
                f"Expected doc nearby-qualifier pass for: {good_doc_line!r}",
            )

        cohort_doc = (ROOT_DIR / "docs" / "cohort-early-findings-ko.md").resolve()
        r2_script = (ROOT_DIR / "mock-survey" / "analyze_r2_redteam.py").resolve()
        immutable_r2_csv_literal = '"adopted": "REJECTED (breaks real n=19 iPhone 240bp min & ctrl_ios FPR>0%)"'

        violations: list[str] = []
        for path in _iter_tracked_text_files():
            text = path.read_text(encoding="utf-8", errors="ignore")
            rel = path.relative_to(ROOT_DIR).as_posix()
            lines = text.splitlines()
            in_cohort_initial_section = path.resolve() == cohort_doc
            for idx, line in enumerate(lines, 1):
                if in_cohort_initial_section:
                    if line.startswith("## 한계"):
                        in_cohort_initial_section = False
                    else:
                        continue
                if path.resolve() == r2_script and immutable_r2_csv_literal in line:
                    continue
                for match in stale_cohort_n_re.finditer(line):
                    if not _has_nearby_qualifier(line, match):
                        violations.append(f"{rel}:{idx} [{match.group(0)}]: {line.strip()}")
                if path.suffix.lower() == ".md":
                    for match in stale_doc_n22_n25_re.finditer(line):
                        if not _has_nearby_qualifier(line, match):
                            violations.append(f"{rel}:{idx} [{match.group(0)}]: {line.strip()}")

        self.assertEqual(
            violations,
            [],
            f"Unqualified historical n=19/21 cohort count found (add date/snapshot/conformal qualifier): {violations}",
        )


if __name__ == "__main__":
    unittest.main()

"""Fetch closed municipal participatory-budget survey tallies from pb.lofin365.go.kr.

Excludes demographic/respondent-profile questions (gender, age, residence, occupation,
education, income) and retains policy/budget-priority multiple-choice tallies.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

OUT_CSV = Path(__file__).resolve().parent / "closed_public_surveys.csv"
USER_AGENT = "SurveyGuard-KR-Research/1.0 (https://pb.lofin365.go.kr public aggregate study)"

DEMOGRAPHIC_RE = re.compile(
    r"(성별|연령|나이|세대|거주지|거주\s*지역|거주\s*기간|생활권|읍\s*[·ㆍ,]?\s*면\s*[·ㆍ,]?\s*동|"
    r"행정동|시군구|직업|종사\s*분야|학력|소득|가구원|결혼|혼인|"
    r"이유는\s*무엇|어떻게\s*알게|알게\s*되신\s*경로|참여\s*경로|개선.*의견|자유롭게\s*기재)"
)
VOTE_RE = re.compile(r"(\d+)\s*표\s*\(\s*([\d.]+)\s*%?\s*\)")

FIELDS = [
    "municipality",
    "site_code",
    "survey_id",
    "survey_title",
    "start_date",
    "end_date",
    "respondent_total",
    "question_no",
    "question_text",
    "option_rank_in_q",
    "option_index",
    "option_text",
    "votes",
    "vote_pct",
    "question_total_votes",
    "is_top_choice",
    "margin_to_second_votes",
    "margin_to_second_pct",
    "source_url",
]


def _post_form(url: str, form: dict[str, str] | None = None, timeout: int = 20) -> str:
    body = urllib.parse.urlencode(form or {}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


class _ResultHTMLParser(HTMLParser):
    """Parse question headings (<th scope="row">) and option tallies (<div class="title">)."""

    def __init__(self) -> None:
        super().__init__()
        self.questions: list[dict] = []
        self._in_th = False
        self._th_buf: list[str] = []
        self._in_title_div = False
        self._div_depth = 0
        self._in_em = False
        self._em_buf: list[str] = []
        self._in_title_span = False
        self._span_buf: list[str] = []
        self._cur_q: dict | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "th" and attr_map.get("scope") == "row":
            self._in_th = True
            self._th_buf = []
        elif tag == "div":
            cls = (attr_map.get("class") or "").split()
            if self._in_title_div:
                self._div_depth += 1
            elif "title" in cls and self._cur_q is not None:
                self._in_title_div = True
                self._div_depth = 1
                self._em_buf = []
                self._span_buf = []
        elif self._in_title_div and tag == "em":
            self._in_em = True
        elif self._in_title_div and tag == "span":
            self._in_title_span = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "th" and self._in_th:
            self._in_th = False
            q_txt = " ".join("".join(self._th_buf).split())
            q_txt = re.sub(r"^\*\s*", "", q_txt).strip()
            self._cur_q = {"question": q_txt, "options": []}
            self.questions.append(self._cur_q)
        elif self._in_title_div and tag == "em":
            self._in_em = False
        elif self._in_title_div and tag == "span":
            self._in_title_span = False
        elif self._in_title_div and tag == "div":
            self._div_depth -= 1
            if self._div_depth <= 0:
                self._in_title_div = False
                opt_txt = " ".join("".join(self._em_buf).split())
                vote_raw = " ".join("".join(self._span_buf).split())
                m = VOTE_RE.search(vote_raw)
                if m and opt_txt and self._cur_q is not None:
                    self._cur_q["options"].append(
                        (opt_txt, int(m.group(1)), float(m.group(2)))
                    )

    def handle_data(self, data: str) -> None:
        if self._in_th:
            self._th_buf.append(data)
        elif self._in_em:
            self._em_buf.append(data)
        elif self._in_title_span:
            self._span_buf.append(data)


def parse_survey_view(html_text: str) -> list[dict]:
    parser = _ResultHTMLParser()
    parser.feed(html_text)
    return [q for q in parser.questions if len(q["options"]) >= 2]


def is_policy_question(q_text: str) -> bool:
    return not bool(DEMOGRAPHIC_RE.search(q_text))


def scan_municipality(item: dict) -> list[dict]:
    code = str(item["sitUrl"]).strip()
    muni = str(item.get("allLafNm") or item.get("lafNm") or code).strip()
    time.sleep(0.12)
    try:
        raw_list = _post_form(
            f"https://pb.lofin365.go.kr/{code}/survey/surveyResultListAjax",
            {"curPage": "1", "recordCountPerPage": "50"},
        )
        data = json.loads(raw_list)
    except Exception:
        return []

    rows: list[dict] = []
    for s in data.get("resultList") or []:
        title_clean = " ".join(str(s.get("qsivTitCn") or "").split())
        if s.get("rlsYn") != "Y" or title_clean.lower() in ("테스트", "test"):
            continue
        tot_cnt = int(s.get("totCnt") or 0)
        if tot_cnt <= 0:
            continue
        qsiv_id = str(s["qsivId"])
        time.sleep(0.08)
        try:
            view_html = _post_form(
                f"https://pb.lofin365.go.kr/{code}/survey/surveyResultView",
                {"qsivId": qsiv_id},
            )
        except Exception:
            continue

        questions = parse_survey_view(view_html)
        for q_idx, q in enumerate(questions, 1):
            q_text = q["question"]
            if not is_policy_question(q_text):
                continue
            opts = q["options"]
            q_total = sum(v for _, v, _ in opts)
            if q_total <= 0:
                continue
            sorted_votes = sorted((v for _, v, _ in opts), reverse=True)
            top_v = sorted_votes[0]
            second_v = sorted_votes[1] if len(sorted_votes) > 1 else 0
            margin_v = top_v - second_v
            margin_pct = round(100.0 * margin_v / q_total, 2)
            # Rank descending by votes cleanly
            ranks = {}
            for r_i, v in enumerate(sorted_votes, 1):
                if v not in ranks:
                    ranks[v] = r_i
            for o_idx, (opt_txt, votes, pct) in enumerate(opts, 1):
                rows.append(
                    {
                        "municipality": muni,
                        "site_code": code,
                        "survey_id": qsiv_id,
                        "survey_title": " ".join(str(s.get("qsivTitCn") or "").split()),
                        "start_date": str(s.get("bgngDt3") or ""),
                        "end_date": str(s.get("endDt3") or ""),
                        "respondent_total": tot_cnt,
                        "question_no": q_idx,
                        "question_text": q_text,
                        "option_rank_in_q": ranks[votes],
                        "option_index": o_idx,
                        "option_text": opt_txt,
                        "votes": votes,
                        "vote_pct": pct,
                        "question_total_votes": q_total,
                        "is_top_choice": int(votes == top_v),
                        "margin_to_second_votes": margin_v,
                        "margin_to_second_pct": margin_pct,
                        "source_url": f"https://pb.lofin365.go.kr/{code}/survey/surveyResultList",
                    }
                )
    return rows




def anonymize_closed_rows(rows: list[dict]) -> list[dict]:
    """De-identify municipality names, site codes, survey titles, and option/question proper nouns."""
    muni_map: dict[tuple[str, str], tuple[str, str]] = {}
    out: list[dict] = []
    for r in rows:
        key = (str(r["municipality"]), str(r["site_code"]))
        if key not in muni_map:
            n = len(muni_map) + 1
            muni_map[key] = (f"지자체 MUNI-{n:02d}", f"MUNI{n:02d}")
        m_name, m_code = muni_map[key]
        sid = str(r["survey_id"])
        qno = str(r["question_no"])
        oidx = str(r["option_index"])
        copied = dict(r)
        copied["municipality"] = m_name
        copied["site_code"] = m_code
        copied["survey_title"] = f"주민참여예산·예산편성 의견 설문 ({m_code} #{sid})"
        copied["question_text"] = f"정책·예산 우선순위 문항 Q{qno}"
        copied["option_text"] = f"정책 선택지 #{oidx}"
        copied["source_url"] = "https://pb.lofin365.go.kr/[anonymized]/survey/surveyResultList"
        out.append(copied)
    return out


def main() -> int:
    raw_munis = _post_form("https://pb.lofin365.go.kr/main/lafCdAllList", {})
    muni_data = json.loads(raw_munis)
    hosted = [
        x
        for x in muni_data.get("resultList", [])
        if x.get("cnfmYn") == "Y"
        and x.get("sitUrl")
        and not str(x["sitUrl"]).startswith("http")
    ]
    print(f"Scanning {len(hosted)} hosted municipalities on pb.lofin365.go.kr ...")

    all_rows: list[dict] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(scan_municipality, m) for m in hosted]
        for fut in as_completed(futs):
            all_rows.extend(fut.result())

    all_rows.sort(
        key=lambda r: (r["municipality"], int(r["survey_id"]), int(r["question_no"]), int(r["option_index"]))
    )
    all_rows = anonymize_closed_rows(all_rows)

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)

    unique_surveys = {(r["site_code"], r["survey_id"]) for r in all_rows}
    unique_munis = {r["site_code"] for r in all_rows}
    unique_qs = {(r["site_code"], r["survey_id"], r["question_no"]) for r in all_rows}
    print(
        f"Saved {len(all_rows)} option rows across {len(unique_qs)} policy questions, "
        f"{len(unique_surveys)} closed surveys, {len(unique_munis)} municipalities -> {OUT_CSV}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

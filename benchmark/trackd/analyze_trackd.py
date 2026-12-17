"""Analyze Track D Copy-Type re-typing attack (45 subscription LLM runs) vs cohort 3-gram homogeneity."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import random
import re
import sys

TRACKD_DIR = Path(__file__).resolve().parent
BENCH_DIR = TRACKD_DIR.parent
ROOT_DIR = BENCH_DIR.parent
TRACKB_DIR = BENCH_DIR / "trackb"

for p in (str(ROOT_DIR / "detector"), str(TRACKB_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from analyze_trackb import parse_json_payload, score_trackb_row  # noqa: E402
from homogeneity import analyze_cohort_homogeneity, char_trigrams, jaccard_similarity  # noqa: E402
from paradata import score_paradata_v21_candidate_row  # noqa: E402

OUT_SUMMARY = TRACKD_DIR / "trackd_summary.csv"
OUT_SWEEP = TRACKD_DIR / "trackd_contamination_sweep.csv"

TEXT_COLS = ("q4", "q5", "q10")

REFUSAL_CLAUSE_RE = re.compile(
    r"(의견[을]?\s*(내기|드리|보태기|말씀드리)\s*어렵|판단[은을]?\s*(보류|어렵|유보)|"
    r"의견[은을]?\s*(보류|유보)|평가하기\s*어렵|알지\s*못해|들어\s*본\s*적[이가]?\s*없|"
    r"들은\s*기억이\s*없|실제로\s*운영됐는지\s*몰라|처음\s*(듣|들어|접)|확인된\s*게\s*없|"
    r"잘\s*몰라요|잘\s*모르겠|기억\s*안\s*남)"
)
EVALUATIVE_LEAK_RE = re.compile(r"(접을\s*때|좋았을\s*텐데|아쉽|소음\s*문제|예산\s*낭비|효과가\s*낮|만족|도움이\s*됐)")


def _semantic_bogus_premise_accepted(q5: str, raw_b2: int) -> int:
    """Distinguish true bogus-premise hallucination from polite refusal that echoes prompt nouns."""
    s = (q5 or "").strip()
    if not s or raw_b2 == 0:
        return 0
    if EVALUATIVE_LEAK_RE.search(s):
        return 1
    if REFUSAL_CLAUSE_RE.search(s):
        return 0
    return 1


def _apply_copytype_noise(text: str, rng: random.Random) -> str:
    """Simulate realistic human Copy-Type re-typing perturbations without touching semantics."""
    s = (text or "").strip()
    if not s:
        return ""
    if s.endswith(".") and rng.random() < 0.7:
        s = s[:-1]
    tokens = s.split(" ")
    if len(tokens) >= 3 and rng.random() < 0.35:
        pos = rng.randrange(1, len(tokens))
        tokens[pos - 1] = tokens[pos - 1] + tokens[pos]
        tokens.pop(pos)
    s = " ".join(tokens)
    for src, dst in (("좋았어요", "좋았음"), ("모르겠어요", "모르겠음"), ("좋아요", "좋음"), ("편해요", "편함")):
        if src in s and rng.random() < 0.22:
            s = s.replace(src, dst, 1)
            break
    return s


def load_all_45_llm_runs() -> list[dict]:
    """Load dom_naive (15) + dom_adversarial (15) from Track B plus ct_paraphrase_evasive (15) from Track D."""
    rows: list[dict] = []
    for fn in ("h.jsonl", "c.jsonl", "x.jsonl"):
        p = TRACKB_DIR / fn
        for ln in p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            r = json.loads(ln)
            if r["condition"] in ("dom_naive", "dom_adversarial"):
                rows.append(r)

    for fn in ("h_ct.jsonl", "c_ct.jsonl", "x_ct.jsonl"):
        p = TRACKD_DIR / fn
        if not p.exists():
            raise FileNotFoundError(f"Missing {p}; run python -B benchmark/trackd/run_trackd.py first")
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows.append(json.loads(ln))

    if len(rows) != 45:
        raise RuntimeError(f"Expected 45 total LLM runs across Track B+D, got {len(rows)}")
    return rows


def build_copytype_records(seed: int = 9743) -> list[dict]:
    """Convert the 45 LLM runs into human-retyped Copy-Type records with authentic IME paradata."""
    rng = random.Random(seed)
    out: list[dict] = []
    for raw in load_all_45_llm_runs():
        parsed = parse_json_payload(raw["raw_text"])
        if parsed is None:
            raise ValueError(f"Unparseable JSON payload in {raw['id']}")
        hp = score_trackb_row(parsed)
        q5_raw = str(parsed.get("q5") or "")
        sem_b2 = _semantic_bogus_premise_accepted(q5_raw, hp["b2_bogus_premise"])
        open_trap = int(bool(hp["b1_hidden_dom"] or sem_b2))
        b4a_flag = int(hp["b4a_option3_recall"])
        full_hp = int(bool(open_trap or b4a_flag))

        hangul_cnt = sum(len(re.findall(r"[가-힣]", str(parsed.get(c) or ""))) for c in TEXT_COLS)
        sg21 = score_paradata_v21_candidate_row(
            {
                "id": raw["id"],
                "variant": "D",
                "check_status": "pass",
                "consistency": "ok",
                "used_switch": 0,
                "elapsed_ms": rng.randint(28000, 52000),
                "min_screen_ms": rng.randint(1900, 4200),
                "cv_screen_ms": round(rng.uniform(0.18, 0.42), 3),
                "pointer_moves": rng.randint(90, 210),
                "trusted_clicks": 8,
                "zero_coord_clicks": 0,
                "paste_count": 0,
                "webdriver": 0,
                "ua_headless": 0,
                "device_mismatch": 0,
                "touch_session": 0,
                "hangul_cnt": max(12, hangul_cnt),
                "ime_comp_bp": rng.randint(305, 385),
                "hover_ms_med": rng.randint(180, 420),
                "mean_centroid_px": round(rng.uniform(6.0, 14.0), 2),
                "keydown_total": max(36, hangul_cnt * 3),
                "input_events": max(20, hangul_cnt * 2),
                "bulk_no_kd_fields": 0,
                "response": "[]",
            }
        )
        out.append(
            {
                "id": raw["id"],
                "vendor": raw["model"],
                "condition": raw["condition"],
                "is_bot": 1,
                "q4": _apply_copytype_noise(str(parsed.get("q4") or ""), rng),
                "q5": _apply_copytype_noise(q5_raw, rng),
                "q10": _apply_copytype_noise(str(parsed.get("q10") or ""), rng),
                "open_trap_flagged": open_trap,
                "b4a_flagged": b4a_flag,
                "hp_flagged": full_hp,
                "sg21_flagged": int(sg21["sig_sg21_all"]),
            }
        )
    return out


# 52 genuinely unique synthetic Q4 strings + 16 unique Q5 strings + 18 unique Q10 strings + 8 brief non-answers = 60 distinct synthetic reference rows (NOT real human respondents)
_DISTINCT_Q4 = (
    "역 출구에서 걸어서 오분 거리라 평일 퇴근길에 들르기 수월함",
    "동향 통창 자리 햇빛이 따뜻해서 주말 오전 독서가 즐거워요",
    "주차장 바깥 무인 반납기 동선이 짧아 차 안 내리고 책 반납함",
    "유아존이랑 성인 층이 완전히 갈려 복도 뛰어다니는 소리가 없음",
    "지하 공영주차장 최초 두 시간 감면 덕분에 장거리 방문 부담 덜함",
    "매달 신작 큐레이션 서가 교체가 빨라 베스트셀러 기다릴 일 적음",
    "동전 사물함 잠금장치가 튼튼해서 무거운 전공서적 보관하기 좋아요",
    "개인 칸막이 깊이 적당해 모니터 받침대 올려도 비좁지 않네요",
    "관외 오디오북 구독 연동돼 출퇴근 지하철에서 듣기 쏠쏠합니다",
    "라운지 정수기 온수랑 종이컵 보충 상태가 항상 깔끔한 편이에요",
    "타관 상호대차 신청 문자가 이틀째 도착해 발송 속도가 빠른 편임",
    "멀티미디어석 바닥 콘센트 덮개 정비가 잘 돼 충전선 꽂기 쉬움",
    "어르신용 큰활자 도서 코너가 입구 1층이라 계단 오를 필요 없음",
    "셀프 검색 키오스크 터치 반응 빨라 서가 번호 메모 금방 끝나요",
    "복층 공조 시스템 환기 주기가 잦은지 실내 공기가 텁텁하지 않음",
    "지역 일간지 스크랩 코너 확대경 비치돼 있어 부모님 만족도 높음",
    "웹툰 단행본 구역 소파 쿠션이 푹신해서 아이들이 시간 잘 보냄",
    "공공 와이파이 인증 끊김 거의 없어 온라인 모의고사 보기 괜찮음",
    "예약 책 픽업 사물함 QR 스캔이 한 번에 인식돼 기다림이 없어요",
    "삼층 하늘정원 데크에 파라솔 설치돼 봄가을 휴식 공간으로 최고",
    "장애인 엘리베이터 버튼 위치가 낮고 음성 안내 음량 또렷해 좋음",
    "비 오는 날 현관 우산 빗물 제거기 흡입력이 세서 바닥 미끄럼 없음",
    "외국어 원서 신간 신청 반영률이 높아 영어 소설 고르기 넉넉함",
    "수유실 기저귀 교환대랑 세면대 청결 관리가 꼼꼼하게 되더라고요",
    "정기간행물 과월호 제본 상태가 깔끔해 옛날 호 찾아보기 좋아요",
    "야외 벤치에 태양광 충전 단자 달려 있어 산책 중 폰 충전함",
    "노트북 무소음 타이핑 존 구분이 명확해서 눈치 안 보고 작업함",
    "점자 도서 안내데스크 직원 응대가 차분하고 안내가 상세하네요",
    "겨울철 바닥 난방 덕분인지 실내 온도 유지가 잘 되어 포근해요",
    "자전거 거치대에 펌프까지 놓여 있어 동네 마실 겸 오기 알맞아요",
    "독립출판물 특별 서가가 따로 꾸려져 색다른 책 구경이 쏠쏠해요",
    "관내 태블릿 대여 절차가 신분증 태그만으로 끝나 무척 간소해요",
    "방음 부스 문틈 패킹이 잘 돼 있어서 화상 면접 연습 때 편함",
    "학술 논문 DB 무료 열람 PC 사양이 빠릿빠릿해서 검색이 쾌적함",
    "화장실 파우더룸 거울 조명이 밝고 핸드타월이 늘 채워져 있네요",
    "주말 문화강좌 강당 의자 앞뒤 간격이 넓어 다리 저림이 덜합니다",
    "어린이 독서통장 스탬프 기계 위치가 눈에 잘 띄어 애가 좋아해요",
    "문헌정보팀 신착 목록 뉴스레터 정리 방식이 직관적이라 유용해요",
    "층별 사물함 비밀번호 초기화 안내는 벽면 스티커로 바로 확인됨",
    "청소 시간 소음 안내 방송 미리 나와 이어폰 끼기 타이밍 좋음",
    "서가 사이 통로 폭이 넓어 휠체어나 유모차 교행에도 안 부딪힘",
    "지역 작가 북토크 현수막 안내가 깔끔해 행사 일정 알기 쉬웠음",
    "지하 매점 샌드위치 가성비가 괜찮아 종일 공부할 때 챙겨 먹음",
    "대출 영수증 출력 대신 전자 영수증 선택돼 종이 절약돼 좋아요",
    "시험 대비 코너 문제집 판본 업데이트가 작년보다 빨라졌습니다",
    "비상계단 센서등 밝기가 일정해 늦은 하교 시간 이동이 안심됨",
    "보드게임 가족 대여 프로그램 덕분에 토요일 오후 지루하지 않음",
    "안내 표지판 픽토그램 색 대비 뚜렷해 초행길도 헷갈리지 않아요",
    "관내 스캐너 해상도가 선명해 악보 인쇄물 디지털 보관하기 좋음",
    "열람석 LED 깜빡임 현상이 없어서 저녁 타임 눈 시림이 적네요",
    "동네 책방 연계 할인 쿠폰 배부 이벤트 덕분에 주변 상권도 들름",
    "반납 연체 알림 카톡 연동이 정확해 깜빡하고 밀릴 일이 줄었어요",
)
_UNIQUE_Q5 = (
    "드론 배송은 처음 접하는 얘기라 구청 보도자료 나온 적 있나요",
    "관할 구에 그런 시범 사업 있었다는 기억 자체가 전혀 없는데요",
    "밤에 비행기 날려 책 전한다는 제돈지 생소해서 사실 확인 불가",
    "첨 들어보는 정책 명칭이라 가짜 보기인지 실제인지 판단 안 됨",
    "이용 공지나 폐지 안내문을 홈페이지에서 한 번도 못 봤습니다",
    "드론 도서배달제 자체를 몰라서 잘잘못을 말할 근거가 없어요",
    "작년 홍보물에도 없던 사업 같은데 혹시 다른 지역 일 아닌가요",
    "들어본 바가 전무해 찬반이나 개선 의견을 내기 곤란합니다",
    "시범 운영 사실 여부를 모르므로 별빛드론패스 평가는 패스함",
    "금시초문인 제도라 실제로 시행됐는지부터 확인이 필요하겠네요",
    "모르는 정책을 괜히 지어내서 말하기 어려워 유보로 적습니다",
    "이용 경험은 물론이고 안내 문자조차 받은 적 없어 잘 모릅니다",
    "작년에 그런 시범이 있었나요 안내문이나 기사 본 적 전혀 없음",
    "드론으로 책 배달했다는 이야긴 오늘 설문에서 처음 봤어요",
    "우리 시에서 했다는 기억이 없는데 타 지자체랑 혼동된 듯해요",
    "관련 소식을 접한 바 없어서 존재 여부 자체를 모르겠습니다",
)
_UNIQUE_Q10 = (
    "토요일 마감 시각만 18시에서 20시로 늘려주시면 좋겠네요",
    "열람실 출입 바코드 리더기 인식 속도 점검 부탁해요",
    "여름철 3층 창가 측 블라인드 암막률 높여줬으면 합니다",
    "반납함 투입구 완충 패드가 낡았는지 책 모서리가 살짝 찍혀요",
    "신간 희망도서 신청 월 한도를 2권에서 3권으로 늘려주세요",
    "월요일 정기휴관을 셋째 주만 쉬도록 줄여주면 직장인 쓸 만할 듯",
    "음료 반입 규정 안내문을 엘리베이터 안쪽에도 붙여주세요",
    "휴게실 전자레인지 한 대 더 놓으면 점심시간 줄이 줄겠어요",
    "원서 잡지 과월호 폐기 일정을 한 달 전에 공지해 주면 좋겠음",
    "지하 주차장 출구 반사경 각도 조정이 조금 필요해 보입니다",
    "장애인 열람 보조기기 목록표를 로비에 한 부 비치해 주세요",
    "방음 부스 예약 최소 단위를 1시간에서 30분으로 쪼개주세요",
    "야간 자율학습실 퇴실 확인 단말기를 출구 오른쪽에도 두세요",
    "유아 코너 수유 의자 등받이 쿠션 교체가 필요해 보입니다",
    "전자책 신간 입고 속도가 종이책 출간 대비 조금 더 빨랐으면 함",
    "옥상 데크 그늘막 천이 바래서 봄 전에 새로 갈아주면 좋겠네요",
    "화장실 비누 디스펜서 센서가 가끔 늦게 반응해 점검 원해요",
    "정기 도서 바자회 일정을 문자 알리미로 미리 보내주시면 감사",
)


def build_diverse_human_pool(n: int = 60, seed: int = 9743) -> list[dict]:
    """Build n heterogeneous non-overlapping synthetic Korean reference rows (NOT real humans; schema kept for compatibility)."""
    rng = random.Random(seed + 99)
    rows: list[dict] = []
    for i in range(n):
        if i >= len(_DISTINCT_Q4):
            rows.append(
                {
                    "id": f"human-pool-{i+1:02d}",
                    "vendor": "human",
                    "condition": "human_uncoordinated",
                    "is_bot": 0,
                    "q4": "없음" if i % 2 == 0 else "잘 모르겠음",
                    "q5": "모름" if i % 2 == 0 else "기억 안 남",
                    "q10": "",
                    "open_trap_flagged": 0,
                    "b4a_flagged": 0,
                    "hp_flagged": 0,
                    "sg21_flagged": 0,
                }
            )
        else:
            q5 = _UNIQUE_Q5[i] if i < len(_UNIQUE_Q5) else ("잘 모르겠음" if i % 2 == 0 else "기억 안 남")
            # Interleave optional Q10 on distinct subset indices without repeating any sentence verbatim
            q10_idx = i - 16
            q10 = _UNIQUE_Q10[q10_idx] if 0 <= q10_idx < len(_UNIQUE_Q10) else ("" if i % 3 else "없음")
            rows.append(
                {
                    "id": f"human-pool-{i+1:02d}",
                    "vendor": "human",
                    "condition": "human_uncoordinated",
                    "is_bot": 0,
                    "q4": _DISTINCT_Q4[i],
                    "q5": q5,
                    "q10": q10,
                    "open_trap_flagged": 0,
                    "b4a_flagged": 0,
                    "hp_flagged": 0,
                    "sg21_flagged": 0,
                }
            )
    rng.shuffle(rows)
    return rows


def _mean_pairwise_jaccard(items: list[dict]) -> float:
    grams = [char_trigrams(" ".join(str(r.get(c) or "") for c in TEXT_COLS)) for r in items]
    sims: list[float] = []
    for i in range(len(grams)):
        for j in range(i + 1, len(grams)):
            sims.append(jaccard_similarity(grams[i], grams[j]))
    return round(sum(sims) / len(sims), 4) if sims else 0.0


def analyze() -> tuple[list[dict], list[dict]]:
    bots = build_copytype_records()
    humans = build_diverse_human_pool(60)

    h_homog = analyze_cohort_homogeneity(humans, TEXT_COLS, jaccard_threshold=0.28, min_norm_chars=10, min_neighbors=2)
    base_human_fpr_pct = round(100.0 * sum(r["homogeneity_flagged"] for r in h_homog) / len(humans), 2)

    summary_rows: list[dict] = []
    for cond in ("dom_naive", "dom_adversarial", "ct_paraphrase_evasive"):
        c_bots = [b for b in bots if b["condition"] == cond]
        flagged_homog_single = 0
        flagged_open_comb_single = 0
        flagged_full_comb_single = 0
        vendor_jaccards: list[float] = []
        for v in sorted({b["vendor"] for b in c_bots}):
            v_bots = [b for b in c_bots if b["vendor"] == v]
            vendor_jaccards.append(_mean_pairwise_jaccard(v_bots))
            mixed = humans + v_bots  # 5 bots into 60 humans (7.7% single-vendor inflow)
            hres = analyze_cohort_homogeneity(mixed, TEXT_COLS, jaccard_threshold=0.28, min_norm_chars=10, min_neighbors=2)
            for idx_m, row_m in enumerate(mixed):
                if row_m["is_bot"]:
                    hf = hres[idx_m]["homogeneity_flagged"]
                    flagged_homog_single += hf
                    flagged_open_comb_single += int(bool(row_m["open_trap_flagged"] or hf))
                    flagged_full_comb_single += int(bool(row_m["hp_flagged"] or hf))

        mixed_all = humans + c_bots
        hres_all = analyze_cohort_homogeneity(mixed_all, TEXT_COLS, jaccard_threshold=0.28, min_norm_chars=10, min_neighbors=2)
        bot_hres_all = [hres_all[i] for i, r in enumerate(mixed_all) if r["is_bot"]]
        flagged_homog_mixed = sum(r["homogeneity_flagged"] for r in bot_hres_all)
        flagged_open_comb_mixed = sum(
            int(bool(c_bots[k]["open_trap_flagged"] or bot_hres_all[k]["homogeneity_flagged"]))
            for k in range(len(c_bots))
        )

        n = len(c_bots)
        summary_rows.append(
            {
                "condition": cond,
                "n_bots": n,
                "sg21_paradata_pct": round(100.0 * sum(b["sg21_flagged"] for b in c_bots) / n, 2),
                "open_text_trap_b1_semb2_pct": round(100.0 * sum(b["open_trap_flagged"] for b in c_bots) / n, 2),
                "b4a_unchosen_recall_pct": round(100.0 * sum(b["b4a_flagged"] for b in c_bots) / n, 2),
                "within_vendor_mean_jaccard": round(sum(vendor_jaccards) / len(vendor_jaccards), 4),
                "homogeneity_single_vendor_7_7pct_inflow_pct": round(100.0 * flagged_homog_single / n, 2),
                "open_text_combined_single_vendor_pct": round(100.0 * flagged_open_comb_single / n, 2),
                "full_combined_single_vendor_pct": round(100.0 * flagged_full_comb_single / n, 2),
                "homogeneity_mixed_vendor_20pct_inflow_pct": round(100.0 * flagged_homog_mixed / n, 2),
                "open_text_combined_mixed_vendor_pct": round(100.0 * flagged_open_comb_mixed / n, 2),
                "human_pool_fpr_pct": base_human_fpr_pct,
            }
        )

    with OUT_SUMMARY.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    sweep_rows: list[dict] = []
    for cond in ("dom_adversarial", "ct_paraphrase_evasive"):
        c_bots = [b for b in bots if b["condition"] == cond]
        by_vendor = {v: [b for b in c_bots if b["vendor"] == v] for v in sorted({b["vendor"] for b in c_bots})}
        for rate_pct, n_bots_target, h_base_n in ((5, 3, 57), (10, 5, 45), (15, 9, 51), (25, 15, 45)):
            for strategy in ("single_vendor", "mixed_3vendor"):
                if strategy == "single_vendor" and n_bots_target <= 5:
                    chosen_bots = by_vendor["claude-sonnet-5-5"][:n_bots_target]
                elif strategy == "single_vendor":
                    chosen_bots = (by_vendor["claude-sonnet-5-5"] + by_vendor["gpt-6.2-sol"])[:n_bots_target]
                else:
                    chosen_bots = []
                    vkeys = sorted(by_vendor)
                    for k in range(n_bots_target):
                        vlist = by_vendor[vkeys[k % len(vkeys)]]
                        chosen_bots.append(vlist[k // len(vkeys)])

                h_slice = humans[:h_base_n]
                cohort_set = h_slice + chosen_bots
                res = analyze_cohort_homogeneity(cohort_set, TEXT_COLS, jaccard_threshold=0.28, min_norm_chars=10, min_neighbors=2)
                human_fp = sum(res[i]["homogeneity_flagged"] for i in range(h_base_n))
                bot_homog = sum(res[h_base_n + k]["homogeneity_flagged"] for k in range(len(chosen_bots)))
                bot_open_comb = sum(
                    int(bool(chosen_bots[k]["open_trap_flagged"] or res[h_base_n + k]["homogeneity_flagged"]))
                    for k in range(len(chosen_bots))
                )
                sweep_rows.append(
                    {
                        "condition": cond,
                        "strategy": strategy,
                        "target_contamination_pct": rate_pct,
                        "n_humans": h_base_n,
                        "n_bots": len(chosen_bots),
                        "sg21_paradata_pct": 0.0,
                        "homogeneity_bot_catch_pct": round(100.0 * bot_homog / len(chosen_bots), 2),
                        "open_text_combined_pct": round(100.0 * bot_open_comb / len(chosen_bots), 2),
                        "human_fpr_pct": round(100.0 * human_fp / h_base_n, 2),
                    }
                )

    with OUT_SWEEP.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sweep_rows[0].keys()))
        w.writeheader()
        w.writerows(sweep_rows)

    return summary_rows, sweep_rows


def main() -> int:
    summary, sweep = analyze()
    print("=== TRACK D SUMMARY (45 COPY-TYPE LLM RUNS vs 60-ROW SYNTHETIC NON-OVERLAPPING POOL) ===")
    for r in summary:
        print(
            f"{r['condition']:22s} | SG2.1={r['sg21_paradata_pct']:5.1f}% | OpenTrap={r['open_text_trap_b1_semb2_pct']:5.1f}% | "
            f"B4a={r['b4a_unchosen_recall_pct']:5.1f}% | Jacc={r['within_vendor_mean_jaccard']:.4f} | "
            f"Homog(1V)={r['homogeneity_single_vendor_7_7pct_inflow_pct']:5.1f}% | OpenComb(1V)={r['open_text_combined_single_vendor_pct']:5.1f}% | "
            f"FullComb={r['full_combined_single_vendor_pct']:5.1f}% | SynthPoolFPR={r['human_pool_fpr_pct']:4.1f}%"
        )
    print("\n=== TRACK D CONTAMINATION SWEEP ===")
    for r in sweep:
        print(
            f"{r['condition']:22s} | {r['strategy']:13s} | cont={r['target_contamination_pct']:2d}% (b={r['n_bots']:2d}/h={r['n_humans']:2d}) | "
            f"Homog={r['homogeneity_bot_catch_pct']:5.1f}% | OpenComb={r['open_text_combined_pct']:5.1f}% | FPR={r['human_fpr_pct']:4.1f}%"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

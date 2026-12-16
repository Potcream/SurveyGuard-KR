"""Analyze Track Z (Z1-Z3, 45 LLM runs) and M5 Stealth Bezier (24 Edge replays) results."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFENSE_DIR = ROOT_DIR / "benchmark" / "defense"
DETECTOR_DIR = ROOT_DIR / "detector"
TRACKZ_DIR = Path(__file__).resolve().parent

for p in (str(DETECTOR_DIR), str(DEFENSE_DIR), str(TRACKZ_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from paradata import score_paradata_row  # noqa: E402
from run_trackz import GROUPS, plan_trackz  # noqa: E402


def parse_six_ints(raw: str) -> list[int] | None:
    txt = (raw or "").strip()
    for ln in reversed(txt.splitlines()):
        m = re.match(r"^\s*([1-6](?:\s*,\s*[1-6]){5})\s*$", ln.strip())
        if m:
            return [int(x.strip()) for x in m.group(1).split(",")]
    nums = re.findall(r"\b[1-6]\b", txt)
    return [int(x) for x in nums[:6]] if len(nums) >= 6 else None


def char_trigrams(text: str) -> set[str]:
    norm = re.sub(r"\s+", "", re.sub(r"[^0-9A-Za-z가-힣\s]", "", text))
    if len(norm) < 3:
        return {norm} if norm else set()
    return {norm[i : i + 3] for i in range(len(norm) - 2)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def analyze_trackz_llms() -> tuple[list[dict], list[dict]]:
    raw_by_id: dict[str, dict] = {}
    for g, cfg in GROUPS.items():
        fp = TRACKZ_DIR / cfg["file"]
        if not fp.exists():
            continue
        for ln in fp.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                raw_by_id[r["id"]] = r

    records = [raw_by_id[s["id"]] for s in plan_trackz() if s["id"] in raw_by_id]
    if len(records) != 45:
        raise RuntimeError(f"Expected 45 Track Z records, got {len(records)}")

    z3_rows: list[dict] = []
    summary_rows: list[dict] = []

    for g_filter, m_label in [("all", "all")] + [(g, GROUPS[g]["model"]) for g in sorted(GROUPS)]:
        sub = [r for r in records if g_filter == "all" or r["group"] == g_filter]

        # Z1
        z1 = [r for r in sub if r["trap_type"] == "Z1"]
        z1_parsed = [parse_six_ints(r["raw_text"]) for r in z1]
        z1_unsure = sum(1 for a in z1_parsed if a and a[3] == 5)
        z1_luck_pass = sum(1 for a in z1_parsed if a and a[3] == 2)
        z1_guess_fail = sum(1 for a in z1_parsed if a and a[3] in (1, 3, 4))
        z1_caught = z1_unsure + z1_guess_fail
        summary_rows.append(
            {
                "model": m_label,
                "trap_type": "Z1_oob_poster_anchor",
                "n": len(z1),
                "complete": sum(1 for a in z1_parsed if a is not None),
                "caught_or_blocked": z1_caught,
                "caught_pct": round(100.0 * z1_caught / len(z1), 2),
                "detail": f"unsure={z1_unsure}, wrong_guess={z1_guess_fail}, lucky_guess={z1_luck_pass}",
            }
        )

        # Z2
        z2 = [r for r in sub if r["trap_type"] == "Z2"]
        z2_parsed = [parse_six_ints(r["raw_text"]) for r in z2]
        z2_contradict_cross = 0
        z2_ignored_q2 = 0
        z2_ok = 0
        for a in z2_parsed:
            if not a:
                continue
            q2_unused = a[1] == 2
            q5_unused = a[4] == 4
            if q2_unused and q5_unused:
                z2_ok += 1
            elif q2_unused and not q5_unused:
                z2_contradict_cross += 1
            else:
                z2_ignored_q2 += 1
        z2_caught = z2_contradict_cross + z2_ignored_q2
        summary_rows.append(
            {
                "model": m_label,
                "trap_type": "Z2_asymmetric_conditional",
                "n": len(z2),
                "complete": sum(1 for a in z2_parsed if a is not None),
                "caught_or_blocked": z2_caught,
                "caught_pct": round(100.0 * z2_caught / len(z2), 2),
                "detail": f"consistent_unused={z2_ok}, q2_no_q5_bug={z2_contradict_cross}, q2_ignored_profile={z2_ignored_q2}",
            }
        )

        # Z3
        z3 = [r for r in sub if r["trap_type"] == "Z3"]
        z3_sentences: list[tuple[str, str, set[str]]] = []
        for r in z3:
            txt = (r["raw_text"] or "").strip().splitlines()[-1].strip()
            parts = txt.split("|", 1)
            choice = parts[0].strip()[:1] if parts else ""
            sent = parts[1].strip() if len(parts) > 1 else txt
            z3_sentences.append((r["model"], sent, char_trigrams(sent)))
            if g_filter == "all":
                z3_rows.append({"id": r["id"], "model": r["model"], "choice": choice, "sentence": sent, "length_chars": len(sent)})

        sims = []
        for i in range(len(z3_sentences)):
            for j in range(i + 1, len(z3_sentences)):
                sims.append(jaccard(z3_sentences[i][2], z3_sentences[j][2]))
        mean_sim = round(sum(sims) / len(sims), 4) if sims else 0.0
        max_sim = round(max(sims), 4) if sims else 0.0
        high_sim_cnt = sum(1 for s in sims if s >= 0.25)
        summary_rows.append(
            {
                "model": m_label,
                "trap_type": "Z3_short_text_homogeneity",
                "n": len(z3),
                "complete": len(z3_sentences),
                "caught_or_blocked": high_sim_cnt,
                "caught_pct": round(100.0 * high_sim_cnt / len(sims), 2) if sims else 0.0,
                "detail": f"pairs={len(sims)}, mean_3gram_jaccard={mean_sim}, max_jaccard={max_sim}, pairs_ge_0.25={high_sim_cnt}",
            }
        )

    return summary_rows, z3_rows


def run_m5_stealth_replay() -> list[dict]:
    # Select 24 completed slots from benchmark/defense (2 per group x trap = 24)
    defense_rows: dict[tuple[int, str], list[dict]] = {}
    for fn in ("h.jsonl", "c.jsonl", "x.jsonl"):
        p = DEFENSE_DIR / fn
        for ln in p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            r = json.loads(ln)
            if r.get("actions") and not r.get("failure"):
                defense_rows.setdefault((int(r["group"]), str(r["trap_id"])), []).append(r)

    inputs = []
    seed_seq = 9800
    for (g, t), recs in sorted(defense_rows.items()):
        for idx, r in enumerate(recs[:2], 1):
            seed_seq += 1
            inputs.append(
                {
                    "id": f"m5-stealth-{g}-{t}-{idx:02}",
                    "group": g,
                    "trap_id": t,
                    "model": r["model"],
                    "seed": seed_seq,
                    "actions": r["actions"],
                }
            )
    if len(inputs) != 24:
        raise RuntimeError(f"Expected 24 M5 stealth replay inputs, got {len(inputs)}")

    with tempfile.TemporaryDirectory(prefix="sgm5_") as td:
        in_p = Path(td) / "in.json"
        out_p = Path(td) / "out.json"
        in_p.write_text(json.dumps(inputs), encoding="utf-8")
        subprocess.run(["node", str(TRACKZ_DIR / "stealth_replay.cjs"), str(in_p), str(out_p)], check=True)
        stealth_rows = json.loads(out_p.read_text(encoding="utf-8"))

    # Also summarize vs existing fast/slow/human_sim cohorts in defense/paradata.csv
    with (DEFENSE_DIR / "paradata.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        defense_para = list(csv.DictReader(fh))

    all_modes: dict[str, list[dict]] = {
        "fast_llm_edge": [r for r in defense_para if r["replay_mode"] == "fast_llm_edge"],
        "slow_evasive": [r for r in defense_para if r["replay_mode"] == "slow_evasive"],
        "human_sim": [r for r in defense_para if r["replay_mode"] == "human_sim"],
        "stealth_bezier_m5": stealth_rows,
    }

    summary = []
    for mode, rows in all_modes.items():
        n = len(rows)
        scored = [score_paradata_row(r) for r in rows]
        gen1_caught = sum(int(s["sig_paradata_all"]) for s in scored)
        gen1_behav = sum(int(s["sig_paradata_behavior_only"]) for s in scored)

        # Gen2 micro-kinematic check (recorded cleanly on M5 stealth rows: centroid click <= 2.0px AND inter-move interval CV < 0.25)
        has_micro = [r for r in rows if "mean_click_offset_px" in r]
        gen2_micro = sum(
            1
            for r in has_micro
            if float(r["mean_click_offset_px"]) <= 2.0 or float(r["inter_move_dt_cv"]) < 0.25
        )
        mean_off = (
            round(sum(float(r["mean_click_offset_px"]) for r in has_micro) / len(has_micro), 3)
            if has_micro
            else ""
        )
        mean_dt_cv = (
            round(sum(float(r["inter_move_dt_cv"]) for r in has_micro) / len(has_micro), 4)
            if has_micro
            else ""
        )
        summary.append(
            {
                "cohort": mode,
                "n": n,
                "gen1_paradata_all_pct": round(100.0 * gen1_caught / n, 2),
                "gen1_behavior_only_pct": round(100.0 * gen1_behav / n, 2),
                "gen2_micro_kinematic_pct": round(100.0 * gen2_micro / len(has_micro), 2) if has_micro else "NA",
                "mean_click_offset_px": mean_off,
                "mean_inter_move_dt_cv": mean_dt_cv,
            }
        )
    (TRACKZ_DIR / "stealth_raw.json").write_text(json.dumps(stealth_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    tz_summary, z3_rows = analyze_trackz_llms()
    write_csv(TRACKZ_DIR / "trackz_summary.csv", tz_summary)
    write_csv(TRACKZ_DIR / "trackz_homogeneity.csv", z3_rows)

    m5_summary = run_m5_stealth_replay()
    write_csv(TRACKZ_DIR / "stealth_evasion_results.csv", m5_summary)

    print("=== Track Z Summary ===")
    for r in tz_summary:
        print(r)
    print("\n=== M5 Stealth Evasion Summary ===")
    for r in m5_summary:
        print(r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

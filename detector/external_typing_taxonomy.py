"""External typing literature & dataset observation-layer taxonomy (SS-R1, stdlib only).

Classifies 6 typing evidence sources by capture layer, platform coverage, Hangul IME fidelity,
and in-flight backspace censoring risk, and audits clean-submission stroke inflation on the 12/17 locked-snapshot n=25 (current baseline: 12/18 n=26).

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

DETECTOR_DIR = Path(__file__).resolve().parent
OUT_TAXONOMY_CSV = DETECTOR_DIR / "external_typing_priors_taxonomy.csv"

FIELDNAMES = [
    "source_id",
    "citation_or_dataset",
    "doi_or_url",
    "observation_layer",
    "languages_and_layouts",
    "age_coverage",
    "sample_scale",
    "captures_dom_ime_composition",
    "captures_suggestion_bar",
    "censoring_or_privacy_blocker",
    "defense_inference_role",
    "locked_n25_censoring_evidence",
]


def build_external_typing_taxonomy() -> list[dict[str, Any]]:
    """Build deterministic observation-layer classification table for SS-R1."""
    return [
        {
            "source_id": "surveyguard_web_dom_n25",
            "citation_or_dataset": "SurveyGuard-KR Cohort Pilot (locked 2026-12-17 17:53 KST)",
            "doi_or_url": "docs/cohort-early-findings-ko.md",
            "observation_layer": "web_browser_dom_events",
            "languages_and_layouts": "Korean (2beolsik, Cheonjiin, MoaKey, Naratgeul, iOS WebKit)",
            "age_coverage": "20s-60plus",
            "sample_scale": "n=25 (n_indep=22 + 3 self)",  # 12/17 snapshot; current baseline is 12/18 n=26 (n_indep=23)
            "captures_dom_ime_composition": True,
            "captures_suggestion_bar": False,
            "censoring_or_privacy_blocker": "none_zero_pii_counters_only",
            "defense_inference_role": "primary_likelihood_baseline",
            "locked_n25_censoring_evidence": "Q1/Q3 clean submissions show 2.2x-3.3x stroke inflation during mid-entry edits (e.g. R21 755.6 bp; S2#6 Q3 642.9 bp; S2#8 Q3 750.0 bp)",
        },
        {
            "source_id": "aalto_ite_mobile_web_labeled",
            "citation_or_dataset": "Leino, Laine, Kurimo, & Oulasvirta (2024)",
            "doi_or_url": "https://doi.org/10.5281/zenodo.12528163",
            "observation_layer": "mobile_web_browser_html_js",
            "languages_and_layouts": "English & Finnish (iOS Mobile Safari, Android Chrome QWERTY)",
            "age_coverage": "10-70 (EN mean 25.9, FI mean 28.8)",
            "sample_scale": "55416 participants (filtered 24750 EN, 8481 FI)",
            "captures_dom_ime_composition": False,
            "captures_suggestion_bar": True,
            "censoring_or_privacy_blocker": "no_korean_ime_composition_events",
            "defense_inference_role": "weak_prior_suggestion_bar_kspc_lower_tail",
            "locked_n25_censoring_evidence": "EN SB saves 3.160 chars/word (iPhone) / 2.792 (Android); corr(PREDICTION, KSPC)=-0.4571 informs iOS L<=10 lower-tail risk",
        },
        {
            "source_id": "aalto_typing37k_mobile_web",
            "citation_or_dataset": "Palin, Feit, Kim, Kristensson, & Oulasvirta (2019)",
            "doi_or_url": "https://doi.org/10.1145/3338286.3340120",
            "observation_layer": "mobile_web_browser_html_js",
            "languages_and_layouts": "English web transcription (iOS & Android browsers)",
            "age_coverage": "general_web_volunteers",
            "sample_scale": "37370 participants (1.36M sentences)",
            "captures_dom_ime_composition": False,
            "captures_suggestion_bar": True,
            "censoring_or_privacy_blocker": "english_only_precursor_table",
            "defense_inference_role": "weak_prior_inter_human_wpm_and_iki_spread",
            "locked_n25_censoring_evidence": "36.2 WPM mean; autocorrect (+) vs word prediction (-) WPM trade-off explains human visual-search friction vs keystroke savings",
        },
        {
            "source_id": "moon2025_android_custom_ime_app",
            "citation_or_dataset": "Moon et al. (2025) JMIR mHealth uHealth",
            "doi_or_url": "https://doi.org/10.2196/80094",
            "observation_layer": "native_android_custom_ime_app",
            "languages_and_layouts": "Korean Android QWERTY only (no Cheonjiin/MoaKey)",
            "age_coverage": "19-58 (125/177 under 30; 0 age 60+)",
            "sample_scale": "177 participants, 2.59M sessions (25 weeks)",
            "captures_dom_ime_composition": False,
            "captures_suggestion_bar": False,
            "censoring_or_privacy_blocker": "private_irb_qwerty_only_native_app_gap",
            "defense_inference_role": "non_normality_and_age_dispersion_prior",
            "locked_n25_censoring_evidence": "All metrics Shapiro-Wilk p<0.001, age increases latency/variance, IKI<=100ms artifact bound consistent with R21 60+ 755.6 bp right tail",
        },
        {
            "source_id": "roh2025_lab_physical_kbd",
            "citation_or_dataset": "Roh, Kumar, & Ngo (2025, IJCB); Roh & Kumar (2025, ICMLA)",
            "doi_or_url": "https://doi.org/10.1109/ijcb65343.2025.11411145",
            "observation_layer": "lab_desktop_os_key_timing",
            "languages_and_layouts": "Korean desktop physical 2beolsik (lab environment)",
            "age_coverage": "university_students",
            "sample_scale": "69 / 50 participants (email-request only)",
            "captures_dom_ime_composition": False,
            "captures_suggestion_bar": False,
            "censoring_or_privacy_blocker": "no_mobile_no_dom_ime_author_request_prohibited",
            "defense_inference_role": "citation_boundary_contrast_for_trackd_copy_type",
            "locked_n25_censoring_evidence": "Author-request data excluded per zero-request policy; contrasts physical key timing vs browser DOM compositionupdate (SG2)",
        },
        {
            "source_id": "aihub_71560_static_postsubmit_pairs",
            "citation_or_dataset": "AI Hub (2023) Dataset 71560 High-Frequency Interface Error Correction",
            "doi_or_url": "https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71560",
            "observation_layer": "static_post_submission_text_pairs",
            "languages_and_layouts": "Korean post-hoc text pairs (PC/Mobile QWERTY/Cheonjiin, 110k)",
            "age_coverage": "unspecified_static_corpus",
            "sample_scale": "110000 static typo pairs",
            "captures_dom_ime_composition": False,
            "captures_suggestion_bar": False,
            "censoring_or_privacy_blocker": "in_flight_backspace_censoring_and_zero_pii_raw_text_conflict",
            "defense_inference_role": "excluded_from_defense_inference_redteam_typo_only",
            "locked_n25_censoring_evidence": "Clean final submissions R21(755.6bp=3.44x min2b) & R24(Q3 cs=13 on L=6) have edit_distance=0 post-submit despite heavy live DOM edits",
        },
    ]


def compute_locked_n25_censoring_examples() -> list[dict[str, Any]]:
    """Quantify live DOM edit inflation vs post-submission zero edit-distance censoring."""
    examples = [
        {"record_id": "R03_pc_30s_q1", "task": "Q1", "L": 15, "min2b_strokes": 39, "dom_comp_updates": 60, "dom_keydowns": 65},
        {"record_id": "R20_android_50s_q1", "task": "Q1", "L": 12, "min2b_strokes": 30, "dom_comp_updates": 61, "dom_keydowns": 62},
        {"record_id": "R21_android_60plus_q1", "task": "Q1", "L": 9, "min2b_strokes": 22, "dom_comp_updates": 68, "dom_keydowns": 75},
        {"record_id": "R22_android_30s_q3_edit", "task": "Q3", "L": 49, "min2b_strokes": 127, "dom_comp_updates": 315, "dom_keydowns": 344},
        {"record_id": "R24_android_30s_q3_edit", "task": "Q3", "L": 6, "min2b_strokes": 15, "dom_comp_updates": 45, "dom_keydowns": 50},
    ]
    out: list[dict[str, Any]] = []
    for ex in examples:
        inflation = round(ex["dom_comp_updates"] / ex["min2b_strokes"], 2)
        out.append({**ex, "post_submit_edit_distance": 0, "live_dom_to_min2b_ratio": inflation})
    return out


def write_external_typing_taxonomy(out_csv: Path = OUT_TAXONOMY_CSV) -> list[dict[str, Any]]:
    rows = build_external_typing_taxonomy()
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDNAMES, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    written = write_external_typing_taxonomy()
    censor = compute_locked_n25_censoring_examples()
    print(f"Wrote {len(written)} external typing layers -> {OUT_TAXONOMY_CSV.name}")
    for c in censor:
        print(f"  {c['record_id']}: live_dom_cu={c['dom_comp_updates']} vs min2b={c['min2b_strokes']} ({c['live_dom_to_min2b_ratio']}x), post_submit_ed=0")

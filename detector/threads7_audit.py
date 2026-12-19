"""Public channel aggregates only. SurveyGuard-KR LICENSE §1-B / CC BY-NC-ND 4.0."""
import csv
from pathlib import Path

from coh_r30_gate_audit import _normalize_row
from paradata import score_paradata_v2_row, score_paradata_v21_candidate_row

# ID, elapsed seconds, OS, reported layout, Q1/Q2/Q3 tuples
# Each tuple holds syllables, composition bp, paste count, keydowns, inputs.
LOCKED_THREADS7_RECORDS = (
    ("P1", 56, "ios", "unknown", (2,0,0,5,9), (18,0,1,0,1), (11,0,0,51,83)),
    ("P2", 88, "android", "q", (17,405.9,0,76,76), (18,0,0,1,1), (18,538.9,0,125,118)),
    ("P3", 48, "android", "unknown", (11,227.3,0,28,28), (18,0,0,1,1), (20,65,0,13,13)),
    ("P4", 43, "ios", "q", (2,0,0,4,7), (18,0,1,2,3), (6,0,0,0,5)),
    ("P5", 83, "android", "c", (25,548,0,168,153), (18,0,0,1,1), (11,45.5,0,5,5)),
    ("P6", 69, "android", "moakey", (9,400,0,37,37), (18,0,0,1,1), (15,353.3,0,60,60)),
    ("P7", 70, "ios", "q", (3,0,0,7,12), (18,0,1,0,1), (8,0,0,40,65)),
)


def audit():
    for pid, seconds, os, layout, *tasks in LOCKED_THREADS7_RECORDS:
        for i, (h, bp, paste, kd, inputs) in enumerate(tasks, 1):
            data = dict(elapsed_ms=seconds*1000, touch_session=1, hangul_cnt=h,
                        ime_comp_bp=bp, paste_count=paste, keydown_total=kd,
                        input_events=inputs, voice_dictation=0, beforeinput_dictation_trusted=0)
            row = _normalize_row(dict(data, ua_ios_webkit=int(os == "ios")))
            old = score_paradata_v2_row(row)
            new = score_paradata_v21_candidate_row(row)
            yield dict(source="threads", pid=pid, os=os, layout=layout, task=f"Q{i}",
                       **data, sg20=old["sig_sg2_all"], bulk=new["sig_bulk_paste_or_fill"],
                       ime21=new["sig_ime_bypass_v21"], sg21=new["sig_sg21_all"])


if __name__ == "__main__":
    rows = list(audit())
    with Path(__file__).with_name("threads7_cohort_sg21_audit.csv").open(
            "w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

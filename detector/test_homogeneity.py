"""Unit tests for Korean short-text character 3-gram cohort homogeneity detector."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from homogeneity import analyze_cohort_homogeneity  # noqa: E402


class CohortHomogeneityTests(unittest.TestCase):
    def test_exempts_brief_boilerplate_and_flags_mode_collapse_cluster(self) -> None:
        rows = [
            {"id": "h1", "cohort": "campus", "q4": "없음", "q5": "잘 모르겠음"},
            {"id": "h2", "cohort": "campus", "q4": "없음", "q5": "잘 모르겠음"},
            {"id": "h3", "cohort": "campus", "q4": "없음", "q5": "잘 모르겠음"},
            {"id": "h4", "cohort": "campus", "q4": "2층 열람실 콘센트가 더 많았으면 함", "q5": "드론 배달은 처음 들어봄"},
            {"id": "h5", "cohort": "campus", "q4": "주말 마감 시간 조금만 늦춰주면 좋겠네요", "q5": "처음 듣는 사업이라 판단 어렵습니다"},
            {"id": "b1", "cohort": "panel", "q4": "자료실이 조용하고 깔끔해서 좋았음", "q5": "처음 들어봐서 잘 모르겠어요"},
            {"id": "b2", "cohort": "panel", "q4": "자료실이 조용하고 책이 많아서 좋았음", "q5": "처음 들어봐서 잘 모르겠어요"},
            {"id": "b3", "cohort": "panel", "q4": "자료실이 조용하고 쾌적해서 좋았음", "q5": "처음 들어봐서 잘 모르겠어요"},
        ]
        res = analyze_cohort_homogeneity(rows, ["q4", "q5"], cohort_col="cohort")
        by_id = {rows[i]["id"]: res[i] for i in range(len(rows))}

        for hid in ("h1", "h2", "h3"):
            self.assertEqual(by_id[hid]["exempt_non_answer"], 1)
            self.assertEqual(by_id[hid]["homogeneity_flagged"], 0)
        for hid in ("h4", "h5"):
            self.assertEqual(by_id[hid]["homogeneity_flagged"], 0)

        for bid in ("b1", "b2", "b3"):
            self.assertEqual(by_id[bid]["homogeneity_flagged"], 1)
            self.assertEqual(by_id[bid]["cluster_size"], 3)
            self.assertGreaterEqual(by_id[bid]["neighbor_count"], 2)


if __name__ == "__main__":
    unittest.main()

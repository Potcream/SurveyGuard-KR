"""Korean cohort short-text character 3-gram Jaccard homogeneity detector (Copy-Type defense)."""

from __future__ import annotations

import re
from typing import Any, Iterable
import unicodedata

NON_ALNUM_HANGUL_RE = re.compile(r"[^0-9A-Za-z가-힣]+")
ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200d\ufeff]")

DEFAULT_NON_ANSWERS: frozenset[str] = frozenset(
    {
        "없음",
        "없습니다",
        "없어요",
        "딱히없음",
        "별도없음",
        "특이사항없음",
        "해당없음",
        "모름",
        "잘모름",
        "잘모르겠음",
        "잘모르겠습니다",
        "모르겠음",
        "모르겠어요",
        "모르겠습니다",
        "기억안남",
        "기억나지않음",
        "기억나지않습니다",
        "무응답",
    }
)


def normalize_open_text(text: str) -> str:
    """Strip zero-width characters first, normalize Unicode NFC, then keep Korean/alphanumeric chars."""
    stripped = ZERO_WIDTH_RE.sub("", text or "")
    cleaned = unicodedata.normalize("NFC", stripped)
    return NON_ALNUM_HANGUL_RE.sub("", cleaned.lower())


def char_trigrams(text: str) -> set[str]:
    """Return character 3-grams of normalized Korean/alphanumeric text."""
    norm = normalize_open_text(text)
    if not norm:
        return set()
    if len(norm) < 3:
        return {norm}
    return {norm[i : i + 3] for i in range(len(norm) - 2)}


def jaccard_similarity(a: set[str], b: set[str]) -> float:
    """Compute Jaccard similarity between two trigram sets."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _is_non_answer(norms: list[str], combined_norm: str, min_norm_chars: int) -> bool:
    if len(combined_norm) < min_norm_chars:
        return True
    if combined_norm in DEFAULT_NON_ANSWERS:
        return True
    if norms and all((not n or n in DEFAULT_NON_ANSWERS or len(n) <= 2) for n in norms):
        return True
    return False


def analyze_cohort_homogeneity(
    rows: list[dict],
    text_cols: Iterable[str],
    *,
    cohort_col: str | None = None,
    jaccard_threshold: float = 0.28,
    min_norm_chars: int = 10,
    min_neighbors: int = 2,
) -> list[dict]:
    """Detect within-cohort short-text convergence via character 3-gram Jaccard.

    Short responses (<min_norm_chars) and standard Korean non-answers ('없음', '모름', etc.)
    are exempted to avoid false-positive clustering on legitimate brief skips.
    """
    cols = [c for c in text_cols if c]
    n_rows = len(rows)
    if n_rows == 0 or not cols:
        return [
            {
                "homogeneity_flagged": 0,
                "max_jaccard": 0.0,
                "neighbor_count": 0,
                "cluster_size": 0,
                "cluster_id": "",
                "cohort_group": str((r.get(cohort_col) or "all") if cohort_col else "all"),
                "exempt_non_answer": 1,
            }
            for r in rows
        ]

    prep: list[dict] = []
    buckets: dict[str, list[int]] = {}
    for idx, row in enumerate(rows):
        field_norms = [normalize_open_text(str(row.get(c) or "")) for c in cols]
        combined_raw = " ".join(str(row.get(c) or "").strip() for c in cols if str(row.get(c) or "").strip())
        combined_norm = "".join(field_norms)
        exempt = _is_non_answer(field_norms, combined_norm, min_norm_chars)
        grams: set[str] = set()
        if not exempt:
            for c_idx, fn in enumerate(field_norms):
                if len(fn) >= 3 and fn not in DEFAULT_NON_ANSWERS:
                    # Tag field index so multi-column responses compare each prompt's phrasing separately
                    grams.update(f"{c_idx}:{fn[k : k + 3]}" for k in range(len(fn) - 2))
            if not grams:
                grams = char_trigrams(combined_raw)
        grp = str(row.get(cohort_col) or "all").strip() if cohort_col else "all"
        if not grp:
            grp = "all"
        prep.append({"exempt": exempt, "grams": grams, "group": grp})
        buckets.setdefault(grp, []).append(idx)

    out = [
        {
            "homogeneity_flagged": 0,
            "max_jaccard": 0.0,
            "neighbor_count": 0,
            "cluster_size": 0,
            "cluster_id": "",
            "cohort_group": prep[i]["group"],
            "exempt_non_answer": 1 if prep[i]["exempt"] else 0,
        }
        for i in range(n_rows)
    ]

    cluster_seq = 0
    for grp, idxs in buckets.items():
        active = [i for i in idxs if not prep[i]["exempt"] and prep[i]["grams"]]
        adj: dict[int, set[int]] = {i: set() for i in active}
        max_sim: dict[int, float] = {i: 0.0 for i in active}

        for pos_a in range(len(active)):
            ia = active[pos_a]
            ga = prep[ia]["grams"]
            for pos_b in range(pos_a + 1, len(active)):
                ib = active[pos_b]
                sim = jaccard_similarity(ga, prep[ib]["grams"])
                if sim > max_sim[ia]:
                    max_sim[ia] = sim
                if sim > max_sim[ib]:
                    max_sim[ib] = sim
                if sim >= jaccard_threshold:
                    adj[ia].add(ib)
                    adj[ib].add(ia)

        # Connected components over similarity edges among rows meeting neighbor floor
        visited: set[int] = set()
        for i in active:
            nc = len(adj[i])
            out[i]["max_jaccard"] = round(max_sim[i], 4)
            out[i]["neighbor_count"] = nc
            if nc < min_neighbors:
                continue
            out[i]["homogeneity_flagged"] = 1

        for i in active:
            if out[i]["homogeneity_flagged"] != 1 or i in visited:
                continue
            comp: list[int] = []
            stack = [i]
            visited.add(i)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for nxt in adj[cur]:
                    if out[nxt]["homogeneity_flagged"] == 1 and nxt not in visited:
                        visited.add(nxt)
                        stack.append(nxt)
            cluster_seq += 1
            cid = f"{grp}#C{cluster_seq}"
            for member in comp:
                out[member]["cluster_size"] = len(comp)
                out[member]["cluster_id"] = cid

    return out

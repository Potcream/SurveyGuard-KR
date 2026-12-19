"""COPY-R1 descriptive fields only. SurveyGuard-KR LICENSE §1-B / CC BY-NC-ND 4.0."""
import json

PROMPTS = (
    "창밖에 핀 노란 꽃 위로 참새가 뛰었어요",
    "빨간 우산을 쓴 아이가 공원 쪽으로 뛰어요",
    "넓은 뜰에 놓인 화분 위로 빗방울이 떨어졌어요",
)


def counts(text):
    codes = [ord(ch) - 0xAC00 for ch in text if "가" <= ch <= "힣"]
    return (len(codes), sum(c % 28 != 0 for c in codes),
            sum(c // 588 in (1, 4, 8, 10, 13) for c in codes),
            sum(c % 28 in (2, 20) for c in codes),
            sum(c // 28 % 21 in (9, 10, 11, 14, 15, 16, 19) for c in codes),
            sum(c % 28 in (3, 5, 6, 9, 10, 11, 12, 13, 14, 15, 18) for c in codes),
            text.count(" "), len(text) - len(codes) - text.count(" "))


def read_copy(row):
    """Read a sheet row or decoded payload. None denotes unavailable data."""
    def number(value):
        return value if type(value) is int and value >= 0 else None

    payload = row
    if row.get("payload_json"):
        try:
            payload = json.loads(row["payload_json"])
        except (ValueError, TypeError):
            payload = {}
    if not isinstance(payload, dict):
        payload = {}
    total = number(payload.get("durationMs", row.get("elapsed_ms")))
    version = payload.get("form_version", row.get("form_version"))
    if version in (None, ""):
        return "legacy", None, total
    if version != "copy-r1":
        return "unknown", None, None
    metrics = payload.get("metrics")
    copy = metrics.get("q1b") if isinstance(metrics, dict) else None
    if not isinstance(copy, dict):
        return version, None, None
    focus = number(copy.get("focusMs"))
    adjusted = total - focus if None not in (total, focus) and focus <= total else None
    return version, number(copy.get("editDistance")), adjusted

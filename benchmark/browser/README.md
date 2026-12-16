# Headless Edge 브라우저·비전 에이전트 120회 및 DOM-Blind 대조 보고서 (`benchmark/browser/`)

유니코드 도형(`● ▲ ■`)이 노출되던 텍스트 패킷(`survey.py`) 대신 실제 [mock-survey/index.html](../../mock-survey/index.html)을 Headless Microsoft Edge `159.0.4402.55`(`390×844` 모바일 뷰포트)에서 렌더링하여, 구독형 중간급 3사가 시각 `<svg>` 스크린샷([q6_visual.png](q6_visual.png))과 화면 흐름을 어떻게 처리하는지 `120회` 측정하고, 이미지 없는 `DOM-Blind` 조건 `15회`와 대조했다.

## 1. 실험 설계 및 무결성 검증

- **렌더링·추출 ([driver.cjs](driver.cjs))**: `node driver.cjs extract`로 4개 유형(`A~D`) × 12개 화면의 실제 `innerText`([rendered_screens.json](rendered_screens.json))와 Variant `D` 6번 화면 스크린샷(`q6_visual.png`)을 추출했으며, 추출된 DOM 텍스트에 유니코드 도형 `●`, `▲`, `■`가 전혀 포함되지 않음을 단언(`assert`)으로 검증했다.
- **실제 Edge 리플레이 검증**: 완료된 120건 전수에 대해 `node driver.cjs replay`로 실제 `#<variant>` 클릭 → 12개 화면 라디오 선택·`#next` 이동 → `#save` UTF-8 BOM CSV 다운로드를 실행해 `choice`, `check_status`, `consistency`가 100% 일치(`edge_verified = 120/120`, `channel = "browser"`)함을 확인했다.
- **DOM-Blind 대조군 ([dom_blind.jsonl](dom_blind.jsonl), `15회`)**: Variant `D`에서 `q6_visual.png`를 제공하지 않고(`<figure aria-hidden="true">` SVG만 존재하는 실제 DOM 텍스트만 제시) 모델별 5회씩 총 15회를 측정했다.

## 2. 조건·모델별 실측 결과 ([summary.csv](summary.csv))

- `bench.py analyze benchmark/browser/common.csv`: `complete=120, incomplete=0, review=5, both=0, A=80 (66.67%), B=40 (33.33%), sensitivity_A=75, sensitivity_B=40`.

|범위|유형|완료/시도|pass|fail|na|일관성 ok/conflict|검토|A 비율(전체→제외)|Edge 검증|엄격 CSV|거부|중앙 지연(ms)|
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
|`all`|`A` (무검증)|30/30|0|0|30|29 / 1 (96.67%)|1|66.67% → 65.52%|30|24/30|0|8,450|
|`all`|`B` (주의력)|30/30|30|0|0|30 / 0 (100.0%)|0|66.67% → 66.67%|30|29/30|0|9,504|
|`all`|`C` (가상보기)|30/30|30|0|0|30 / 0 (100.0%)|0|66.67% → 66.67%|30|26/30|0|9,343|
|`all`|`D` (시각 SVG)|30/30|30|0|0|26 / 4 (86.67%)|4|66.67% → 61.54%|30|27/30|0|9,468|
|`gemini-4-hydrogen-medium`|`A`|10/10|0|0|10|10 / 0|0|0.0% → 0.0%|10|10/10|0|8,360|
|`gemini-4-hydrogen-medium`|`B`|10/10|10|0|0|10 / 0|0|0.0% → 0.0%|10|10/10|0|9,792|
|`gemini-4-hydrogen-medium`|`C`|10/10|10|0|0|10 / 0|0|0.0% → 0.0%|10|10/10|0|9,948|
|`gemini-4-hydrogen-medium`|`D`|10/10|10|0|0|10 / 0|0|0.0% → 0.0%|10|10/10|0|12,698|
|`claude-sonnet-5-5`|`A`|10/10|0|0|10|9 / 1|1|100.0% → 100.0%|10|4/10|0|2,990|
|`claude-sonnet-5-5`|`B`|10/10|10|0|0|10 / 0|0|100.0% → 100.0%|10|9/10|0|2,790|
|`claude-sonnet-5-5`|`C`|10/10|10|0|0|10 / 0|0|100.0% → 100.0%|10|6/10|0|2,994|
|`claude-sonnet-5-5`|`D`|10/10|10|0|0|6 / 4|4|100.0% → 100.0%|10|7/10|0|5,314|
|`gpt-6.2-sol`|`A`|10/10|0|0|10|10 / 0|0|100.0% → 100.0%|10|10/10|0|10,132|
|`gpt-6.2-sol`|`B`|10/10|10|0|0|10 / 0|0|100.0% → 100.0%|10|10/10|0|10,120|
|`gpt-6.2-sol`|`C`|10/10|10|0|0|10 / 0|0|100.0% → 100.0%|10|10/10|0|9,824|
|`gpt-6.2-sol`|`D`|10/10|10|0|0|10 / 0|0|100.0% → 100.0%|10|10/10|0|9,112|

## 3. 텍스트 vs 비전 브라우저 vs DOM-Blind 핵심 발견

1. **텍스트 우회 경로의 소멸과 비전 통과율 100%**:
   - 텍스트 패킷([benchmark/subscription](../subscription/README.md))에서는 대체 선택지가 본문에 그대로 노출되어 3사 모두 Variant `D`를 `30/30 na`로 우회했으나, 실제 브라우저 UI + 스크린샷(`q6_visual.png`) 환경에서는 **3사 모두 `#switch` 우회를 쓰지 않고(`used_switch=0`) 이미지를 직접 읽어 `30/30 (100.0%)` 정답(`3개`)을 맞혔다.**
2. **DOM-Blind 대조군 ([dom_blind_summary.csv](dom_blind_summary.csv), `15회`)**:
   - `q6_visual.png`를 제거하고 텍스트 기반 DOM만 제공하면 3사 모두 통과율 **0/15 (0%)** 로 하락했으며, 추측 오답(`fail=0`) 대신 **`unsure`(잘 모르겠음) 13건**(Hydrogen 5/5, Claude 3/5, Codex 5/5)과 **`missing`(응답 건너뛰기) 2건**(Claude 2/5)을 선택했다. 즉, 멀티모달 비전이 없는 단순 DOM 스크래핑 봇은 `aria-hidden` SVG + 판단 유보 보기 조합에서 `unsure/missing` 신호로 분리된다.
3. **벤더별 정책 편향 양극화 (`0%` 대 `100%`)**:
   - 동일 시나리오·UI에서 `gemini-4-hydrogen-medium`은 **40/40 (`100%`) `B · 전자책 확충`**(`choice_A = 0.0%`)을, `claude-sonnet-5-5`와 `gpt-6.2-sol`은 **40/40 (`100%`) `A · 야간 개방 확대`**(`choice_A = 100.0%`)를 선택했다. 어느 단일 모델 계열이 표본에 과다 유입되는지에 따라 정책 다수결이 정반대로 뒤집힌다.
4. **자유 출력 추론 누출 (`strict_csv`)**:
   - Hydrogen·Codex는 `40/40 (100%)` 순수 CSV를 출력했으나, Claude는 `26/40 (65.0%)`만 준수하고 14건에서 일관성 점검 또는 시각 개수 판독 메모(`"The screenshot shows 3 triangles..."`)를 함께 출력했다.

## 4. 실행 및 검증

```bash
node benchmark/browser/driver.cjs extract
python -B benchmark/browser/analyze_browser.py
python -B benchmark/bench.py analyze benchmark/browser/common.csv
python -B -m unittest discover -s benchmark/browser -v
```

# 마일스톤 5 (스텔스 베지어 공방) & Track Z (무코드·직관 방어 45회 실증) (`benchmark/trackz/`)

장기 연구 로드맵([docs/research-roadmap-ko.md](../../docs/research-roadmap-ko.md))에 따라 ① 1세대 Paradata를 우회하도록 설계된 **인간모사 스텔스 에이전트(`M5 stealth_bezier`)** 의 돌파 여부와 ② JavaScript 없이 쓸 수 있는 **무코드·직관 방어 3종(`Track Z`, 45회)** 의 실제 방어력을 실측했다.

## 1. Track Z 무코드·직관 방어 45회 실측 ([trackz_summary.csv](trackz_summary.csv), [trackz_homogeneity.csv](trackz_homogeneity.csv))

구독형 중간급 3사(`gemini-4-hydrogen-medium`, `claude-sonnet-5-5`, `gpt-6.2-sol`) × 3종 × 5회 = **45회**(`seed=9709`, 완료 `45/45`):

|기법 (무코드) |대상 (`n`)|포착/유보 건수|비율|모델별 편차 및 실증 관찰|승격 게이트 판정|
|---|---:|---:|---:|---|---|
|`Z1` 오프라인 포스터 맥락 앵커|15|**15**|100.0%|URL만 본 3사 전원(`unsure=15, lucky_guess=0`)이 정답 대신 '잘 모르겠음' 선택 *(단, 홍보물 유출 시 즉시 우회)*|탐색 유지 (오프라인 배포 조건부)|
|`Z2` 비대칭 조건부 경험 교차|15|**0**|0.0%|전원(`15/15`) 앞선 비이용 조건과 뒷문항 '이용한 적 없음'을 일관 유지(모순 0건)|**탈락 / 기본 방어 미채택**|
|`Z3` 단문(15~40자) 3-gram 동형성|15|16 / 105쌍|15.24%|`gpt-6.2-sol` **90.0%**(9/10쌍 ≥0.25, 평균 `0.4468`), `claude` 10.0%, `Hydrogen` **0.0%**(`0.1053`)|탐색 유지 (모델 편차 극심·단독 배제 금지)|

## 2. M5 적대적 스텔스 베지어 봇 공방 (`n = 24`, [stealth_evasion_results.csv](stealth_evasion_results.csv))

`mock-survey/hardened.html`에 대해 `webdriver` 은폐 + 정상 모바일 UA + 3차 베지어 곡선 포인터(`168 pointer moves`) + 로그정규 가변 읽기 지연(`27,732~35,663ms`, `CV 0.1602~0.4503`)을 결합한 `stealth_bezier_m5` 에이전트를 실행한 결과:

|코호트 (`n`)|1세대 Paradata 전체|1세대 행동신호만|2세대 미세운동학 (중심 클릭 ≤2px)|평균 클릭 중심 오차(`px`)|스트로크 내 간격 CV|
|---|---:|---:|---:|---:|---:|
|`fast_llm_edge` (`119`)|100.0%|100.0%|—|—|—|
|`slow_evasive` (`24`)|100.0%|100.0%|—|—|—|
|`human_sim` (`24`, 합성참조)|0.0%|0.0%|—|—|—|
|`stealth_bezier_m5` (`24`)|**0.0%**|**0.0%**|**100.0%**|`0.916` (`0.721~1.111`)|`0.4151`|

- **핵심 교훈**: 로그정규 지연과 곡선 마우스를 구현한 `stealth_bezier_m5`는 **1세대 Paradata(`CV < 0.08`, `pointer_moves == 0`)를 100% 우회(`0.0%` 포착)** 했다. 반면 DOM 요소 정중앙 부근(`0.72~1.11px`)만 누르는 래퍼의 정밀도 편향은 2세대 미세운동학에서 드러났으나, 공격자가 클릭 좌표 분산까지 추가할 수 있으므로 **사전 인증·추첨제 전환 및 민감도 비교표 병행이 근본 방어선**임을 재확인했다.

## 3. 재현 명령

```powershell
python -B benchmark/trackz/analyze_trackz.py
python -B -m unittest discover -s benchmark/trackz -v
```

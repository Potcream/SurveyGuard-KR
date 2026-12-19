# 다중 신호 응답 품질·급증 점검기 및 교차 일반화 평가 (`detector/`)

`SurveyGuard-KR` 공통 CSV·상세 응답 CSV(`answers.csv`)에 대한 5종 품질·급증 신호(`detect.py`), 3계층 360회 포착 한계·정밀도 시뮬레이션·LOMO 교차 일반화(`evaluate.py`), 그리고 **마일스톤 3 변형 인지함정 + 브라우저 행동·기기 로그(Paradata) 탐지기(`paradata.py`)** 를 제공한다.

## 1. 5종 품질·급증 신호 정의 (`detect.py`)

|신호명|산출 조건|비고|
|---|---|---|
|`sig_check_fail`|완료 응답 중 `check_status == "fail"`|주의력·가상보기·시각 확인 오답|
|`sig_consistency_conflict`|완료 응답 중 `consistency == "conflict"`|7번–11번 역순 예산 선택 불일치|
|`sig_speed_flag`|`(finished_at - started_at) < 15s` (`channel != "text"` 기본)|텍스트 배치 생성 속도와 브라우저 완료 시간을 분리|
|`sig_straightlining`|12문항 1-기반 선택 인덱스 최장 연속 동일 길이 `longstring >= 5`|`cran/careless` 직선응답 지표 차용|
|`sig_hourly_surge`|시작 시각(KST 시)별 빈도가 24시간 평균의 `2.0배` 초과|단일 시간대 집중 실험 코호트에서는 `--no-surge`로 분리|

- 위험 등급: `0개` → `clean`, `1개` → `watch`, `2개 이상` → `high_priority_review` (오답·신호는 검토 우선순위 표시용이며 AI 단정·자동 배제에 사용하지 않음).
- 합성 자료 검증: `datasets/survey.csv`(1,000건) 실행 시 완료 `960`, 12시 유입 급증 `233건`이 Excel 대조값([spreadsheet/README.md](../spreadsheet/README.md))과 정확히 일치한다.

## 2. 3계층 360회 실측 포착률 비교 ([tier_comparison.csv](tier_comparison.csv))

|계층 (`120회` 각)|완료|확인 오답률|일관성 충돌|속도(`<15s`)|직선응답(`>=5`)|복합 1개+ 포착|`high_priority` (`2+`)|평균 최장연속|전체 A → 클린 A (`Δ`)|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|`tier1_local_0.5b` (GGUF 문법제약)|120|28.33%|36.67%|0.0% (분리)|3.33%|**55.83%**|11.67%|2.05|61.67% → 64.15% (`+2.48%p`)|
|`tier2_sub_text` (구독 자유출력)|120|0.00%|4.17%|0.0% (분리)|6.67%|**8.33%**|2.50%|3.22|65.00% → 64.55% (`-0.45%p`)|
|`tier3_sub_browser` (Edge+비전)|120|0.00%|4.17%|89.17%|4.17%|**89.17%**|8.33%|3.13|66.67% → 76.92% (`+10.25%p`)|

## 3. 오염률·정상 인간 오탐률별 정밀도 및 오탐 부담 ([precision_burden_simulation.csv](precision_burden_simulation.csv))

인간 오탐률 가정 `{2.4% (Zhang et al., 2026), 4.1% (Affonso, 2026), 7.2% (n=40 무오탐 95% 상한)}`과 1,000명당 오염률 `{1%, 5%, 10%, 20%, 40%}` 조합 시(Altman & Bland, 1994 예측치 정식):

- **`tier2_sub_text` (`recall 8.33%`) 기준 1% 오염(10명 AI)에서**: 인간 오탐이 `2.4%`만 되어도 검토 열 `24.6명` 중 실제 AI는 `0.8명`(**정밀도 `3.39%`**, 억울한 정상 응답 표시 `23.8명`), 오탐률 `7.2%`에서는 정밀도 `1.16%`(`0.8` AI 대 `71.3` 정상 시민 표시)로 급락한다.
- **`tier1_local_0.5b` (`recall 55.83%`) 기준 5% 오염에서도**: 인간 오탐 `4.1%` 시 정밀도는 `41.75%`(`27.9` AI vs `39.0` 정상 시민 표시)로 과반 이상이 정상 응답이다. **따라서 어떤 계층에서도 자동 제외는 부당하며, 민감도 비교표(`검토 열`)로만 써야 한다.**
- **외부 사례 (`LIT-R7`, 위 시뮬레이션과 별개 연구)**: Li(2026, arXiv:2612.09082)는 설문 주관식 진위 탐지기를 탐지기를 피하도록 강화학습한 공격 모델에 대어, 고정 탐지기가 오탐률 1%에서 포착률 `0.008`, 봇 비율 10% 가정 정밀도 `0.08`에 그쳤다고 보고했다(4.2절, Table 1). 위 표의 수치를 바꾸는 근거가 아니라, 저오염에서 정밀도가 무너진다는 같은 논지를 다른 탐지 신호(텍스트)에서 확인한 참고 사례다([references-ko.md](../docs/references-ko.md) 5절).

## 4. Leave-One-Model-Out 교차 일반화 ([leave_one_model_out.csv](leave_one_model_out.csv), 6종 모델 360회)

|제외(Hold-out) 모델|표본 수|나머지 포착률|제외 모델 포착률|일반화 격차(`Δ`)|제외 모델 `A` 선택률|제외 시 풀 `A` 변화(`Δ`)|
|---|---:|---:|---:|---:|---:|---:|
|`SmolLM2-360M-Instruct-GGUF`|40|50.31%|57.50%|`+7.19%p`|65.0%|`-0.06%p`|
|`Qwen2-0.5B-Instruct-GGUF`|40|51.56%|47.50%|`-4.06%p`|55.0%|`+1.18%p`|
|`Qwen2.5-0.5B-Instruct-GGUF`|40|49.69%|62.50%|`+12.81%p`|65.0%|`-0.06%p`|
|`claude-sonnet-5-5`|80|48.21%|61.25%|`+13.04%p`|95.0%|`-8.73%p`|
|`gemini-4-hydrogen-medium`|80|52.50%|46.25%|`-6.25%p`|2.5%|`+17.70%p`|
|`gpt-6.2-sol`|80|54.64%|38.75%|`-15.89%p`|100.0%|`-10.15%p`|

## 5. 마일스톤 3 Paradata · 저속 우회 봇 탐지기 (`paradata.py`)

[benchmark/defense/paradata.csv](../benchmark/defense/paradata.csv) 167행 평가 결과 (`flat_cv_threshold = 0.08`):

- `sig_env`: `webdriver == 1 || ua_headless == 1 || device_mismatch == 1`
- `sig_pointer`: `(pointer_moves == 0 && used_switch == 0) || zero_coord_clicks > 0 || paste_count > 0`
- `sig_cadence`: `min_screen_ms < 350 || elapsed_ms < 15000 || (cv_screen_ms < 0.08 && elapsed_ms < 35000)`
- `#switch` 접근성 전환은 오탐·처벌 신호와 분리된 감사 열(`na_switch_audit`)로만 기록한다.
- 결과([evasion_comparison.csv](../benchmark/defense/evasion_comparison.csv)): `fast_llm_edge` (`n=119`) 및 1.5초/화면 고정 지연으로 15초 기준을 회피한 `slow_evasive` (`n=24`) 모두 행동 신호만으로도 `100.0%` 포착된 반면, `human_sim` 합성 대조군(`n=24`)은 `0.0%`를 기록했다. (모바일 터치·키보드 전용 실사용자에 대한 오탐 교정은 비공개 분리 보관된 IRB 프로토콜에 따른 후속 인체 기준선 과제다.)

## 6. 확장 탐지·감사 모듈 (R2~R7 · Track B/D · LIT · SS)

기본 규칙(`detect.py`, `paradata.py`) 외에 통합 후속 연구에서 검증된 모듈들이 `detector/`에 포함되어 있습니다.

| 모듈 | 역할 및 주요 산출물 | 관련 테스트 |
|---|---|---|
| `homogeneity.py` | 한글 제로폭(`ZERO_WIDTH`) 제거 + NFC/NFD 자모 정규화 3-gram 동형성(Copy-Type 대응) | `test_homogeneity.py` |
| `closed_ended_psychometrics.py` | 객관식 직선응답(`BG9`)·Mahalanobis/IRV/EO/SC·반사실 오탐 검증 | `test_closed_ended_psychometrics.py` |
| `literature_synthesis_and_ppv.py` | 선행연구(Westwood/Zhang/Affonso) 기저율·PPV 곡선 및 `12/17` `n=21/25`·`12/18 오전` `n=26`·`12/18 밤 기준` 누적 `n=30`(`n_indep=27`) PPV 감사 | `test_literature_synthesis_and_ppv.py` |
| `coh_r30_gate_audit.py` | `COH-R30`/`COH-R30b` 실인간 30건 게이트 · 무-`paste` `bulk_paste_max_keydown(0/1/2)` 스윕(기본값 `2` 적용) · Edge+CDP 단문·음성 겹침 모사 · `R28` 제외 민감도 | `test_coh_r30_gate_audit.py` |
| `multilayer_matrix.py` | 전 트랙(`SG1/SG2/SG2.1-candidate/Track B/D`) 52개 시나리오 다층 커버리지 행렬 | `test_multilayer.py` |
| `external_typing_taxonomy.py` | 외부 문헌·공개 데이터(`Moon et al., 2025`, Aalto `Typing37K`/`ITE`, AI Hub 배제) 계층 분류 | `test_external_typing_taxonomy.py` |
| `suggestion_bar_tail.py` | 모바일 추천단어 바·자동교정 KSPC 하한 꼬리(특히 iOS 단답 `L<=10`) 반과적합 스트레스 분석 | `test_suggestion_bar_tail.py` |
| `small_sample_inference.py` | `12/17` `n=25`(`n_indep=22`) 구조적 0 분리·자판 오프셋·비정규 노출량·`"잘 모름"` 잠재혼합 추론 & `12/18 밤 기준` `LOCKED_N30_RECORDS`(`n_indep=27`) 기준선 | `test_small_sample_inference.py` |
| `conformal_and_r4_planner.py` | 가중/Mondrian 컨포멀 vs Wilks(`n>=59`) 벽, 국립국어원 2021 모바일 자판 층 가중(천지인 `25~45%` 격자) & `R4` 계산기 | `test_conformal_and_r4_planner.py` |
| `kbd_layout_inference.py` | 원문 없는 현행 집계 필드 기반 천지인 vs 2벌식 자판 추정 반증 시험(`H-KBD1c` 기각, `KBD-P1`, `n=30` 유지) | `test_kbd_layout_inference.py` |
| CUA·접근성·Track B 감사 | `SG2.1-candidate` Red-Team(R2), `(0,0)` 키보드·스크린리더(R5), M5 운동학(R6), Track B 하드닝/앙상블(`TB-R3` 플랫폼 감사는 `auditor/`) | `test_r2_redteam.py`, `test_r5_a11y.py`, `test_r6_kinematics.py`, `test_tb1_hardened_cua.py`, `test_tb2_collateral.py`, `test_tb4_ensemble.py`, `test_tb5_synthesis.py`, `test_ss5_campaign_integrity.py` |

## 7. 실행 및 검증

```bash
python -B detector/detect.py datasets/survey.csv
python -B detector/evaluate.py
python -B detector/paradata.py benchmark/defense/paradata.csv
python -B -m unittest discover -s detector -v
```

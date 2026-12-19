# "기록만" (Record-Only) 자체 기준선 운용 모드 설계 메모 (`KBD-R1`)

> 본 문서는 `KBD-R1` 설계 메모를 바탕으로 `REC-R1` 라운드에서 `toolkit/surveyguard_cli.py record-only` 및 `toolkit/studio.html` 4번 탭(`4. 기록만(Record-Only) OS 기준선`)에 구현되었다. 기존 `SG2.0` 규칙 승격은 층당 실측 표본(`n >= 30~59`) 확보 전까지 보류 유지한다.

## 1. 배경: 왜 자판 추정 없이 OS·엔진 층만 쓰는가 (`KBD-P1` 귀결)

`KBD-R1` 가설 시험(`H-KBD1c`)에서 현재 Zero-PII 수집 필드(`compositionStart/Update/End`, `keydown`, `input`, `hangulSyllables`)만으로 원문 없이 천지인 대 2벌식(쿼티)을 사후 분류하려 했으나 **기각**되었다([kbd_layout_inference_audit.csv](../detector/kbd_layout_inference_audit.csv), [kbd_layout_cdp_probe.csv](../detector/kbd_layout_cdp_probe.csv)).

1. **iOS WebKit 조합 0 (`15/15`)**: 실측 아이폰 15건(`2벌식`·`나랏글`·`잘 모름`)과 로컬 Edge+CDP 모사 모두 `composition`이 `0`이며 `keydown` 밀도도 자판 간에 겹쳐 iOS 내부 자판 분리가 불가능하다.
2. **문장 복잡도 × 수정/재편집 교락**: 오토마타 구간이 `45.73%` 중첩되고, Edge+CDP 모사에서도 경미 수정 `2벌식`(`425.0 bp` 키다운)과 무오타 `천지인`(`425.0 bp`)이 충돌했다.
3. **실측 비-iOS 순위 역전**: `LOCKED_N26_RECORDS`(`12/18 오전`)에서도 비-iOS 확정 `2벌식`(`n=5`, `265.4~618.2 bp`)과 확정 `천지인`(`n=3`, `330.8~755.6 bp`)이 `58.63%` 겹치며 `12/18` 오전 안드로이드 30대 외부 독립 `2벌식`(`R26`, `618.2 bp`)이 확정 `천지인` 중앙값(`405.9 bp`)을 넘었다(`12/18 밤 기준` `LOCKED_N30_RECORDS`에서도 iOS `17/17` `cu=0`, 천지인 `n=4` 중앙 `369.6 bp` 대비 역전 `2건`·중첩 `58.63%`로 동일 결론 유지).

따라서 "기록만" 모드는 **잠재 자판 층 추정을 버리고, 브라우저·OS 수준에서 즉시 관측 가능한 입력 엔진 층만 사용**한다(자판별 분포 차이는 단측 하한만 보수적으로 관찰하는 방식으로 흡수한다).

---

## 2. 기관 자체 첫 $N_s$건 기준선 적립 구조 (OS 층 + 직교 분리)

### 2-1. 관측 층 및 직교 관찰 버킷 (원문·raw UA 0바이트)

기관이 설문을 열 때 초기 응답을 **자동 판정·배제 없이 기록만** 하며 아래 3개 OS 입력 층과 3개 직교 버킷으로 누적 집계한다.

| 구분 | 기준선 적립 대상 층 | 주 관찰 지표 (단측 하한만 사용, 상한 컷오프 금지) | 비고 |
|---|---|---|---|
| **OS 층 1** | `ios_webkit` (`ua_ios_webkit == 1`) | `keydown_per_syl_bp` | 플랫폼 특성상 `composition=0` 분리; `L<=10` 추천단어 단답 하한(`SS-P1`)은 문항 `10~15음절+` 권고로 완화 |
| **OS 층 2** | `android_ime` (`Android`, non-iOS 터치) | `ime_comp_bp` (`keydown_per_syl_bp` 병기) | 2벌식·천지인·모아키를 풀링하되 **최소 기저 하한(모아키 `114 bp`)을 훼손하지 않는 단측 하한만** 관찰 |
| **OS 층 3** | `desktop_ime` (`Windows` / `macOS` 비터치) | `ime_comp_bp` + 포인터·키보드 채널 | Windows `2벌식` 기준; macOS Safari는 소·중규모 설문에서 표본 희소(`~5%`) 시 기술 요약 전용 |
| **직교 버킷** | 비타이핑·접근성 채널 | `paste / bulk_no_kd`, `voice 0x800 / chunk_dictation_candidate`, `na_switch_audit / trustedKbdClicks` | 타이핑 분포 기준선 분위수 산출에서 별도 분리 표기(단, 행 삭제 금지) |

### 2-2. 층별 최소 $N_s$ 단계 (Clopper-Pearson & Wilks 1941)

각 OS 층 $s$에 실제로 물리적 입력 활동이 관찰된 완료 응답 수 $N_s$(`paste == 0 && bulk_no_kd == 0 && (comp_update > 0 || keydown_total > 0)`와 전체 완료 응답 수 이중 집계)가 쌓이는 단계에 따라 해석 허용 범위를 자동 제한한다([conformal_sample_wall_bounds.csv](../detector/conformal_sample_wall_bounds.csv), [clopper_pearson_ppv_bounds.csv](../detector/clopper_pearson_ppv_bounds.csv)).

| 층별 표본 구간 ($N_s$) | 상태 라벨 | 수리적 근거 (무오탐 0건 가정) | 허용 출력 및 해석 한계 |
|---|---|---|---|
| **$N_s < 19$** | `WARMUP_DESCRIPTIVE` | $p_{\min} = 1/(N_s+1) > 0.05$ (`n=15` 시 $6.25\%$, $U_{0.95}=18.10\%$) | **판정·검토선 산출 불가**. 범위(`min~max`)와 중앙값 기술 요약만 표시 |
| **$19 \le N_s < 59$** | `EXPLORATORY_MONDRIAN` | 주변부 $p_{\min} \le 0.05$ 도달, 단 `Beta(1,19)` 조건부 95% 상한 `14.59%`(`N_s=30`도 $U_{0.95}=9.50\%$, `5%` 오염 최악 PPV `34.87%~35.64%`) | **탐색적 자체 분위수($Q_{0.05}$) 참고선**만 병기, 자동 플래그·배제 절대 금지 |
| **$N_s \ge 59$** | `WILKS95_CALIBRATED` | **Wilks (1941)** $1 - 0.05^{1/N_s} \le 0.05$ (`n=59`에서 `4.951% <= 5.0%` 최초 달성; `5%` 오염 `PPV>=50%` 최소선 `n=56~58`) | 기관 설문 자체 분포 기준 **조건부 95% 신뢰 하한 참고 구간** 개방(단 `1%` 저오염 `PPV>=50%`는 `n=296~306` 필요) |

- **전체 설문 표본 환산 감각**: 목표 OS 비중(`Android 52% · iOS 23% · Windows 20% · macOS 5%`, [conformal_and_r4_planner.py](../detector/conformal_and_r4_planner.py)) 기준, `iOS` 층이 `N_s=19`에 닿으려면 전체 약 `83~100건`, **`N_s=59`에 닿으려면 전체 약 `257~300건`**이 필요하며, `macOS(5%)`는 대규모(`N >= 1,200`) 설문이 아니면 `WARMUP_DESCRIPTIVE`로 남는다.
- **초기 오염 역전 방어 (기준선 오염 방지)**: 설문 개시 직후 봇 급증(surge)이 첫 $N_s$건에 섞여 기준선을 망가뜨리지 않도록, ① **배포 링크 분리(`?src=`) + 입구 본인확인/추첨제**([survey-agency-guide-ko.md](../guides/survey-agency-guide-ko.md))를 선행하고, ② 기준선 테이블은 **전체 완료 행 기준**과 **비-붙여넣기 물리 입력 행(`paste==0 && bulk_no_kd==0`) 기준**을 나란히 출력해 초기 유입 오염을 즉시 눈으로 식별하게 한다(어느 쪽도 행을 삭제하지 않음).

---

## 3. 기관이 보는 출력 명세 (판정·배제 없음, 분포·민감도 전용)

"기록만" 모드는 `AI 여부`나 `합격/탈락` 열을 만들지 않고 아래 두 개의 요약 표만 생성한다.

### 표 A. OS 층별 자체 기준선 준비도 및 입력 분포 요약

완료 여부와 기준선 순서는 결과 문항 선택과 무관하다. 결과 미응답도 층별 전체 n에 포함하고, 결과별 민감도 계산에서만 해당 문항의 공백을 뺀다. 1·2위 격차는 두 빈도 차를 유효 응답 수로 나누어 백분율로 바꾼 뒤 한 번만 반올림한다.

| 열 이름 | 내용 및 규칙 |
|---|---|
| `os_stratum` | `ios_webkit` / `android_ime` / `desktop_ime` |
| `n_all` / `n_active_typing` | 전체 완료 수 대 비-붙여넣기 물리 입력 수(분모 삭제 없음) |
| `calibration_tier` | `WARMUP_DESCRIPTIVE` (`<19`) / `EXPLORATORY_MONDRIAN` (`19~58`) / `WILKS95_CALIBRATED` (`>=59`) |
| `clopper_pearson_u95_pct` | 해당 층 $N_s$에서 오탐 0건 시 단측 95% 상한 $1 - 0.05^{1/N_s}$ |
| `metric_quantiles_bp` | `ios_webkit`는 `keydown_per_syl_bp`, 나머지는 `ime_comp_bp`의 `min / Q05 / Q25 / Q50 / Q75` (`WARMUP`은 `Q05` 미산출) |
| `orthogonal_channel_counts` | `paste_or_bulk_n`, `voice_0x800_n`, `chunk_dictation_cand_n`, `a11y_switch_or_kbd_n` |

### 표 B. 비파괴 3단계 `A / B` 결과 민감도 비교표 (기존 툴킷 호환)

1. **전체 원본(`All`)**: 수집된 응답 `100%` 그대로 집계한 주요 문항 분포·순위·평균.
2. **고우선순위 관찰군 제외 비교(`Excl. High-Priority Watch`)**: `paste/bulk_no_kd`·`sig_env` 등 복수 관찰 신호가 겹친 행만 **시뮬레이션으로** 뺐을 때의 주요 지표 변화량(`Δ`) 및 1·2순위 역전 여부.
3. **전체 관찰군 제외 비교(`Excl. All Watch`)**: 단독 `EXPLORATORY_MONDRIAN` 하한(`Q05` 미만) 또는 `BG9` 코호트 동질성까지 함께 뺐을 때의 변화량(`Δ`) — 두 비교에서 결론이 흔들리지 않으면 그대로 원본 보고, 흔들리면 민감도 폭과 분포를 함께 투명하게 공시한다.

---

## 4. 구현됨: CLI 및 Studio 사용법 · 출력 예시 · 보완 사항 (`REC-R1`)

### 4-1. Python CLI (`toolkit/surveyguard_cli.py record-only`) 사용법 및 출력 파일 3종

Python 3.10+ 표준 라이브러리(`stdlib`)만 사용하여 로컬 CSV(`UTF-8` / `CP949` / Qualtrics 3행 헤더 포함)에서 OS 층별 자체 기준선 준비도와 비파괴 민감도 비교표를 산출한다. 외부 네트워크 요청은 0건이다.

```bash
python -B toolkit/surveyguard_cli.py record-only <csv_path> \
  [--baseline-n N | --baseline-until TIMESTAMP] \
  [--os-col COL] [--token-col COL] \
  [--time-col COL] [--start-col COL] [--end-col COL] \
  [--outcome COL] [--likert COL1,COL2] [--review-col COL] \
  [--out-dir DIR]
```

- **기준선 수집 창 (`--baseline-n N` / `--baseline-until TIMESTAMP`)**:
  - `--baseline-n N`은 **타임스탬프 정렬 없이 CSV 파일 순서 기준** 첫 `N`건의 완료 응답(`complete_rows[:N]`)을 기준선으로 분할하고 이후 행을 후속 구간으로 둔다.
  - `--baseline-until TIMESTAMP`는 지정 시각 이하의 완료 응답을 기준선으로 두며, 타임스탬프 파싱에 실패한 완료 행도 기준선에 포함하고 그 건수를 `baseline_until_unparsed_n`으로 명시 보고한다(타임스탬프 열이 없거나 파싱 가능한 시각이 0건이면 오류로 중단).
  - 두 옵션을 모두 지정하지 않으면 전체 완료 행을 기준선으로 집계한다.
- **컬럼 매핑 옵션**: `--os-col`은 명시적 OS/플랫폼 범주 열을 지정하고(미지정 시 `SG2`·패러데이터 파생 플래그로 추론, raw UA 미사용), `--token-col`은 `SG1`/`SG2` 토큰 열을 지정한다. `--time-col`·`--start-col`·`--end-col`은 시계열 및 소요시간 해석에, `--outcome`·`--likert`는 민감도 비교 대상 문항 지정에, `--review-col`은 사전 산출된 검토 열 기준 비교에 사용한다.
- **입력 가드(금지 열 정규화 차단 & 자유서술·raw UA 결과 문항 차단)**:
  - **정규화 금지 열 가드(`_norm_col_key` / `roNormColKey`)**: 열 이름에서 대소문자·공백·하이픈(`-`)·밑줄(`_`)·점(`.`)·슬래시(`/`)를 정규화해 `User Agent`, `user-agent`, `USER_AGENT`, `Q11_User_Agent`, `raw_ua`, `ua`, `raw_text`, `open_text`, `answers`, `answers_json`, `payload_json`, `telemetry_json`, `click_positions_json` 등 원문·raw UA 열을 자동 무시 및 명시 지정 시 차단한다. 반면 비식별 불리언 파생 플래그인 `ua_ios_webkit`, `ua_headless`는 허용한다.
  - **범주형 자유서술 및 raw UA 결과 문항 차단 가드**: 비수치형 `--outcome` 열(및 비수치 값이 섞인 `--likert` 열)은 **고유 범주 `<= 20`개**, **고유값 비율 `<= 50%`**(비공백 `n >= 10`일 때), **최대 문자열 길이 `<= 40`자**(줄바꿈 `\n`/`\r` 금지, `len >= 10`에서 문장 종결 부호 `[.!?。？！]$` 금지), **raw UA 토큰(`Mozilla/5.0`, `AppleWebKit/`, `Chrome/\d`, `Safari/\d`, `Gecko/\d`, `Edg/\d`) 금지**, **자유서술 헤더 키워드(`자유의견`, `자유서술`, `주관식`, `서술형`, `코멘트`, `opentext`, `freetext`, `comment` 등) 금지**를 모두 통과해야 한다.
  - **설계 근거**: 기존 정상 선택지·리커트 예제(`toolkit/examples/google_forms_sample_export.csv`, `toolkit/examples/qualtrics_sample_export.csv` 등 2~7지 선택지·리커트 문항)는 `<= 20` 범주·`<= 40`자 조건을 여유 있게 통과하며, `Q9_자유의견`이나 평범한 열 이름 `Q9`에 담긴 대부분의 산문·UA 문자열도 CLI 비정상 종료(exit code `2`, 출력 파일 0건 생성) 및 Studio 4번 탭 드롭다운 숨김·실행 차단으로 거부된다. 다만 이 가드는 휴리스틱이므로 응답이 10건 미만이거나 40자 이하·문장부호 없는 짧은 서술이 반복되는 열은 통과할 수 있다. 따라서 결과 문항(`--outcome`)에는 반드시 객관식·리커트 열만 지정하고, 출력물을 외부에 공유하기 전에 `option_shares_json`(과 `top1_option`·`top2_option`)을 직접 확인해야 한다.
- **통일된 `ROUND_HALF_UP` 반올림 및 자기 `Q05` 약 5% 규칙**:
  - **CLI ↔ Studio 반올림 일치**: CLI(`Decimal.quantize(..., ROUND_HALF_UP)`)와 Studio(`roRoundHalfUp`) 모두 Type-7 선형 분위수와 백분율에 동일한 `ROUND_HALF_UP` 규칙을 적용해 부동소수점·짝수 반올림 편차 없이 수치를 정확히 일치시킨다(예: `100 * 1 / 32 = 3.125% -> 3.13%`).
  - **기준선 행에 대한 자기 `Q05` 적용**: `전체 관찰 구간 제외 비교 (Excl. All Observed)`는 후속 행뿐만 아니라 기준선 행에도 각 OS 층의 자체 `Q05` 하한을 함께 적용한다. 따라서 주변부 컨포멀 도달(`주변부 컨포멀 n>=19`) 층에서는 정의상 기준선 활성 타이핑 행의 약 `5%`가 제외 비교 대상에 포함된다(원본 CSV 행 삭제 없음).
- **생성 파일 3종 (`--out-dir` 지정 경로)**:
  1. `record_only_strata.csv`: OS 층별 전체 건수(`baseline_n_all` / `followup_n_all`), 물리적 활성 타이핑 건수(`baseline_n_active_typing` / `followup_n_active_typing`), 준비도 단계(`calibration_tier`) 및 상태 라벨, Clopper-Pearson 단측 95% 상한(`clopper_pearson_u95_pct`), 입력 지표 분위수(`min / Q05 / Q25 / Q50 / Q75 / max`), 직교 채널 건수.
  2. `record_only_sensitivity.csv`: 행 삭제 없이 `전체 원본 (All)` / `복수 관찰 채널 중첩 제외 비교 (Excl. Multi-Channel)` / `전체 관찰 구간 제외 비교 (Excl. All Observed)`(및 `--review-col` 지정 시 `검토 열 제외 비교 (Excl. Review Col)`) 간 주요 문항 분포·평균·1위 변화량(`Δ`) 비교표.
  3. `record_only_report_ko.md`: 층별 기준선 준비도(`기준선 부족` 대 `Wilks 기준 충족 (n>=59)`), 자동 판정·배제 금지 고지, 비파괴 민감도 요약 및 해석 한계를 담은 한국어 보고서.

**구현된 준비도 단계(`calibration_tier`) 및 한국어 라벨 규격**:
- `WARMUP_DESCRIPTIVE` (`<19`, 주변부 컨포멀 미만 · `기준선 부족`)
- `EXPLORATORY_MONDRIAN` (`19~58`, 주변부 컨포멀 도달 · `기준선 부족 (탐색적 참고 구간)`)
- `WILKS95_CALIBRATED` (`>=59`, `Wilks 기준 충족 (n>=59)`)

### 4-2. 브라우저 진단 스튜디오 (`toolkit/studio.html` 4번 탭) 사용 절차

1. `toolkit/studio.html`을 열고 상단의 **4번 탭(`4. 기록만(Record-Only) OS 기준선`)**으로 이동한다.
2. 로컬 설문 CSV 파일을 불러온다(모든 파싱·통계 연산은 브라우저 메모리 안에서만 수행되며 **외부 서버 요청 0건**을 유지한다).
3. 필요 시 기준선 창(`baseline-n` 또는 `baseline-until`), OS·토큰·결과 문항(`outcome`/`likert`)·선택적 `review-col` 열을 지정한다.
4. 산출된 OS 층별 준비도 표(`record_only_strata.csv`), 3단계 비파괴 민감도 비교표(`record_only_sensitivity.csv`), 한국어 요약 보고서(`record_only_report_ko.md`)를 화면에서 확인하고 다운로드한다.
   - **CLI ↔ Studio 수치 일치 보장**: Studio 4번 탭은 `surveyguard_cli.py record-only`와 동일한 층 분류 규칙, 활성 타이핑 조건, 단측 95% 상한 공식($1 - 0.05^{1/N_s}$), 비파괴 민감도 산식을 사용한다.

### 4-3. 출력 구조 예시 — 합성 픽스처 (실측 아님)

> **주의**: 아래 표는 `toolkit/studio.html` 4번 탭에 내장된 99행 합성 예제(`record_only_synthetic_demo.csv`, `--baseline-n 90 --outcome Q1_choice --likert Q2_likert,Q3_likert`)를 실행한 **합성 픽스처 (실측 아님)** 실제 출력값이다. 실제 설문 실측값이 아니며 CLI(`surveyguard_cli.py record-only`)와 Studio 4번 탭에서 동일한 수치가 산출된다.

**표 A 예시 (`record_only_strata.csv`, 기준선 `90건` + 후속 `9건` — 합성 픽스처 (실측 아님))**:

| `os_stratum` (`primary_metric`) | 기준선 `n_all` / `n_active_typing` | `calibration_tier` | 준비도 라벨 | `clopper_pearson_u95_pct` | 기준선 `Q05 / Q50 (bp)` | 후속 (`n_all` / 활성 / `Q50` / `<Q05`) | 직교 (`paste/voice/chunk/a11y`) |
|---|---:|---|---|---:|---|---|---|
| `ios_webkit` (`keydown_per_syl_bp`) | `10` / `10` | `WARMUP_DESCRIPTIVE` | `기준선 부족` (`<19`, 주변부 컨포멀 미만) | `25.887` | `- / 417.5` (`min~max: 260.0~575.0`) | `2` / `act 1` / `280.0` / `-` | `0 / 1 / 0 / 0` |
| `android_ime` (`ime_comp_bp`) | `20` / `20` | `EXPLORATORY_MONDRIAN` | `기준선 부족 (탐색적 참고 구간)` (`19~58`, 주변부 컨포멀 도달) | `13.911` | `153.3 / 273.0` | `3` / `act 1` / `120.0` (`<Q05: 1건/100.0%`) | `1 / 0 / 1 / 0` |
| `desktop_ime` (`ime_comp_bp`) | `60` / `60` | `WILKS95_CALIBRATED` | `Wilks 기준 충족 (n>=59)` | `4.87` | `260.0 / 365.0` | `4` / `act 2` / `210.0` (`<Q05: 1건/50.0%`) | `1 / 0 / 0 / 1` |

**표 B 예시 (`record_only_sensitivity.csv`, 완료 `n=99` 전체 — 합성 픽스처 (실측 아님))**:

> 참고: `전체 관찰 구간 제외 비교 (Excl. All Observed)`의 제외 `5건`에는 기준선 `android_ime` 행 중 자체 하한 미만(`140.0 < Q05 153.3`) `1건`이 정의상 포함된다.

| 비교 기준 (`subset`) | `n` (`excluded_n`) | `Q1_choice` 1순위 / 비율 (`Δ`) | `Q2_likert` Mean (`Δ`, Cohen's `d`) | `Q3_likert` Mean (`Δ`, Cohen's `d`) |
|---|---:|---|---|---|
| `전체 원본 (All)` | `99` (`0`) | `A · 야간 개방 확대 (68.69%)` | `4.2222` | `4.2222` |
| `복수 관찰 채널 중첩 제외 비교 (Excl. Multi-Channel)` | `99` (`제외 0`) | `A · 야간 개방 확대 (68.69%, Δ+0.00%p)` | `4.2222` | `4.2222` |
| `전체 관찰 구간 제외 비교 (Excl. All Observed)` | `94` (`제외 5`) | `A · 야간 개방 확대 (71.28%, Δ+2.59%p, 순위 유지)` | `4.3404` (`Δ+0.1182`, `d=+0.1665`) | `4.3298` (`Δ+0.1076`, `d=+0.1778`) |

### 4-4. 설계 메모 대비 실무 보완 · 의도적 생략 · 운용 한계

**실무 보완 3건 및 의도적 생략 1건**:
1. **SG2 단독 CSV `hangul_cnt > 0` 활성 타이핑 집계**: `ime-harness` 전체 이벤트 로그 없이 `SG2` 토큰만 적재된 실사 CSV에서도 `paste == 0 && bulk_no_kd == 0` 조건 아래 `comp_update > 0 || keydown_total > 0`뿐 아니라 `hangul_cnt > 0`을 물리적 활성 타이핑(`n_active_typing`)으로 집계하도록 보완했다.
2. **`other_touch` / `unspecified_os` 비삭제 보존**: OS 식별이 불명확하거나 기타 터치 환경에 해당하는 행(`other_touch`, `unspecified_os`)을 핵심 3개 OS 층에 억지로 합치거나 버리지 않고 별도 관찰 버킷으로 보존한다.
3. **선택적 `--review-col` 민감도 비교**: 기존 `inspect` 단계나 외부 QA에서 산출한 검토 열이 포함된 CSV라면 `--review-col COL`을 지정해 `record_only_sensitivity.csv`에 추가 비교 행으로 병기할 수 있다.
4. **의도적 `BG9` 생략 (`record-only` v1)**: §3 표 B 설계 메모에 언급된 `BG9` 폐쇄형 문항 코호트 동질성 점검은 `>=8`문항·`>=30,000` 조합 규모를 전제로 하는 전용 폐쇄형 심리측정 배터리([closed_ended_psychometrics.py](../detector/closed_ended_psychometrics.py))가 필요하므로, 단문항·단일 리커트 중심의 `record-only` v1에서는 의도적으로 생략했다.

**운용 한계 (보수적 해석 원칙)**:
- **잠재 자판 미추정 (`KBD-P1`)**: 2벌식·천지인·모아키 등 세부 자판 분류는 수행하지 않으며, 자판 간 차이는 OS 층 내 단측 하한 관찰로만 다룬다.
- **`n < 59` 층 `"기준선 부족"` 유지**: `WARMUP_DESCRIPTIVE`(`<19`, 주변부 컨포멀 미만 · `기준선 부족`) 및 `EXPLORATORY_MONDRIAN`(`19~58`, 주변부 컨포멀 도달 · `기준선 부족 (탐색적 참고 구간)`)에서는 기준선 확정이 불가능하므로 `"기준선 부족"` 표기를 유지하며 자동 판정·배제 근거로 쓰지 않는다.
- **소수 후속 표본 추적 금지 및 `--baseline-n` 반복 차분(differencing) 금지**: 후속 활성 표본이 소수(예: `<Q05` 1건)일 때는 집계 분포 참고용으로만 사용하고 개별 응답자를 추적하지 않으며, 서로 다른 `--baseline-n` 값으로 반복 실행해 결과를 차분(differencing)함으로써 개별 행을 역추적·식별해서는 안 된다.
- **자기 `Q05` 약 5% 포함 원칙**: `Excl. All Observed`는 기준선 행에도 각 층의 `Q05` 하한을 함께 적용하므로 주변부 컨포멀 도달(`주변부 컨포멀 n>=19`) 층에서는 기준선 활성 타이핑의 약 `5%`가 정의상 제외 비교 대상에 포함된다.
- **raw UA 미사용 (Zero-PII)**: `navigator.userAgent` 원문이나 개인식별정보를 수집·저장하지 않으므로 OS 층은 비식별 파생 플래그(`ua_ios_webkit`, `ua_headless` 등) 또는 운영자가 명시한 `--os-col`에 의존한다.
- **자유서술 차단 가드의 휴리스틱 한계**: 결과 문항 자유서술 가드는 대부분의 산문·raw UA를 거부하지만 휴리스틱이므로 응답 10건 미만 또는 40자 이하·문장부호 없는 짧은 서술이 반복되는 열은 통과할 수 있다. 결과 문항에는 객관식·리커트 열만 지정하고 공유 전 `option_shares_json`·`top1_option`·`top2_option`을 확인한다.

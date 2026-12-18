# "기록만" (Record-Only) 자체 기준선 운용 모드 설계 메모 (`KBD-R1`)

> 본 문서는 **설계 메모 전용**이며 `toolkit/`·`detector/` 운영 코드에는 구현하지 않았다. 기존 `SG2.0` 규칙 승격은 층당 실측 표본(`n >= 30~59`) 확보 전까지 보류한다.

## 1. 배경: 왜 자판 추정 없이 OS·엔진 층만 쓰는가 (`KBD-P1` 귀결)

`KBD-R1` 가설 시험(`H-KBD1c`)에서 현재 Zero-PII 수집 필드(`compositionStart/Update/End`, `keydown`, `input`, `hangulSyllables`)만으로 원문 없이 천지인 대 2벌식(쿼티)을 사후 분류하려 했으나 **기각**되었다([kbd_layout_inference_audit.csv](../detector/kbd_layout_inference_audit.csv), [kbd_layout_cdp_probe.csv](../detector/kbd_layout_cdp_probe.csv)).

1. **iOS WebKit 조합 0 (`15/15`)**: 실측 아이폰 15건(`2벌식`·`나랏글`·`잘 모름`)과 로컬 Edge+CDP 모사 모두 `composition`이 `0`이며 `keydown` 밀도도 자판 간에 겹쳐 iOS 내부 자판 분리가 불가능하다.
2. **문장 복잡도 × 수정/재편집 교락**: 오토마타 구간이 `45.73%` 중첩되고, Edge+CDP 모사에서도 경미 수정 `2벌식`(`425.0 bp` 키다운)과 무오타 `천지인`(`425.0 bp`)이 충돌했다.
3. **실측 비-iOS 순위 역전**: `LOCKED_N26_RECORDS`에서도 비-iOS 확정 `2벌식`(`n=5`, `265.4~618.2 bp`)과 확정 `천지인`(`n=3`, `330.8~755.6 bp`)이 `58.63%` 겹치며 `12/18` 안드로이드 30대 외부 독립 `2벌식`(`R26`, `618.2 bp`)이 확정 `천지인` 중앙값(`405.9 bp`)을 넘었다.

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

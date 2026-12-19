# 소표본 분포 추론 방향성 검토 (2026-12-17 개정)

한글 입력 습관 설문 `12/17` 고정 스냅샷 누적 25건(아이폰 15, PC 3, 안드로이드 7 중 연구자 자기실험 3·외부 독립 4; `12/17` 유효 독립 `n_indep=22`; 이후 `12/18` 오전 `n=26`은 §5, `12/18 밤 기준` 누적 30건·외부 독립 27건은 §6 및 [cohort-early-findings-ko.md](cohort-early-findings-ko.md) 참조) 시점에서, 표본 부족을 외부 문헌·공개 데이터와 통계 기법으로 어디까지 보완할 수 있는지 정리한 문서다.

결론부터: **오탐 상한·PPV 경계 계산은 완료했고(`12/17` `n=25` 기준 `11.29%`, `12/18` 오전 `n=26` 기준 `10.88%`, `12/18 밤 기준` `n=30` `9.50%` 상한), `12/17` 스냅샷(`n=25`) 기준 오프셋 분해 추론·추천단어 바 하한 스트레스·가중/층별 컨포멀 정량화를 병행하더라도, 외부 공개 자료는 비정규성 근거와 일부 하한 사전분포 보정에만 쓸 수 있을 뿐 한글 웹 DOM 계층의 빈 층과 비모수 표본 수의 벽($n \ge 59$)은 실표본 수집으로만 넘을 수 있다.**

## 1. 이미 확정한 것과 추론 표적의 전제

- **플랫폼 공개기록으로 층 구조 확정**: iOS WebKit의 `composition` 이벤트 구조적 부재(`0`), 안드로이드 IME 조합 파이프라인, macOS Safari의 `insertText` 패턴은 표본 통계가 아니라 브라우저·OS 엔진 동작이므로 문헌과 버그 기록으로 확정할 수 있다 ([platform-records-and-outlier-criteria-ko.md](platform-records-and-outlier-criteria-ko.md)).
- **비모수 오탐 상한 및 PPV 경계 계산 완료**: 오탐 0건 관측 시 Clopper-Pearson 단측 95% 상한($1 - 0.05^{1/n}$: 아이폰 `12/17` $n=15$이면 $18.1\%$·`12/18 밤 기준` $n=17$이면 $16.2\%$, 안드로이드 독립 `12/17` $n=4$는 $52.7\%$·`12/18` 오전 $n=5$는 $45.1\%$·`12/18 밤 기준` $n=7$은 $34.8\%$, `12/17` 스냅샷 누적 $n=25$는 $11.3\%$·`12/18` 오전 $n=26$은 $10.9\%$·`12/18 밤 기준` $n=30$은 $9.5\%$ [외부 독립 $n=27$ $10.5\%$], $n=60$이면 $4.9\%$)과 기저율 반영 Altman-Bland PPV 하한은 이미 산출돼 있다.
- **합성 코호트 격리 검증 완료**: 규칙 후보(`SG2.1-candidate`)를 합성·시뮬레이션 분포에서 깨뜨려 보는 레드팀 반사실 검증은 완료했다. 이는 규칙의 취약점·우회 경계 확인이지 인간 모집단 분포 추론이 아니다.
- **추론 표적 꼬리(Target Tail)의 명확화**: 50·60대 안드로이드 실표본(`5.08`, `7.56회/음절`)뿐 아니라 `12/17` 30대 안드로이드 Q3 수정 입력(`6.43`, `7.50회/음절`)에서 확인되듯 수정·조립형 자판의 상단 분산이 크므로 `SG2.1`은 상한 컷오프를 두지 않고 **단측 하한(one-sided lower floor)**만 사용한다. 따라서 소표본 분포 추론의 핵심 표적은 층 평균($\mu$)이나 상단 꼬리가 아니라, 정상 인간이 봇·붙여넣기 하한선에 근접하는 **하위 1~5% 분위수($Q_{0.01}, Q_{0.05}$: 무오타 고속 입력, 모아키 제스처 조합, 모바일 추천단어 바 탭, `L=2, kd=7` 저음절 단답 앵커)**다.

## 2. 소표본 분포 추론의 네 가지 방향과 방법론적 제약

현재 실측 보고치는 층별 범위·평균 나열 수준이다. 소표본에서 분포를 추론할 때 고려할 네 가지 방향과 통계적 가드레일은 다음과 같다.

### 2-1. 계층 베이지안 부분 풀링: 오프셋 분해와 가산 모형

여러 입력 층이 정보를 빌려 써서 얇은 층의 과신(과소 분산)을 막는 접근이지만, 한글 웹 DOM 지표에는 아래 다섯 가지 제약 조건을 반드시 걸어야 한다.

1. **구조적 0 층의 지표계 완전 분리**: 아이폰(iOS WebKit)은 플랫폼 특성상 `composition`이 구조적으로 `0`이므로 안드로이드·PC 조합 모형과 함께 부분 풀링하면 분포 전체가 왜곡된다. iOS는 `keydown` 밀도와 추천단어 삽입 패턴을 쓰는 별도 모형으로 분리해야 한다.
2. **자판 오토마타 기반 음절구조 오프셋($M_{i,\text{layout}}$) 도출 · IME 비동치 보정 · 음수 잔차 처리 규칙**: iOS를 제외한 3개 자판(모아키 · 2벌식 · 천지인)을 단일 초모수 평균 $\mu_0$로 원시 `composition/음절` 부분 풀링하면 $n=1$인 모아키(`R01`, `114.3 bp`)가 전체 평균 쪽으로 `+123.2 bp`(`237.5 bp`) 상향 수축되어 정상 모아키 사용자를 오탐한다([small_sample_counterfactual_models.csv](../detector/small_sample_counterfactual_models.csv)). 그렇다고 자판별 오프셋을 고정 상수(예: 천지인 `3.50`)로 못 박으면 즉시 실측과 충돌한다(연구자 본인 천지인 `R16`이 `43/13 = 3.31회/음절 < 3.50`을 기록). 따라서 `m_layout`은 고정 상수가 아니라 **① Unicode 음절 분해(`compute_hangul_automata_min_strokes`)에 따른 받침·복모음·겹받침 비율 함수**로 도출하고(**2벌식 `2~5`타 · 모아키 `1~4`회 · 천지인 `2~12`타** — 모음 `ㅣ/ㅡ`·ㄱ 위주의 `"그니시"`는 천지인에서도 `2.00타/음절 < 3.50`), **② DOM `compositionupdate`가 물리 타수(`keydown`)와 1:1이 아님**(`LOCKED_N25` 실측 `cu/kd` 비율 $\hat{\eta}_{\text{IME}}$: Windows 2벌식 `0.9244`, Android 천지인 `0.8955`, 모아키 `0.8889`, 단 IME 앱별 변동 한계 명시)을 보정해 응답별 기대 오프셋 $M_{i,\text{eff}} = \hat{\eta}_{\text{IME}} M_{i,\text{stroke}}(L_i, \Delta_i)$를 산출한다(Zero-PII 제약상 `(L, min2b)`만으로 자음/모음 세부 타수를 완전 분리할 수 없으므로 향후 `R4`에서는 무원문 `min_cji`·`min_moa` 카운터 추가를 권고). **③ $y_i - M_i < 0$ 사전 규칙 및 절단 민감도**: 음수 잔차가 발생할 때 `max(0, y_i - M_i)`로 0-절단하면 하한 꼬리가 인위적으로 뭉개지므로(고정 `3.50`+0-절단은 천지인 `L=15 Q_0.05`를 `346.7 bp`로 왜곡해 비절단 부호 로그비 `t` 모형 `182.0 bp` 대비 `+164.7 bp` 뭉갬, [small_sample_offset_truncation_sensitivity.csv](../detector/small_sample_offset_truncation_sensitivity.csv)), 모든 모형은 음수 잔차 건수를 노출하고 **비절단 부호 로그비 `t` 모형과 병행 민감도 보고**를 의무화한다.
3. **음절 수 노출량($L_i$) 반영 가산·비절단 모형**: `이벤트 수 / 음절 수` 비율을 등분산 정규분포로 가정하면 단문(5음절)과 장문(50음절) 사이의 분모 분산 차이($\text{Var} \propto 1/L_i$)를 놓치고 음수 영역을 허용하게 된다. 음절 수 $\log(L_i)$를 노출량 오프셋으로 둔 **음이항(Negative Binomial) 및 비절단 부호 로그비 `t`-예측 모형**을 병행 비교해야 짧은 응답에서의 오탐을 막을 수 있다.
4. **자기실험 가성복제(Pseudoreplication) 배제**: 현재 안드로이드 7건 중 3건(쿼티·천지인·모아키 각 1건)은 연구자 동일인 1명의 반복 측정이다. 이를 독립 표본 $n=7$로 우도(likelihood)에 넣으면 개인 내 상관 때문에 안드로이드 평균이 `504.9 -> 390.0 bp`로 `-114.9 bp` 하향 편향되고 `Android 2벌식 · 모아키`의 독립 표본 `n_indep=0` 결측이 가려지므로, 공식 추론 모형 적합 시 자기실험 3행은 우도에서 제외($n_{\text{indep}}=22$)하고 파이프라인 검증용으로만 유지한다.
5. **연령·자판 식별 조건과 `"잘 모름"` 식별 불가 민감도 그리드($\pi \in \{0.2, 0.5, 0.8\}$)**: `12/17` 30대 안드로이드 외부 독립 2건(천지인 `4.06회`, `"잘 모름"` `3.50회·L=2·kd=7`)이 추가됐으나 외부 독립 4건만으로는 연령·자판·재편집 효과가 여전히 교락되어 있다(`50~60대 iOS/PC`·`20대/40대 독립 안드로이드` 공백). 아울러 Android 자기보고 `"잘 모름"`은 $n=2$(`R20` 50대 `508.3 bp`는 고타수/재편집 쪽, `R24` 30대 `L=2 · kd=7 · 350.0 bp`는 어느 자판으로도 단정 불가)에 불과하므로 **표본으로 혼합 비율 $\pi$를 점추정하거나 출처 없는 연령 조건부 $\pi$를 적용하지 않는다.** 대신 일반 기준(기본 `2벌식` 가능성 포함)과의 긴장을 그대로 보존한 채 **연령 무관 민감도 그리드 $\pi_{\text{2벌식}} \in \{0.2, 0.5, 0.8\}$**([small_sample_unknown_pi_grid.csv](../detector/small_sample_unknown_pi_grid.csv))을 적용해 `2벌식`·`천지인` 예측구간의 이동 폭(`2벌식 L15 Q95 600.0~633.3 bp`, 비절단 `Q05 191.4~202.2 bp`) 자체를 민감도로 보고한다.

### 2-2. 외부 문헌·공개 데이터 기반 약한 정보성 사전분포

관측 계층이 다른 외부 데이터를 한글 웹 DOM 실표본과 직접 병합할 수는 없으나, 자료의 수집 계층을 구분하면 두 가지 문헌·공개 데이터셋을 방법론적 근거 및 **약한 정보성 사전분포(weakly informative prior)**로 활용할 수 있다.

| 외부 자료 | 수집 계층 및 규모 | `SurveyGuard-KR` 활용 범위 | 직접 대체 불가 사유 (한계) |
|---|---|---|---|
| **Moon et al. (2025)** (*JMIR mHealth and uHealth*, `doi:10.2196/80094`) | 한국인 Android 커스텀 키보드 앱 (177명, 259만 세션, 25주) | 전 지표 Shapiro-Wilk 비정규성($p<.001$) 근거, 연령별 타건 지연 증가 사전방향, `IKI <= 100ms` 고속 이상치 기준 인용 | 원본 비공개(IRB), **쿼티 단일 자판**(천지인·모아키 없음), **19~58세**(30세 미만 125명·60대 이상 0명), 브라우저 DOM `compositionupdate` 미수집 |
| **Palin et al. (2019) · Leino et al. (2024)** (Aalto `Typing37K` · `ITE`, `doi:10.5281/zenodo.12528163`) | **모바일 웹 브라우저 HTML/JS** (iOS·Android 37,370명 / 55,416명 공개) | **추천단어 바(Suggestion Bar)·자동교정 사용 시 브라우저 `keydown` 밀도(KSPC) 하락 폭** 및 모바일 웹 IKI 분산 사전분포 추출 | 영어·핀란드어 전사 과제라 한글 자모 조합(`compositionupdate`) 파이프라인 분포는 없음 |
| **AI Hub (2023)** (인터페이스별 고빈도 오류 교정, 번호 71560) | 제출 후 정적 텍스트 쌍 (자판 오탈자 110,000건: PC·모바일 쿼티·천지인) | 방어기 분포 추론 **전면 배제** ([external_typing_priors_taxonomy.csv](../detector/external_typing_priors_taxonomy.csv)) | 실시간 백스페이스·조합 로그 부재(수정 후 정상 제출 시 편집 거리 `0`으로 **하한 절단(censoring)**), Zero-PII 무원문 원칙과 불일치, 내국인 신청 제한 |

특히 Aalto `ITE` 데이터셋은 Mobile Safari와 Chrome Mobile 웹 브라우저 환경에서 **추천단어 바 선택 어절과 자동교정 어절을 별도 테이블로 분리 라벨링**하고 있어, 정상 모바일 응답자가 첫 1~2자모만 치고 추천단어 바를 탭할 때 음절·글자당 `keydown`이 기저선 아래로 내려가는 하위 꼬리(`SG2.1` 잠재 오탐 경계)의 사전분포를 보정하는 데 실질적 가치가 있다. 사전분포는 약하게 설정하고 사전분포 민감도 분석을 병행한다.

### 2-3. 예측구간과 컨포멀 예측: 교환가능성 보정 및 $n=19$ 대 $n=59$의 연결

개별 응답의 이상치 판정에 필요한 것은 층 평균의 신뢰구간이 아니라 **"다음 정상 응답자 1명이 어디에 떨어지는가"를 묻는 예측구간**이다.

- **분포 무가정 ≠ 무가정 (교환가능성과 공변량 이동)**: 컨포멀 예측은 모수적 분포 가정이 필요 없지만 보정 표본과 미래 설문 응답자 간 **교환가능성(exchangeability)**을 전제로 한다. 지인 네트워크 편의표본(20~40대 아이폰 편중)을 고연령·안드로이드 비중이 높은 실제 공공설문에 그대로 적용하면 유한표본 오탐률 보장이 깨지므로, **층 조건부(Mondrian) 컨포멀** 또는 연령·OS 사후층화 가중치를 반영한 **가중 컨포멀 예측(Weighted Conformal Prediction)**이 필수다.
- **주변부 해상도($n \ge 19$)와 고정 보정표본 허용구간($n \ge 59$, Wilks 1941)**: 주변부(marginal) 컨포멀 최소 p-값 해상도 $1/(n+1) \le 0.05$만 따지면 현재 아이폰 층 $n=15$에서도 최소 $1/16 = 0.0625$로 $\alpha=0.05$ 판정 자체가 불가능하고 최소 $n \ge 19$가 필요하다. 그러나 현장에 **고정된 보정 표본 1개**를 배포할 때 그 규칙의 조건부 오탐률 분포는 $\text{Beta}(1, n)$을 따르므로, $n=19$에서 하위 극단값을 컷오프로 쓰면 조건부 오탐률의 95% 상한은 $14.6\%$까지 올라간다. **95% 신뢰수준에서 배포된 컷오프의 실제 오탐률 $5\%$ 이하를 보장($1 - 0.95^n \ge 0.95$, Wilks 비모수 허용구간 / PAC-conformal)하려면 층당 최소 $n \ge 59$가 필요**하다. 이는 §1의 Clopper-Pearson 단측 95% 상한($n=60 \to 4.9\%$)과 정확히 같은 수리적 근거로 귀결된다.

### 2-4. 합성 증강의 위치

가정한 분포나 정적 오타 혼동 행렬에서 표본을 불리는 것은 규칙의 파괴 조건 확인과 민감도 분석용으로만 의미가 있다. 실제 웹 DOM 하한 꼬리 분포가 검증되지 않은 상태에서의 합성 증강은 자기 확신을 키울 뿐 표본 수 부족을 메우는 통계적 근거가 되지 못한다.

## 3. 현황 정리 및 수집 우선순위

| 구분 | 현재 상태 | 비고 및 필요 조건 |
|---|---|---|
| 플랫폼 층 구조 확정 (공개기록·문헌) | 완료 | iOS `composition=0`, Android IME, macOS Safari `insertText` |
| 비모수 오탐 상한·PPV 경계 계산 | 완료 | Clopper-Pearson × Altman-Bland PPV 하한 |
| 합성·시뮬레이션 코호트 규칙 검증 | 완료 (후보 격리) | `SG2.1-candidate` 우회 경계 및 반사실 오탐 확인 |
| 외부 문헌·웹 타이핑 사전분포 연결 | **실증 완료 (SS-R1~SS-R2)** | Moon et al. (2025) 비정규성·연령 근거 + Aalto `ITE` 추천단어 단답(`4<=L<=10`) 하한 경계([suggestion_bar_kspc_tail_grid.csv](../detector/suggestion_bar_kspc_tail_grid.csv), `SS-P1`) · AI Hub 71560 백스페이스 하한 절단 배제([external_typing_priors_taxonomy.csv](../detector/external_typing_priors_taxonomy.csv)) |
| 오프셋 분리 계층 베이지안 추론 | **실증·정정 완료 (SS-R3R)** | Unicode 음절구조 오토마타 $M_i(L,\Delta)$ × 실측 `cu/kd` 보정 + 비절단 부호 로그비 `t` 민감도([small_sample_offset_truncation_sensitivity.csv](../detector/small_sample_offset_truncation_sensitivity.csv)) + Android `"잘 모름"`($n=2$) $\pi\in\{0.2,0.5,0.8\}$ 그리드([small_sample_unknown_pi_grid.csv](../detector/small_sample_unknown_pi_grid.csv)) |
| 가중·층별 컨포멀 판정 해상도 | **표본 수 벽 정량화 (SS-R4)** | 공변량 이동 `13/20` 공백셀(`51.28%`)·Kish $N_{\text{eff}}=6.98/6.72$, iPhone $n=15$ $p_{\min}=6.25\%$, 주변부 $n \ge 19$ vs **Wilks 95% 신뢰 층당 $n \ge 59$**([r4_minimum_collection_plan.csv](../detector/r4_minimum_collection_plan.csv)) |

통계 기법과 외부 문헌은 추정 모형의 형태(비정규 가산·비절단 부호 로그비 `t`, 음절구조 오토마타 오프셋 × IME 보정, 추천단어 하한 주의)를 정교하게 잡아 주고 필요 표본 수를 계산해 주지만, **① 현재 완전히 비어 있는 층(macOS Safari, 외부 참여자 실제 음성입력, 외부 독립 모아키·안드로이드 2벌식, 실제 스크린리더), ② 연령·자판 교락 해소를 위한 교차 셀(`20~30대 안드로이드 2벌식`, `50~60대 iOS/PC`), ③ 층당 $n \ge 30\sim 59$의 비모수 해상도 벽**은 `toolkit/cohort.html`을 통한 Zero-PII 실표본 수집으로만 해결된다.

## 4. 소표본 캠페인(`SS-R1`~`SS-R5`) 정량 산출물 요약

- **관측 계층·배제 기준 (`SS-R1`)**: [external_typing_priors_taxonomy.csv](../detector/external_typing_priors_taxonomy.csv) (`Moon 2025` · `Typing37K` · `Aalto ITE` · `Roh 2025` · `AI Hub 71560` 백스페이스 절단 `1.54x~3.09x` 배제)
- **추천단어 바 하한 꼬리 (`SS-R2`)**: [suggestion_bar_kspc_tail_grid.csv](../detector/suggestion_bar_kspc_tail_grid.csv) · [suggestion_bar_sg21_counterfactuals.csv](../detector/suggestion_bar_sg21_counterfactuals.csv) (`4<=L<=10` 고빈도 SB 오탐 경계 `4.65%~18.75%` `SS-P1` 격리, `CF_SS2a/b` 기각)
- **음절구조 오토마타·절단 민감도·`pi` 그리드 (`SS-R3R`)**: [small_sample_posterior_strata.csv](../detector/small_sample_posterior_strata.csv) · [small_sample_offset_truncation_sensitivity.csv](../detector/small_sample_offset_truncation_sensitivity.csv) · [small_sample_unknown_pi_grid.csv](../detector/small_sample_unknown_pi_grid.csv) (`R16 3.31 < 3.50` 반증, `dQ05 = +164.7 bp` 0-절단 왜곡 vs 비절단 `t`, Android `"잘 모름"` $\pi\in\{0.2,0.5,0.8\}$)
- **공변량 이동 & Wilks `n>=59` 벽 (`SS-R4`)**: [conformal_covariate_shift_neff.csv](../detector/conformal_covariate_shift_neff.csv) · [conformal_sample_wall_bounds.csv](../detector/conformal_sample_wall_bounds.csv) · [r4_minimum_collection_plan.csv](../detector/r4_minimum_collection_plan.csv) (`12/17` `n=25` 기준 공백셀 `13/20`, $N_{\text{eff}} = 6.98 / 6.72$, Wilks 95% 신뢰 `n=58` `5.034%` 실패 → `n=59` `4.951%`)

## 5. 2026-12-18 오전 후속 검증 (`KBD-R1`: 26번째 응답 통합 · 국립국어원 자판 점유율 층 가중 · 무원문 자판 추정 기각)

1. **26번째 실인간 응답(`R26`) 통합 및 Clopper-Pearson 갱신**: `12/18` 오전 외부 독립 30대 안드로이드 `2벌식` 응답(`L=11`, `comp_bp=618.2`, `kd=78 [709.1 bp]`; Q2 `paste=1`, Q3 `530.0 bp`)을 `LOCKED_N26_RECORDS` 및 [real26_cohort_sg21_audit.csv](../detector/real26_cohort_sg21_audit.csv)로 통합한 결과 `SG2.1-cand` 자연타건 오탐 **`0/26`**(Q2 포착 **`26/26`**), 안드로이드 독립 `n=5` 상한 **`45.07%`**, 유효 독립 `n_indep=23` 상한 **`12.21%`**, 누적 `n=26` 상한 **`10.88%`**이며 `R4-S07` 셀이 `0 → 1`로 채워졌다(공백 셀 `10 → 9`).
2. **국립국어원 2021 모바일 자판 점유율 기반 층 가중 & 천지인 `25–45%` 민감도 격자**: [박일섭 외 16명 (2021)](references-ko.md) 보고서 표 3-16·3-17(전체 `3,514명`, PC `323명` 제외 모바일 `3,191명` 기준 `2벌식(쿼티) 63.52% · 천지인 28.27% · 소수 자판 8.21%`; 모바일 2벌식 `63.52%`는 PC 응답자 `323`명이 모두 2벌식이라는 가정으로 `2,350−323`을 쓴 환산값이며 원문 표 3-17은 PC/모바일을 나누지 않음)을 기준점으로 두고, 20~30대(`78.80%`)·여성(`66.31%`) 편중에 따른 중장년 천지인 과소 추정을 반영해 천지인 비율 `25/30/35/40/45%` 격자를 산출했다([kbd_layout_prior_coverage_sensitivity.csv](../detector/kbd_layout_prior_coverage_sensitivity.csv)). `R26` 추가 덕분에 DOM 유효 `자판 × OS` 층에서 실측 독립 `n>=1`에 속하는 예상 응답자 비율은 **`57.70%` → `90.73%`**(`25~45%` 격자 `90.54%~91.73%`)로 뛰었으나, **`n>=19` 및 Wilks `n>=59` 충족 층 비중은 여전히 `0.00%`**이며 확정 자판(`n_conf=21`) Kish $N_{\text{eff}}$도 **`6.02`**(`5.67~7.76`, 미상 2건 사전분포 분할 `n_indep=23` 시 `11.61`)로 붕괴한다.
3. **무원문 자판 추정 기각(`KBD-P1`) 및 OS-only "기록만" 대안**: 현행 집계 필드(`compStart/Update/End`, `keydown`, `input`, 음절 수)만으로 천지인 대 2벌식을 가르려는 `H-KBD1c`는 iOS `cu=0` (`15/15`), 오토마타 구간 `45.73%` 중첩, Edge+CDP `kd_bp` `425.0 bp` 충돌, 실측 `R26 (618.2 bp) > R22 (405.9 bp)` 역전(`58.63%` 중첩)으로 기각되었다([kbd_layout_inference_audit.csv](../detector/kbd_layout_inference_audit.csv)). 이에 따라 잠재 자판 추정을 뺀 OS 층 기반 자체 기준선 운용 설계를 [record-only-baseline-mode-ko.md](record-only-baseline-mode-ko.md)에 분리 정리했다.

## 6. 12/18 밤 기준 30건 게이트 통합 (`COH-R30` · `COH-R30b`: `R27`~`R30` 반영 · Q2 `kd<=2` 기본값 적용 · 승격 보류)

`12/18 밤 기준` 지인 배포 외부 독립 4건(`R27` iOS 20대, `R28` Android 30대 천지인, `R29` iOS 30대 2벌식, `R30` Android 30대 잘 모름)을 `LOCKED_N30_RECORDS` 및 [real30_cohort_sg21_audit.csv](../detector/real30_cohort_sg21_audit.csv)로 통합했다(기존 `LOCKED_N25/N26`·`real21/25/26`·`SS-R3R` 모수 추정 불변). `SG2.1-cand` Q1 자연타건 오탐 `0/30`(`n_indep=27`, Clopper-Pearson 단측 95% 상한: 누적 `n=30` **`9.50%`**, 외부 독립 `n=27` **`10.50%`**, iOS `n=17` **`16.16%`**, Android 독립 `n=7` **`34.82%`**, Android 전체 `n=10` **`25.89%`**; `R28` 제외 시 누적 `n=29` `9.81%`, 독립 `n=26` `10.88%`, Android 독립 `n=6` `39.30%`), [r4_minimum_collection_plan.csv](../detector/r4_minimum_collection_plan.csv)는 `R4-S01(15→17)`, `R4-S05(1→2)`, `R4-S15(2→3)` 갱신 후에도 공백 9셀이 남아 `SG2.0 -> SG2.1` 정식 승격은 보류를 유지한다. 또한 `KBD-P1`은 `n=30`에서도 iOS `17/17` `cu=0`, 비-iOS 확정 `2벌식`(`n=5`) 대 `천지인`(`n=4`, 중앙 `369.6 bp`) 중첩 `58.63%`, 역전 `2건`(`R26`, `R03`; `R28` 제외 시 `1건`)으로 기각이 유지되었고([kbd_layout_inference_audit.csv](../detector/kbd_layout_inference_audit.csv)), Q2 무-`paste` `kd=1..2` 보강(`K=0 기준(COH-R30)` 대비 `COH-R30b` 기본값 `bulk_paste_max_keydown=2` 적용)은 [coh_r30_bulk_kd_sensitivity.csv](../detector/coh_r30_bulk_kd_sensitivity.csv)에 `[검토]` 비파괴 후보로 기록했다(단 `6~14`음절 무표지 단일입력 음성 `kd=1..2`와 구조적 겹침에 대한 실인간 표본 부재 한계 명시).

## 참고 문헌 및 외부 데이터 출처

- **Moon, J., Huh, Y. L., Cho, H. Y., Kim, C., Lee, H., Jang, D. P., & Cho, B. H. (2025).** Exploring Age-Related Patterns in Smartphone Keystroke Dynamics Considering Temporal Variability: Cross-Sectional Study With AI-Based Analysis. *JMIR mHealth and uHealth*, 13, e80094. https://doi.org/10.2196/80094
- **Palin, K., Feit, A. M., Kim, S., Kristensson, P. O., & Oulasvirta, A. (2019).** How do People Type on Mobile Devices? Observations from a Study with 37,000 Volunteers. *Proceedings of the 21st International Conference on Human-Computer Interaction with Mobile Devices and Services (MobileHCI '19)*, Article 9. https://doi.org/10.1145/3338286.3340120 (데이터 및 브라우저 캡처 코드: https://userinterfaces.aalto.fi/typing37k/)
- **Leino, K., Laine, M., Kurimo, M., & Oulasvirta, A. (2024).** Mobile Typing with Intelligent Text Entry: A Large-Scale Dataset and Results. Preprint https://doi.org/10.21203/rs.3.rs-4654512/v1 / Zenodo Dataset https://doi.org/10.5281/zenodo.12528163 (분석 코드: https://github.com/aalto-speech/ite-typing-dataset)
- **Wilks, S. S. (1941).** Determination of sample sizes for setting tolerance limits. *The Annals of Mathematical Statistics*, 12(1), 91–96. https://doi.org/10.1214/aoms/1177731788
- **Tibshirani, R. J., Foygel Barber, R., Candès, E., & Ramdas, A. (2019).** Conformal Prediction Under Covariate Shift. *Advances in Neural Information Processing Systems (NeurIPS)*, 32. https://arxiv.org/abs/1904.06019
- **AI Hub (2023).** 인터페이스(자판/음성)별 고빈도 오류 교정 데이터 (데이터셋 번호 71560). 한국지능정보사회진흥원(NIA). https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71560
- **박일섭 외 21명 (2019) · 박일섭 외 16명 (2021).** 국립국어원 〈메신저 대화 자료 수집 및 말뭉치 구축〉(`10,083`명) · 〈2021년 온라인 대화 자료 수집 및 정제〉(`3,514`명, 표 3-16·3-17) — 세부 서지 및 청년·여성 편중 한계는 [references-ko.md](references-ko.md) 참조.

## KBD-R2 후속 분석

12/18 밤 기준 외부 27건 중 층이 정해지는 24건으로 계산하면 가정한 목표 비중의 90.73%에 관측이 있다. 빈 층과 층간 차이를 허용한 고정 시점 단측 95% 상한은 43.49%다. [가중 추론과 운영 제안](weighted-stratum-inference-ko.md)에서 부분 풀링 결과와 적용 조건을 비교한다.

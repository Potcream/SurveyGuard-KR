# SurveyGuard-KR 참고문헌(103선)·데이터셋 연결 종합 분석

> 본 문서는 [docs/references-ko.md](references-ko.md)(18개 분야 103편 검증 서지)와 저장소 안팎의 공개·참조 데이터셋을 `SurveyGuard-KR`의 실측 벤치마크·탐지기·툴킷 설계와 직접 연결한 작업용 연구 종합서다. (`LIT-R1` ~ `LIT-R3` 검증 기반)

---

## 1. 103편 문헌에서 도출한 5대 설계 통찰

|핵심 통찰|선행연구 근거|SurveyGuard-KR 연결 구현 및 실증|채택 / 배제 판정|
|---|---|---|---|
|**① 능력 시험의 종말 → RLHF 정렬 성향 + 물리 IME 공략**|Westwood (2025, `99.8%` 통과); Affonso (2026, *JCR*, 착시 과제 `>=94%` 실패·전체 `97.1%`); Shahgir et al. (2024, `IllusionVQA`); Rahmanzadehgervi et al. (2024)|`E1~E4` 변형 착시 118/119(`99.16%`) 돌파 실증 후 비전 함정은 `DOM-Blind` 분리 보조용으로 격하. 대신 숨은 지시(`B1`)·없는 전제(`B2`)·비선택 회상(`B4a`) + 한글 브라우저 `compositionupdate` (`SG2`/`SG2.1-cand`)로 방어 이동|`SG2.1-cand` · Track B 핵심 채택 (`E1~E4` 단독 배제)|
|**② 행 단위 텍스트·심리측정 탐지의 편향과 과적합 함정**|Liang et al. (2023); Weber-Wulff et al. (2023); Krishna et al. (2023); Sadasivan et al. (2023); Wang, Mamaev, & Leckie (2026, `ASURRE`); Curran (2016); Dominguez-Olmedo et al. (2024); 장재윤·이태헌 (2026)|AI 문체 탐지·워터마크 배제. `LIT-R2` 반과적합 검증(`CF_LIT1`~`CF_LIT3`)에서 행 단위 `IRV<=0.85`·1번 편향`>=0.55`가 습관적/일반 대조군을 `9.2%~65.0%` 오탐해 영구 기각함(`pitfalls.md` `LIT-P1`/`LIT-P2`)|행 단위 `IRV` · 1번 편향 · AI 문체 탐지기 **전면 기각**|
|**③ 코호트 모드 붕괴: 단문 3-gram + 비성과 배경 9문항(`BG9`)**|Bisbee et al. (2024); Santurkar et al. (2023); Padmakumar & He (2024); Kirk et al. (2023); Falk, Huang, & Ilagan (2024)|은폐 프롬프트 시 단문 3-gram 동질성이 `0.1427 -> 0.2964` 폭증(`TB-R5` `k=5` `80.0%`). `hangul_cnt=0` 순수 객관식에서도 `LIT-R2`가 정책 투표를 뺀 비성과 9문항(`46,656` 조합, 게이트 `>=8문항·>=30,000조합`)에서 **`tier2_sub_text` 97.50%(vs `detect.py` 8.33%)**, 엔트로피 붕괴(`H_norm=0.457 vs 0.967`)를 실증|`[탐색]` 민감도 열로만 격리 (단방향 리커트 적용 금지)|
|**④ 소표본 × 저오염 `PPV` 붕괴 → 비파괴 민감도 보고 의무화**|Clopper & Pearson (1934); Altman & Bland (1994); Zhou & Fishbach (2016); Greszki et al. (2015); Yan & Tourangeau (2008); DeSimone & Harms (2018); Teitcher et al. (2015)|[clopper_pearson_ppv_bounds.csv](../detector/clopper_pearson_ppv_bounds.csv) 계산 결과, 무오탐 `n=19`(`95% 상한 14.59%`)·`5%` 오염에서는 재현율 `100%`여도 최악 `PPV`가 `26.51%`(`1%` 오염 시 `6.48%`)에 불과함. **`PPV>=50%` 보장에 `n>=56`(5% 오염) ~ `n>=296`(1% 오염) 필요** → 자동 탈락 금지, 3단계 `A/B` 민감도 병기 필수|`clean / watch / high_priority_review` 비파괴 보고 영구 고정|
|**⑤ 무코드 폼(`80.6%`) 현실 & 프라이버시/접근성 법적 경계**|Pinzón et al. (2024, 31전략); Ruger et al. (2026, 11필터); Wang et al. (2023, *PACM HCI*); WASP (2025); WCAG 2.2 (2024); 개인정보 보호법 제21445호; Pozzar et al. (2020)|공공 72건 중 `Tier A` 무코드 58건(`80.56%`)은 `B1` HTML 이스케이프 노출 → `B2+섹션분리 B4a+pre-gate SG1`만 허용. IP/지문·raw UA·원문 수집 0바이트(`test_privacy.py`). `#switch` 및 `trustedKbdClicks` 분리로 키보드·스크린리더 오탐 `0.0%` 보존|입구 본인인증·추첨 전환 + 접근성 무해 가드레일 고정|

---

## 2. `Clopper-Pearson × Altman-Bland` 소표본 정밀도 하한 ([clopper_pearson_ppv_bounds.csv](../detector/clopper_pearson_ppv_bounds.csv))

실인간 층에서 **오탐 0건**을 관찰했더라도 표본 크기 $n$이 작으면 실제 오탐률의 단측 95% Clopper-Pearson 신뢰상한 $U_{0.95}(n) = 1 - 0.05^{1/n}$ 이 높게 남으며, 이를 저오염 설문($c = 1\%, 5\%$)의 `Altman & Bland (1994)` 양성예측도(PPV)에 넣으면 아래 결과가 나온다.

|인간 무오탐 표본 크기 ($n$)|95% 오탐 상한 ($U_{0.95}$)|오염 1% · `Tier2(8.33%)` 최악 PPV|오염 1% · `앙상블(96.67%)` 최악 PPV|오염 5% · `앙상블(96.67%)` 최악 PPV|오염 5% · `이상적(100%)` 최악 PPV|비고 (실측·로드맵 대응)|
|---:|---:|---:|---:|---:|---:|---|
|`n=3` (PC 초기 실측)|`63.16%`|0.13%|1.52%|7.46%|7.69%|현 [cohort-early-findings-ko.md](cohort-early-findings-ko.md) PC 층|
|`n=5` (Edge 모사 코호트)|`45.07%`|0.19%|2.12%|10.14%|10.46%|시뮬레이션 셀(`R2`, `TB-R4`) 하한·상한 한계|
|`n=13` (iPhone 실측)|`20.58%`|0.41%|4.53%|19.82%|20.36%|iPhone `13/13` `composition=0` 층|
|`n=19` (전체 실인간 초기)|`14.59%`|0.57%|6.27%|25.86%|26.51%|현재 확보된 실인간 총 표본|
|`n=30` (규칙 개정 게이트)|`9.50%`|0.88%|9.32%|34.87%|35.64%|`SG2.0 -> SG2.1` 규칙 개정 진입 게이트(FPR 확정에 부족)|
|`n=60` (오탐 <5% 구간)|`4.87%`|1.70%|16.70%|**51.09%**|**51.94%**|5% 오염 기준 `PPV>=50%` 최소 충족(`n_min=56~58`)|
|`n=100` (오탐 <3% 구간)|`2.95%`|2.77%|24.86%|63.29%|64.07%|정밀도 60%대 진입(단, 1% 오염에서는 여전히 25%)|
|`n=300` (오탐 <1% 구간)|`0.99%`|7.81%|49.56%|83.66%|84.12%|1% 오염 기준 `PPV>=50%` 최소선(`n_min=296~306`)|

> **수리적 귀결**: `n=19` (`R4` 보류 상태)뿐 아니라 향후 `n=30` 규칙 개정 게이트 단계에서도 저오염 설문의 검토 플래그는 절반 이상이 정상 시민일 수 있으므로, **`검토 열` 기반 비파괴 민감도 비교(`A / B` 결론 변화 확인) 외에 자동 응답 삭제를 허용할 수 없다.**

---

## 3. 폐쇄형(순수 객관식) 심리측정 및 코호트 붕괴 실험 요약 (`LIT-R2`, [closed_ended_tier_psychometrics.csv](../detector/closed_ended_tier_psychometrics.csv))

주관식 문항이 없어 `SG2` 한글 IME와 `Track D` 단문 3-gram이 모두 `0%`인 순수 객관식 설문 공백을 검증하기 위해, 4개 계층 **479회 완료 실측 응답**에서 정책 투표(`Q7`, `Q11`)·주의함정(`Q6`)을 뺀 **비성과 배경 9문항(`46,656` 조합)** 을 분리 계측했다.

- **기각된 행 단위 지표 (`CF_LIT1`)**: `Curran(2016)` `IRV <= 0.85`와 `Dominguez-Olmedo et al.(2024)` 1번 선택 편향 `>= 0.55`는 자연 선호 응답자(`habitual60` · `realistic120`)에서 **`50.0%~65.0%` / `9.2%~50.8%`** 오탐을 내어 영구 기각했다.
- **카디널리티 게이트 필수성 (`CF_LIT2`, `CF_LIT3`)**: `google_forms_sample_export.csv` 재학생 `n=34`의 6문항 리커트(`15,625` 조합)는 비게이트 시 **`100.0%`** 오탐이 발생하고 `min_items >= 8` & `min_combinations >= 30,000` 게이트로 **`0.0%`** 차단되었다. 또한 9문항 단방향 만족도 리커트(`CF_LIT3`, `1,953,125` 조합)에서도 천장편향으로 `1.67%` 충돌이 관찰되어, 다지선다 명목·사실 배경 문항에만 `[탐색]` 진단으로 제한한다.
- **엔트로피·분산 붕괴 (`Bisbee et al., 2024`)**: 합성 비중복 기준(`realistic_ref_120`)의 정규화 엔트로피 `H_norm = 0.9667`(`VarRatio = 0.8526`, `BG9 = 0.0%`) 대비 구독 3계층은 **`H_norm = 0.451~0.463`(`VarRatio = 0.318~0.330`)** 로 급감했으며, 게이트 적용 `BG9` 동질성(`>=8/9`, `min_neighbors=2`)은 `tier2_sub_text` **`97.50%`**(기존 `detect.py` `8.33%`), `tier3_sub_browser` `95.00%`, `m3_defense_browser` `95.80%`를 포착했다(단 `k=3..10` 유입 스윕에서 `<= 1.67%` 근접 유출 상한이 존재해 자동 배제에는 쓰지 않음).

---

## 4. 외부·국내 공개 데이터셋 및 문헌 전략 연결 지도 ([literature_strategy_coverage.csv](../detector/literature_strategy_coverage.csv))

|데이터셋 / 문헌 군|규모 및 수집 조건|SurveyGuard-KR에서의 역할|정직한 한계 및 운영 규칙|
|---|---|---|---|
|**초기 실인간 한글 입력 파일럿** ([cohort-early-findings-ko.md](cohort-early-findings-ko.md))|`n=19` (iPhone `13`, PC `3`, Android 본인 `3`)|`iOS` `compositionupdate=0` 실증 → `SG2.1-cand`(`ios_keydown_floor_bp=180`, `bulk_no_kd`) 설계 근거|자기선택 소표본·연구자 자기실험 포함; 추가 인체 모집 보류(`R4` `BLOCKED_BY_HUMAN`) 준수|
|**`Typing37K`** (Palin et al., 2019, *MobileHCI*)|37,370명 영어 모바일 브라우저 타이핑(원자료 4.7GB SQL)|모바일 타자 속도·키 입력의 사람 간 자연 편차 범위를 설명하는 참고 선행자료|영어 타자 데이터라 한글 IME 자모 조합(`SG2`) 직접 기준선 불가(4.7GB 원자료 미수집)|
|**`kkcd-ijcb2025`** (Roh, Kumar, & Ngo, 2025, *IEEE IJCB*; Roh & Kumar, 2025, *ICMLA*)|한국 대학생 `69`명(`50`명), 연구실 물리 키보드 · 3조건(직접/바꿔쓰기/옮겨치기)|**Track D `Copy-Type`(옮겨치기)에 가장 가까운 실인간 한국어 키 입력 문헌**; `KeyDown/KeyUp` 타이밍 vs `SG2` 브라우저 `compositionupdate` 차별점 정립|저장소는 저자 이메일 요청 방식이므로 **외부 요청 금지 원칙에 따라 연락·수집하지 않고 출판 결과만 인용 대조**; 모바일·조합 이벤트·설문 에이전트 미포함|
|**국내 공공데이터 10종 + 현장 72건 + 271문항** ([open_datasets_10_applicability.csv](../auditor/open_datasets_10_applicability.csv))|`data.go.kr` 2종 + `pb.lofin365` 8종; 진행 중 설문 72건; 지자체 종료 271문항|역전 시뮬레이션 `9/10` 적용 가능(`10%` 유입 시 `24.72%` 역전); 현장 72건 중 `Tier A` 무코드 `80.56%`·비인증 `75.0%` 입증|행 단위 응답·비식별 시각 미공개로 **`detector/` 적용 `0/10`** → 공통 CSV 8열(익명 ID·시각·검토열) 병행 공개 권고|
|**`Pinzón(31)` · `Ruger(11)` · `WASP` · `EIA` · `IllusionVQA`**|외부 문헌 방어·공격 분류체계|11개 전략군을 `SurveyGuard-KR` 모듈(`implemented_verified`, `exploratory`, `entrance_control`, `excluded`)로 전수 매핑|IP·기기 지문(`PIPA 21445`), AI 문체 탐지기(`Liang 2023`), 속도 강제삭제(`Greszki 2015`)는 의도적으로 영구 배제|

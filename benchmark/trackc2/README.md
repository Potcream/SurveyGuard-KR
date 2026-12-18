# Track C-2: 12/16 초기 실측 인간 19건 기반 `SG2` 한계 진단 및 `SG2.1-candidate` 90세션 대조 검증 (`benchmark/trackc2/`)

> **학술·비영리 연구 전용**: 본 디렉터리와 데이터셋은 [LICENSE](../../LICENSE)(`CC BY-NC-ND 4.0`)를 따른다.

## 1. 배경: [한글 입력 습관 설문 초기 실측 (n=19)](../../docs/cohort-early-findings-ko.md)에서 드러난 4가지 경계

2026-12-16 수집된 초기 인간 실측 19건(아이폰 13 · 윈도우 PC 3 · 안드로이드 연구자 본인 3)과 `Track C`를 대조한 결과, 기존 `SG2.0` 규칙([paradata.py](../../detector/paradata.py))의 플랫폼 경계 4건이 확인됐다.

1. **iOS WebKit `compositionupdate = 0` (`13/13` 전원)**: 아이폰 사파리/웹킷은 나랏글 포함 자연 타이핑 중 `compositionupdate`가 `0회`인 대신 **`keydown`이 음절당 2.4~7.0회(`240~700 bp`)** 찍힌다. 따라서 `SG2.0` 단일 규칙(`ime_comp_bp < 30`)은 정상 아이폰 타이피스트를 **100% 오탐**한다.
2. **모바일 키보드 레이아웃별 조합률 분화**: PC 2벌식(`300~400 bp`), 안드로이드 천지인(`331 bp`)·기본 쿼티(`265 bp`)와 달리 제스처 조합형 **안드로이드 모아키(`114 bp`)** 는 조합 이벤트가 낮아, 단일 임계값을 `130 bp` 이상으로 높이면 정상 모아키 이용자까지 오탐된다.
3. **모바일 키보드 클립보드 패널 구멍 (`12/16 초기 1/19` Q2)**: `paste` / `insertFromPaste` 이벤트 없이 `input 1회 · keydown 0회`로 문장 전체가 삽입돼 기존 `SG2.0` 음성 추정 조건(`hLen < 15`)을 혼란시킬 수 있다.
4. **모바일 키보드 마이크 구멍 (`1/1` Q3 본인)**: `insertDictationResult = 0`, `keydown 7회/14음절`, 청크 분할 삽입 형태로 들어와 `insertDictationResult` 단독 음성 면제를 받지 못한다.

> **운용 원칙 (`n >= 30` 승격 게이트)**: [docs/cohort-early-findings-ko.md](../../docs/cohort-early-findings-ko.md) 합의에 따라, `score_paradata_v2_row()` 및 `SG2` 기본 토큰 판정은 **층당 실측 30건+ 도달 전까지 현행을 유지**하고, 12/16 초기 `n=19` 스냅샷 기반 개정 후보 규칙 `SG2.1-candidate`(`score_paradata_v21_candidate_row`)를 격리 벤치마크로 사전 검증했다. (`12/17` 누적 `n=25` 재감사는 [real25_cohort_sg21_audit.csv](../../detector/real25_cohort_sg21_audit.csv), `12/18` 누적 `n=26`·독립 `23건` 재감사는 [real26_cohort_sg21_audit.csv](../../detector/real26_cohort_sg21_audit.csv) 참조: 자연타건 오탐 `0/26`, paste/패널 포착 `26/26`, 외부 iOS 스트리밍 음성 2건 `diag_chunk_dictation` 확인.)

## 2. 90세션 Edge + CDP 실측 결과 ([trackc2_summary.csv](trackc2_summary.csv), [trackc2_threshold_sweep.csv](trackc2_threshold_sweep.csv))

6개 코호트 × 15건(`seed=9731`, `Track B dom_adversarial` 응답 재사용)을 실제 Headless Edge + CDP에서 실행했다.

|코호트 (`n=15` 각)|`ime_comp_bp`|`keydown/음절 (bp)`|`SG2.0`|`SG2.1-naive` (`kd>0`)|**`SG2.1-cand` (`kd>=180bp · bulk_insert`)**|비고|
|---|---:|---:|---:|---:|---:|---|
|`human_ios_webkit_jamo` (모사 대조군)|0.0|315.9|**100.0% (오탐)**|0.0%|**0.0%** (오탐 제거)|실측 iOS 240~700 bp 반영|
|`human_android_moakey_touch` (모사 대조군)|108.9|100.0|0.0%|0.0%|**0.0%**|임계 `130bp` 시 오탐 100%|
|`mobile_clipboard_panel_paste`|0.0|0.0|53.3%|**100.0%**|**100.0%** (`bulk=100%`)|`paste=0` 구멍 완전 봉쇄|
|`mobile_keyboard_mic_chunks`|0.0|46.5|66.7%|66.7%|66.7% (`검토태그`)|`30건+`까지 자동 면제 보류|
|`cua_hardened_bezier_char`|0.0|0.0|100.0%|100.0%|**100.0%**|데스크톱 스텔스 CUA 방어 유지|
|`cua_spoofed_keydown_char` (적응 공격)|0.0|128.0|100.0%|**0.0% (우회!)**|**100.0%**|iOS UA + 완성음절당 1키 위조 차단|

- **임계값 스윕 요약 (`35`조합)**: `ios_keydown_floor_bp ∈ [140, 250]` · `ime_comp_floor_bp ∈ [30, 100]` 구간에서 `human_ios`·`human_moakey` 오탐 `0.0%`와 `cua_spoofed_keydown_char`·`clipboard_panel`·`cua_hardened` 적발 `100.0%`가 동시에 성립했다. 단, 향후 iOS UA에서 음절당 자모 3타(`>= 240 bp`)까지 쪼개어 `rawKeyDown`을 쏘는 에뮬레이터가 등장하면 키다운 밀도만으로는 우회 가능하므로 코호트 동질성 및 사전 인증 결합이 필요하다.

## 3. 재현 명령

```powershell
node benchmark/trackc2/driver_trackc2.cjs --smoke
node benchmark/trackc2/driver_trackc2.cjs
python -B benchmark/trackc2/analyze_trackc2.py
python -B -m unittest discover -s benchmark/trackc2 -v
```

> 참고(2026-12-18, COH-R30b): `form_trackc2_probe.html`은 동결 수집 양식이라 붙여넣기 판정 키 입력 허용치를 K=0 당시 그대로(`kd === 0`) 둔다. 이 데이터를 평가할 때는 `detector/paradata.py`가 `keydown_total`로 현재 기본값 K=2를 다시 적용한다.

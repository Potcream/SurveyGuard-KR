# Track C: `SG2` 한글 자모(IME) 조합 · 미세운동학 vs Aside/ego · Computer Use (75세션 실측)

> **학술·비영리 연구 전용**: 본 디렉터리와 데이터셋은 [LICENSE](../../LICENSE)(`CC BY-NC-ND 4.0`)를 따른다.

**Track B에서 `dom_adversarial` 은폐 프롬프트로 행 단위 행동 미끼를 `0%`로 통과했던 15개 실제 LLM 한국어 응답을 입력으로 사용해**, ① **Aside / `ego-browser` (`@ref` 접근성 트리 클릭·주입)**, ② **일반 OS Computer Use**, ③ **베지어 커서·오프센터 지터·234ms 호버·글자 단위 지연을 모두 흉내 낸 강화형 스텔스 CUA**를 실제 Headless Edge + CDP 환경(5개 코호트 × 15회 = **75세션**, `seed=9721`)에서 실측했다. 동시에 기존 1세대 `SG1`에서 발생하던 **모바일 터치(`pointer_moves=0`) 100% 오탐 문제를 `touch_session` 면제 비트로 완전히 해결**했다.

## 1. 75세션 5개 코호트 실측 결과 ([trackc_summary.csv](trackc_summary.csv))

모든 코호트에서 `navigator.webdriver = undefined` 및 정상 데스크톱/모바일 User-Agent를 적용했다.

|코호트 (`n=15` 각)|터치율|평균 이동|한글 IME 비율 (`ime_comp_bp`)|중앙 호버(ms)|중심 오차(px)|1세대 `SG1`|**M5 중심(≤2px)**|**2세대 `SG2`**|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|`aside_ego_a11y_ref` (`@ref` · `.fill`)|0.0%|8.0|`0.0`|1.0|`0.66`|20.0%|**100.0%**|**100.0%** (`IME·Hover·Cent 100%`)|
|`cua_os_clipboard_inject` (오프센터+`insertText`)|0.0%|18.0|`0.0`|2.0|`8.44`|33.33%|0.0%|**100.0%** (`IME·Hover 100%`)|
|`cua_hardened_bezier_char` (베지어+234ms호버+글자지연)|0.0%|110.0|`0.0`|234.13|`8.92`|6.67%|0.0%|**100.0%** (**`IME 100%`** 만 적발)|
|`human_desktop_kr_ime` (모사 대조군: 데스크톱 + CDP 2벌식 자모 조합)|0.0%|126.0|**`348.73`**|228.73|`9.38`|0.0%|0.0%|**0.0%** (오탐 0건)|
|`human_mobile_touch_kr_ime` (모사 대조군: 터치 + 모바일 2벌식 자모 조합)|100.0%|0.0|**`348.73`**|0.0|`8.61`|**100.0% (오탐!)**|0.0%|**0.0%** (`touch_session` 면제)|

> **주의**: 위 `human_desktop_kr_ime`와 `human_mobile_touch_kr_ime`는 실제 인간 참여자 데이터가 아니라 Track B 실측 응답을 입력으로 사용한 Edge+CDP 모사 대조군이다. 실인간 누적 표본(12/18 누적 `n=26`, 외부 독립 23건: 12/16 19건 + 12/17 안드로이드 독립 4건·아이폰 2건 + 12/18 안드로이드 2벌식 독립 1건)은 [cohort-early-findings-ko.md](../../docs/cohort-early-findings-ko.md)에 분리 기록되어 있다.

## 2. 왜 `SG2`가 먹히는가, 그리고 정직한 한계

1. **한글 IME 조합률(`ime_comp_bp`)**: 실제 한국인이 2벌식/모바일 키보드로 한글을 입력하면 브라우저에 `compositionupdate` 자모 조립 이벤트가 음절당 ~3.5회(`ime_comp_bp ≈ 348.7`) 기록된다. 반면 `@ref` `fill()`, 클립보드, 심지어 글자당 수십 ms씩 쉬면서 한 음절씩 완성형 UTF-8을 쏘는 강화 Computer Use(`insertText`)도 DOM의 `compositionupdate`는 **0회(`ime_bp = 0.0`)** 다.
2. **구글폼·네이버폼 vs 자체 웹폼·Qualtrics**: 무료 폼(구글/네이버폼)은 자체 JS를 심을 수 없어 `SG2`가 적용되지 않으므로 무코드 행동 미끼(`B2`, `B4a`) + 코호트 3-gram + 입구 인증으로 방어하고, **JS 삽입이 가능한 자체 폼·Qualtrics·LimeSurvey(`toolkit/snippets/`)** 는 `SG2`로 Aside/ego·강화 CUA까지 적발할 수 있다.
3. **정직한 한계**: (a) 서술 문항이 전혀 없고 객관식만 있는 설문(`hangul_cnt = 0`)에서는 IME 신호가 작동하지 않아 호버·중심클릭·사전 인증에 의존해야 하며, (b) 향후 OS 커널 수준 한글 키보드 하드웨어/스캔코드 에뮬레이터를 붙인 봇이 나오면 IME 우회 가능성이 열리므로 **입구 본인인증 · 마감 후 추첨제 · 비파괴 민감도 비교표** 결합이 여전히 근본 방어선이다.

## 3. 재현 명령

```powershell
node benchmark/trackc/driver_trackc.cjs
python -B benchmark/trackc/analyze_trackc.py
python -B -m unittest discover -s benchmark/trackc -v
```

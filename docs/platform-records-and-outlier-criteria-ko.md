# 플랫폼 공개 기록과 "인간 분포에서 벗어났다"의 통계 기준

Muse 자체 조사 노트, 2026-12-16. SurveyGuard-KR의 SG2 판정 규칙을
실표본 30건 이후에 개정할 때 쓸 근거 정리다. 규칙 자체를 바꾸지는 않는다.

## 1. 플랫폼 공개 기록 — 확인된 것과 정정

### iOS/macOS Safari, 한글 composition 이벤트 없음

- WebKit 버그 274700, "Korean Composition Events Not Triggered on
  macOS and iOS Safari", 2024-05-24 보고, Safari 17 / iOS 17,
  상태 NEW (2026-12-16 조회 기준). 일본어와 비교한 첨부가 있다.
  https://bugs.webkit.org/show_bug.cgi?format=multiple&id=274700
- 정정: 채팅에서 "WebKit 쪽이 예상된 동작이라고 했다"고 전했으나,
  버그 페이지에서 그런 코멘트는 확인되지 않았다. 상태가 NEW인
  미해결 버그로 보는 게 맞다. "알려진 동작"이라는 결론은 유지되지만
  근거는 공식 인정이 아니라 2024년부터 열려 있는 버그 보고 + 실측이다.
- 보조 기록(contenteditable lab, draft 상태 케이스):
  iOS Safari 한글 IME에서 compositionstart/update/end와
  insertFromComposition이 발생하지 않고, 대신
  deleteContentBackward 뒤에 insertText가 붙는 패턴이 나타난다고 적혀 있다.
  https://contenteditable.realerror.com/cases/ce-0216-ime-insertfromcomposition-missing-ios-safari-korean/
- 주의: 같은 사이트의 다른 케이스(ce-0217)는 isComposing이 항상
  false라고 적는데, ce-0216은 beforeinput의 isComposing이 true인
  패턴을 적는다. 서로 어긋나는 draft 기록이라, isComposing 값은
  남의 기록으로 단정하지 말고 코호트 설문에서 직접 재야 한다.

함의: iOS에서 composition 0은 이상치가 아니라 구조적 0(structural
zero)이다. 통계 검정 대상이 아니라 층(stratum) 정의 문제다.
iOS 층에서는 composition을 판정에서 빼고 keydown/input 밀도와
deleteContentBackward+insertText 쌍의 개수를 대체 신호로 써야 한다.
쌍 개수 카운터는 현재 코호트 수집 항목에 없으므로, 다음 수집
라운드 전에 추가할 가치가 있다(원문 저장 없이 카운트만).

### 안드로이드

- 안드로이드 키보드(Gboard 등)는 대부분 keyCode 229,
  event.key "Unidentified"로 keydown을 보내고, 조합 중에는
  beforeinput inputType이 insertCompositionText로 온다는 기록이
  여럿 있다. 삼성 키보드 실측 로그에서도
  keydown(229) → compositionstart/update → insertCompositionText
  순서가 확인된다.
  https://devicetests.com/keycode/229
  https://community.rive.app/t/textinput-on-android-chrome-text-invisible-until-the-word-is-committed-samsung-keyboard-and-words-duplicated-on-space-swiftkey
- 단, SwiftKey처럼 조합 없이 글자를 바로 확정하는 키보드도 있다는
  기록이 같은 글에 있다. "안드로이드에서 composition 0 = 강한 신호"는
  기본 키보드 층에서는 맞지만, 키보드 앱을 모르는 응답에서는
  단독 판정 근거로 쓰면 안 된다.

### PC

- Windows Chrome/Edge + Microsoft 한글 IME는 composition 이벤트가
  정상 발생한다(코호트 실측 음절당 3.00~5.27회, 3명). 공개 기록과
  실측이 일치하는 층이다.

## 2. "인간 분포에서 벗어났다"를 말하는 방법

### 2.1 먼저 층을 나눈다

신호의 분포는 기기 × 입력 방식 × 연령대(입력 경력) 층마다 다르다(iOS composition 0,
모아키 1.14, 안드로이드 기본 2.65, 본인 천지인 3.31, PC 3.00~5.27 —
앞 세 안드로이드 값은 본인 자기실험 1명 값; 12/17 추가 안드로이드 독립 4건은 30대 `잘 모름` 3.50 · 천지인 4.06[Q3 수정 시 6.43~7.50], 50대 `잘 모름` 5.08,
60대 이상 천지인 7.56). 층을 섞어 평균을 내면
정상인 모아키·iOS 사용자가 이상치로 잡히고, 반대로 60대 이상 천지인(7.56회)처럼
수정·재입력으로 조합 이벤트가 많은 고연령층은 상한 컷오프에 오탐된다. 이상치 판정은
항상 층 안에서 **단측 하한(one-sided lower floor)** 으로만 적용하며, 층을 모르는 응답(UA 위조 가능 포함)은
"가장 관대한 층" 기준으로 봐야 오탐이 안 는다.

### 2.2 평균±표준편차가 아니라 예측구간

새 응답 하나가 인간 분포에서 벗어났는지는 신뢰구간이 아니라
예측구간(prediction interval)으로 판단한다.

  예측구간 = 평균 ± t(자유도 n-1) × s × sqrt(1 + 1/n)

- n=13(현재 아이폰 층): 99% 예측구간 반폭 = 3.17 × s
- n=30: 2.80 × s, n=60: 2.68 × s

표본이 작을수록 구간이 넓어지는 게 정상이다. n=13에서 좁은
임계값을 박으면 그 자체가 오탐 제조기다. 음절당 비율은
오른쪽 꼬리가 긴 분포라(12/17 추가 60대 이상 천지인 7.56회처럼 수정·재입력·연령 효과가 비율 상단을 키움 — Yan & Tourangeau, 2008과 일치) 양측 상한 컷오프를 쓰면 고연령 성실 참여자를 오탐한다(`LIT-R4` `CF_LIT4` 검증). 따라서 로그 변환
후 단측 하한 구간을 잡거나, 중앙값·MAD 기반 로버스트 하한을 쓰되 `SG2` 토큰은 `999 bp` 클램프로 상단 초과 입력을 무해 수용해야 한다.
5음절 미만 짧은 답변은 비율이 불안정하므로 판정에서 제외하거나
가중치를 낮춘다(기존 분석 메모와 동일).

### 2.3 오탐률 주장은 3/n이 아니라 정확한 상한으로

층 안에서 오탐 0건일 때 오탐률의 단측 95% 상한
(Clopper-Pearson, 1 - 0.05^(1/n)):

| 층 표본 n | 오탐률 95% 상한 |
|---|---|
| 2 (12/17 오전 안드로이드 독립) | 77.6% |
| 3 (현재 PC) | 63.2% |
| 4 (현재 안드로이드 독립) | 52.7% |
| 5 (12/17 오전 안드로이드 전체) | 45.1% |
| 7 (현재 안드로이드 전체: 독립 4+자기실험 3) | 34.8% |
| 13 (12/16 아이폰) | 20.6% |
| 15 (현재 아이폰) | 18.1% |
| 25 (누적 전체 무오탐 가정) | 11.3% |
| 30 | 9.5% |
| 60 | 4.9% |
| 100 | 3.0% |
| 300 | 1.0% |

즉 지금 말할 수 있는 건 "아이폰 층(n=15) 오탐률 18.1% 미만"까지다.
"오탐 5% 미만"을 주장하려면 층당 60건에서 오탐 0건이 필요하다.
30건 게이트는 규칙 개정 시점으로는 맞지만, 오탐 수치 주장
시점으로는 이르다.

### 2.4 단일 신호가 아니라 우도비, 단 독립 가정 금지

composition 0 + keydown 0 + 통째 삽입이 동시에 나타나면 인간
분포에서는 매우 희귀하다. 다만 이 신호들은 독립이 아니다
(fill이면 셋이 한꺼번에 0이 된다). 확률을 그냥 곱하면 과장된다.
실무적으로는 신호 조합을 패턴으로 정의하고, 패턴별 인간 표본
빈도와 에이전트 표본 빈도의 비(우도비)를 실측표로 만드는 게 맞다.
Track B/C의 에이전트 세션이 그 분모·분자 재료다.

### 2.5 기저율을 넣어야 "벗어났다"가 판정이 된다

이상치 확률만으로는 부족하다. 실제 설문에서 대리 응답 비율이
낮으면, 오탐률 1%인 규칙도 잡아낸 것 중 상당수가 사람일 수 있다.
그래서 판정은 3단계가 현실적이다.

1. 정상: 층별 예측구간 안
2. 검토 태그: 신호 하나가 구간 밖 (자동 기각 없음)
3. 강한 의심: 패턴 전체가 인간 표본에서 관측된 적 없고
   에이전트 표본에서는 흔한 조합

자동 기각은 3단계에서도 설문 운영자 정책 문제이지 통계가
결정해 주지 않는다. 통계가 줄 수 있는 건 "이 패턴이 인간
표본 n건에서 0회, 에이전트 표본 m건에서 k회"라는 문장까지다.

## 3. 다음 수집에서 재면 좋은 것

- iOS: deleteContentBackward+insertText 쌍 개수, beforeinput
  isComposing 값 분포 (공개 기록끼리 어긋나는 지점)
- 안드로이드: 키보드 앱 자기보고와 composition 유무의 대응
  (SwiftKey류 무조합 키보드 비율)
- 전 층: 음절당 비율의 원자료(중앙값·MAD 계산용), 짧은 답변
  제외 기준 검증
- 에이전트 쪽: 같은 카운터로 잰 패턴 빈도표 (우도비 재료)

전부 카운트만으로 되므로 Zero-PII 하네스 방향과 충돌하지 않는다.

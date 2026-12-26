# SurveyGuard-KR 선행 사례와 포지셔닝 메모

작성: 2026-12-16 (Muse 자체 조사 메모)
목적: 발표·제안·README에서 "최초" 주장을 안전하게 쓰기 위한 근거 정리.
범위: 공개 웹·GitHub 공개 레포 검색 기준. 비공개 구현, 논문 전문 DB, 특허 DB는 포함하지 않음.

## 결론 한 줄

"설문 AI 탐지 한국 최초" 같은 넓은 주장은 위험하다. 설문 봇 탐지, 프롬프트 인젝션 미끼, 키스트로크 신호는 모두 선행 사례가 있다.
반면 **한글 IME 조합 이벤트(compositionupdate 등)를 대리 응답 탐지 신호로 실측한 공개 사례는 이번 검색에서 찾지 못했다.** 주장 범위를 여기로 좁히면 방어 가능하다.

## 안전하게 쓸 수 있는 문장

한국어 (발표·제안용):

> 설문 봇 탐지 자체는 기존 연구가 있으나, 한글 IME 조합 이벤트를 AI 대리 응답 탐지 신호로 사용해 에이전트 코호트와 인간 코호트를 실측 비교한 공개 사례는 조사 범위에서 찾지 못했습니다. SurveyGuard-KR의 기여는 이 한국어 입력 채널 특화 신호와, 무료 폼에서도 동작하는 행동 미끼 문항을 하나의 이원 구조로 묶어 실측한 데 있습니다.

영어 (README·해외 공유용):

> Survey bot detection is an established field. What we could not find in public sources is a measured evaluation of Korean IME composition events as a signal for detecting AI-agent proxy responses. SurveyGuard-KR combines that Korean input-channel signal with behavioral bait items that also work on free form platforms.

피해야 할 문장:

- "한국 최초 설문 AI 탐지" (넓고, 반박 사례를 찾기 쉬움)
- "IME 신호로 AI 응답을 100% 잡는다" (아래 한계 참조 — 벤치마크 인간 대조군이 합성·모사이고 실인간 표본은 `12/18 밤 기준` 누적 30건·외부 독립 27건 소규모 파일럿이며, 복사-타이핑 공격은 원리상 못 잡음)
- "오탐 0%"를 충분한 실제 사람 기준선처럼 쓰는 표현 (벤치마크 인간 대조군은 시뮬레이션이고, 실인간 표본은 `12/18 밤 기준` 누적 30건·외부 독립 27건 소규모 파일럿)

## 선행 사례 지도

### 1. 설문 봇 탐지 일반 (선행 있음)

- narslab/survey-bot-detection — 인센티브 온라인 설문의 11개 필터 파이프라인 + ML. 논문: Ruger et al., Data Science for Transportation (2026). 코드: https://github.com/narslab/survey-bot-detection , 논문: https://link.springer.com/article/10.1007/s42421-026-00158-4
- 통계적 탐지 문헌: Likert 문항만으로 봇을 잡는 비지도 방법(Falk, Huang, & Ilagan, 2024, PsyArXiv 프리프린트), 베이지안 잠재계층 모델 등. 즉 "응답 데이터만으로 봇 탐지"는 오래된 분야다.
- 실무 가이드: NN/g "Kick the Bots Out of Your Survey Data" https://www.nngroup.com/articles/survey-bots/

차별점: 이들은 플랫폼 위험 점수(reCAPTCHA 등), 응답 패턴, 행동 타이밍 중심. 한국어 입력 채널 신호는 없음.

### 2. 프롬프트 인젝션·미끼 문항 (선행 있음)

- Wang, C., Kernan Freire, S., Zhang, M., Wei, J., Goncalves, J., Kostakos, V., Sarsenbayeva, Z., Schneegass, C., Bozzon, A., & Niforatos, E. (2023/출판본). "Safeguarding Crowdsourcing Surveys from ChatGPT through Prompt Injection" (*PACM HCI*, https://doi.org/10.1145/3757503 ; 프리프린트 https://arxiv.org/abs/2306.08833) — 숨은 지시로 LLM 응답을 드러내는 기법과 오픈소스 도구.
- 즉 Track B의 숨은 DOM 지시(B1)는 아이디어 자체가 새롭지 않다. SurveyGuard의 기여는 한국 공공설문 맥락에서 은폐 프롬프트 조건까지 포함해 신호별 생존 여부를 실측한 것, 그리고 모드 붕괴 같은 코호트 신호를 찾은 것으로 잡아야 한다.

### 3. 키스트로크·입력 채널 신호 (인접 선행 있음, 단 IME 조합은 아님)

- 한국어 키스트로크로 LLM 도움 작성을 가린 가장 가까운 선행연구: Roh, Kumar, & Ngo (2025, IEEE IJCB, `arXiv:2507.22956`) 및 Roh & Kumar (2025, ICMLA, `arXiv:2509.24807`). 한국 대학생 69명(후속 50명)이 연구실 물리 키보드로 직접 작성·바꿔 쓰기·옮겨 치기(Transcribed = Copy-Type)를 수행할 때의 KeyDown/KeyUp 시간을 자모 단위로 분석했다. 다만 브라우저 IME 조합 이벤트(`compositionstart/update`), 모바일 가상 키보드, 웹 설문 에이전트는 다루지 않는다.
- 대규모 모바일 타이핑 공개 기준선: Palin et al. (2019, MobileHCI, `Typing37K`, 37,370명) 및 Leino et al. (2024, Zenodo, Aalto `ITE`, 55,416명)는 모바일 웹 브라우저 HTML/JS 환경에서 추천단어 바·자동교정 사용 시 `keydown` 밀도(`KSPC`) 하락을 실측했으나 영어·핀란드어 데이터이므로 한글 IME 조합 기준선으로는 쓸 수 없고 하한 꼬리 스트레스(`SS-R2`) 참고 자료로 사용한다.
- 키스트로크 타이밍으로 AI 저작을 판별하려는 시도와 그 반박: Condrey (2026), "On the Insecurity of Keystroke-Based AI Authorship Detection" https://arxiv.org/abs/2601.17280v1
  - 핵심 반박 두 가지: (a) 사람이 AI 글을 보고 그대로 타이핑하는 copy-type 공격은 운동 신호가 진짜라 못 잡는다. (b) 타이밍 분포를 흉내 낸 위조 공격도 통한다.
  - SG2에 대한 함의: SG2가 증명하는 것은 "한글 IME로 실제 입력이 일어났다"이지 "내용을 사람이 만들었다"가 아니다. 대리 응답 시나리오(에이전트가 폼을 직접 채움)에서는 유효하지만, 사람이 AI 답을 옮겨 타이핑하는 경우는 범위 밖이며, 인체 대조는 실인간 파일럿 — `12/18 밤 기준` 누적 30건(외부 독립 27건): `12/16` 초기 19건[연구자 본인 3건 포함] + `12/17` 안드로이드 독립 4건 · 아이폰 2건 + `12/18` 오전 안드로이드 2벌식 독립 1건 + `12/18` R26 이후~밤 아이폰 2건 · 안드로이드 2건([cohort-early-findings-ko.md](cohort-early-findings-ko.md)) — 외 `Track C`/`C-2` 대조군이 시뮬레이션임을 명시한다.
- 타이밍·브라우저 자동화 신호의 한계(`LIT-R8` 추가):
  - Kekatos et al. (2026, IEEE BigData BANDIT 워크숍 채택, `arXiv:2612.34291`)은 클라이언트 측 텔레메트리 없이 서버가 답변 시각·풀이 지연·정오답만 기록하는 CAPTCHA 환경에서(p.3), Searles 외(2023) 공개 자료에 맞춘 모형으로 시뮬레이션 생성한 합성 사람 스트림과 대조했을 때(p.1, p.5–6) 20,000 스트림·명목 0.1% 예산(보류 모사 사람 오탐률 0.8%, `n=50`) 기준 여러 사람의 풀이 시간을 섞어 베낀 봇(`pooled mimics`)은 42.7%, 사람 속도 대행(`farm relays`)은 15.9%만 잡혔고(p.7), 사람과 분포가 똑같은 봇은 같은 서버 기록만 보는 어떤 탐지기로도 사람과 같은 비율로만 표시되고(Proposition 1, p.4; 가까울 때는 `DRn ≤ FPRn + TV`), 한 사람의 시간 분포와 정확도를 함께 흉내 낸 봇은 통계량별 총변동 거리 추정치가 0.03 이하라 이 경우에 해당한다(p.7 §5.3). 서버 측 응답시간 단독 신호와 달리 `SG2`는 클라이언트 측 브라우저 DOM 조합 이벤트를 보지만, OS 수준에서 타이밍·입력을 함께 재현하는 공격에는 취약하다는 한계와 맞닿는다.
  - Choudhary et al. (2026, North East AI Agents Day 워크숍 채택, `arXiv:2607.26935`)은 실인간 마우스 CAPTCHA 풀이(`CaptchaSolve30k` 14,000+세션, 키 입력 없음)와 Claude+Playwright/MCP 에이전트(1,025세션)·합성 가우시안 봇(5,000건) 비교에서(p.2–4), 이진 탐지기가 에이전트를 사람으로 놓치거나(MLP 39.1%, SAINT 34.5%, RF 30.0%, p.5) 우연한 누락 특징에 기대며, 3클래스 분류에서 남는 최소 2특징(`mouse_event_rate`, `click_duration_std`)도 LLM 추론이 아니라 Playwright/CDP 자동화 API가 물리 입력 장치의 원시 `mousemove`·`wheel` 스트림과 클릭 유지시간 변동을 내지 않는 도구 흔적임을 보였다(p.1, p.5, p.10). `xdotool`·`PyAutoGUI`·macOS Accessibility API 같은 OS 수준 입력 주입과 비CDP 확장(`rtrvr.ai`)은 해당 연구의 위협 모델·시험 범위 밖이다(p.5, p.6, p.11). (두 논문 모두 원문에 한글·CJK IME 조합 이벤트 언급은 없고 CAPTCHA·일반 웹 과제 조건이라 SurveyGuard-KR 한글 설문 실측과 조건이 다르다.)
- IME composition 이벤트 자체는 웹 개발에서 입력 처리용으로 널리 쓰이는 표준 이벤트다. 동료심사 연구에서 한글·CJK IME 조합 이벤트를 사람/설문 에이전트 판별 신호로 사용한 공개 사례가 확인되지 않았다는 점이 `SG2`의 정확한 차별 범위다([참고문헌 147선](references-ko.md)).

### 4. 이름 충돌 주의

- SurveyGuard라는 이름의 다른 프로젝트가 이미 있다 (Devpost, 설문 품질 워크스페이스): https://devpost.com/software/surveyguard
- surveyshield-py / survey-shield (설문 봇 저항 점수 도구): https://pypi.org/project/surveyshield-py/0.4.1/
- 검색·발표 시 "SurveyGuard-KR" 전체 이름과 GitHub URL을 항상 같이 쓸 것.

## 그래서 방어선은 어디인가

아이디어(IME 이벤트) 자체는 단순하고, 알고 나면 누구나 구현할 수 있다. 저작권은 코드·문서만 보호한다. 남는 방어선:

1. **선행 공개 기록**: GitHub 커밋 타임스탬프. 학술 우선권 주장의 근거.
2. **실측 데이터와 코호트 설계**: 아이디어를 복사해도 75세션 벤치마크, 은폐 프롬프트 조건, 오탐 분석은 다시 쌓아야 한다. 단, 75·90세션 벤치마크 대조군이 합성·시뮬레이션이고 실인간 표본은 `12/18 밤 기준` 누적 30건(외부 독립 27건) 소규모 파일럿(층별 `n < 30~59`)에 그치는 현재 상태에서는 이 방어선이 약하다 — 층별 실제 사람 기준선 보강이 가장 큰 잔여 과제다.
3. **라이선스**: CC BY-NC-ND 4.0. 상업 복제는 법적 위반이라, 기업은 베끼기보다 협의해올 유인이 있다. 상업 적용은 별도 협의(dual licensing)라고 명시할 것.
4. **공개 범위 조절**: 원리는 공개하되 세부 임계값·튜닝·원본 코호트 데이터는 비공개로 남기는 선택지가 있다. 현재 레포는 전부 공개 상태이므로, 알리기 전에 이 경계를 정할 것.

## 발표 전 체크리스트

- [ ] "최초" 문장을 위 안전 문장으로 교체했는가
- [ ] 인간 대조가 합성/시뮬레이션임을 수치 옆에 같은 강도로 적었는가
- [ ] copy-type 공격(사람이 AI 답을 타이핑)은 범위 밖임을 밝혔는가
- [ ] 붙여넣기·음성입력·자동완성 사용자의 오탐 경로를 한계로 적었는가
- [ ] 공개 범위(임계값·원본 데이터) 경계를 정했는가
- [ ] 이름은 SurveyGuard-KR + 레포 URL로 표기했는가

## 검색 기록 (2026-12-16)

- "GitHub IME composition event bot detection survey compositionupdate" — 탐지 용도 사례 없음. IME 이벤트는 입력 처리 맥락만 등장.
- "한글 IME 조합 이벤트 봇 탐지 설문 대리응답" — 해당 사례 없음. 일반 설문 봇 가이드만 등장.
- "keystroke dynamics IME composition CJK bot detection isComposing fraud" — 키스트로크 타이밍 문헌만 등장, IME 조합 탐지는 없음.
- 설문 봇 탐지 레포·논문 검색 — narslab 등 선행 다수 확인.

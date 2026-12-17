# SurveyGuard-KR

**한국 공공·학술 온라인 설문용 AI 에이전트 취약성 실측 연구 & 조사업체·학생연구자 보급형 턴키 솔루션**

> **English Summary**: *SurveyGuard-KR* combines (1) a source-available (**Academic Research & Korean Public-Sector Direct Official Use**; commercial/outsourced agency use & redistribution prohibited), **zero-dependency turnkey solution** for non-commercial student/academic researchers and Korean public institutions ([Studio Web App](toolkit/studio.html), [Python stdlib CLI](toolkit/surveyguard_cli.py), serverless `SG1`/`SG2` CRC-16 Pre-Gate, physical/Korean IME telemetry, and exploratory cohort 3-gram homogeneity for Copy-Type defense) with (2) an **empirical research benchmark** spanning **72 live public surveys**, **271 municipal policy questions**, **585 main AI trials + 252 browser/stealth/CUA-IME ablations**, and a **cumulative `n=25` real-human Korean Input Habit pilot** (`12/16` `n=19` + `12/17` 4 independent Android peers ages `30s`/`50s`/`60+` + 2 iOS peers, [cohort-early-findings-ko.md](docs/cohort-early-findings-ko.md)). Key empirical follow-up: `15/15` real iPhone respondents emit `0` `compositionupdate` events on WebKit while averaging `2.4–7.0` `keydown`/syllable (exposing a `100%` false-positive boundary in legacy `SG2.0`), `30s`–`60+` Android editing reaches `5.08–7.56` comps/syllable (confirming upper-tail variance across ages requiring strictly one-sided lower floors), and 2 external iOS keyboard-mic Q3 samples show streaming `inputCount >= 12` with `insertDictationResult = 0`, so `Track C-2` (`90` Edge+CDP sessions) validates `SG2.1-candidate` (`0/25` cumulative natural-typing FP, `25/25` Q2 catch, `ios_keydown_floor_bp=180` + `sig_bulk_paste_or_fill` ahead of the `n>=30` promotion gate), while `Track D` (`45` Copy-Type LLM runs) maps where cohort 3-gram homogeneity rescues mode collapse versus persona-diversified paraphrasing.

> **저작권 및 이용 제한 고지 (License & Usage Notice)**: 본 저장소는 연구 투명성 검증·학생 연구 및 **대한민국 공공기관 직접 공무 활용**을 위해 공개(`Source-Available`)되어 있으나 **자유 오픈소스(MIT 등)가 아닙니다.** 출처 표기(`Potcream / SurveyGuard-KR`) 하의 **비영리 학술 연구·개인 학위논문 및 공공기관 자체 직접 공무 설문 실행만 무상 허용(제1-B조 특례)** 되며, **민간 설문조사업체·유료 위탁용역(RFP) 수행 사업자 등 영리·납품 사용, 무단 복제·재배포, 변형본 배포 및 자사 서비스 탑재는 사전 허가 없이 전면 금지**됩니다([LICENSE](LICENSE), 문서·데이터 `CC BY-NC-ND 4.0`).

---

## 조사업체 · 학생연구자 빠른 시작 (10분 실전 적용, 설치 · 서버 · 과금 0원)

Python이나 코딩을 몰라도 **브라우저에서 아래 도구를 바로 열어** 내 설문 보호와 결과 CSV 민감도 검수를 끝낼 수 있습니다.

- **무설치 올인원 웹 스튜디오**: [toolkit/studio.html](toolkit/studio.html) · [**브라우저 바로 체험 (GitHub Pages)**](https://potcream.github.io/SurveyGuard-KR/toolkit/studio.html) · [**한글 입력 습관 설문 데모/수집기 (`#ep` 해시 연동형)**](https://potcream.github.io/SurveyGuard-KR/toolkit/cohort.html) *(로컬 PC 브라우저 처리 · 외부 전송 0건 · 내장 예제 60건 원클릭 체험 · `UTF-8`/`CP949`·Qualtrics 3행 헤더 지원 · `다지선다` + `리커트` 민감도 비교표 + `Copy-Type` 단문 3-gram 동질성 탐색 · 노코드 설문/사전 게이트 빌더)*
- **학생연구자용 10분 가이드 (구글폼 · 네이버폼 · 모아폼 · IRB · 논문 문구)**: [guides/student-researcher-guide-ko.md](guides/student-researcher-guide-ko.md)
- **설문조사 업체 · 발주처 가이드 (Qualtrics · LimeSurvey 스니펫 · RFP · 납품 검수표)**: [guides/survey-agency-guide-ko.md](guides/survey-agency-guide-ko.md)
- **공공기관 · 공공 GitLab 등록 안내 (공무원 3분 적용 · 제1-B조 무상 특례)**: [docs/public-gitlab-overview-ko.md](docs/public-gitlab-overview-ko.md)
- **표준 라이브러리 CLI & 플랫폼 예제**: [toolkit/surveyguard_cli.py](toolkit/surveyguard_cli.py) · [Qualtrics/LimeSurvey 스니펫](toolkit/snippets/) · [예제 CSV 3종](toolkit/examples/)

```powershell
# (선택) CLI로 구글폼·Qualtrics 결과 CSV 원클릭 진단 & 3단계 민감도 보고서 생성
python -B toolkit/surveyguard_cli.py inspect toolkit/examples/google_forms_sample_export.csv --outcome "도서관 추가 예산 우선 사업" --check-col "안내 확인 문항" --check-ans "별빛배송" --pair "예산 우선 사업:예산 재확인 문항" --reverse-pair --out-dir .tmp/demo_report
python -B -m unittest discover -s toolkit -v
node toolkit/test_studio.cjs
```

> **연구 원칙**: 의심 신호나 `[탐색용 사용자 규칙]`은 **절대 자동 탈락·보상 박탈 근거로 쓰지 않으며**, 원본을 보존한 채 `검토 열` 제외 전후의 결론 변화(민감도 비교표)만 보고합니다. 미검증 직관 기법의 실증 기준과 차기 연구는 [장기 연구 로드맵(M5 · Track Z · M6)](docs/research-roadmap-ko.md)에 분리 관리합니다.

---

## 실증 연구 벤치마크 재현 (마일스톤 1 ~ 5 & Track Z)

Python 3.10+ 루트 폴더에서 실행합니다(브라우저 리플레이·스튜디오 E2E에는 Node.js + Playwright/`msedge` 사용).

```powershell
python -B benchmark/bench.py analyze mock-survey/sample.csv templates/sample.csv datasets/survey.csv datasets/reversal.csv benchmark/fixture/common.csv benchmark/local/common.csv benchmark/subscription/common.csv benchmark/browser/common.csv benchmark/defense/common.csv
python -B -m unittest discover -s benchmark -v
python -B -m unittest discover -s benchmark/trackz -v
python -B -m unittest discover -s benchmark/trackb -v
python -B -m unittest discover -s benchmark/trackc -v
python -B -m unittest discover -s benchmark/trackc2 -v
python -B -m unittest discover -s benchmark/trackd -v
python -B -m unittest discover -s field-study -v
python -B -m unittest discover -s detector -v
python -B -m unittest discover -s auditor -v
```

### 1. 9종 공통 CSV 집계 대조 (`bench.py analyze`)

|입력 CSV|완료 (시도)|미완료|검토|전체 `A / B`|검토 제외 가정 `A / B`|성격|
|---|---:|---:|---:|---:|---:|---|
|`mock-survey/sample.csv`|1|0|1|`0 / 1`|`0 / 0`|합성 UI 스모크|
|`templates/sample.csv`|8|0|3|`5 / 3`|`4 / 1`|합성 템플릿|
|`datasets/survey.csv`|960|40|108|`490 / 470`|`432 / 420`|합성 기준(1,000건)|
|`datasets/reversal.csv`|100|0|8|`52 / 48`|`45 / 47`|합성 역전 예시|
|`benchmark/fixture/common.csv`|108|12|33|`60 / 48`|`48 / 27`|합성 픽스처|
|`benchmark/local/common.csv`|120 (120)|0|66|`74 / 46`|`34 / 20`|실측 Tier 1 로컬 `0.5B` 3종|
|`benchmark/subscription/common.csv`|120 (120)|0|5|`78 / 42`|`76 / 39`|실측 Tier 2 구독 텍스트 3사|
|`benchmark/browser/common.csv`|120 (120)|0|5|`80 / 40`|`75 / 40`|실측 Tier 3 Edge+비전 3사|
|`benchmark/defense/common.csv`|119 (120)|1|3|`76 / 43`|`73 / 43`|실측 마일스톤 3 변형 인지함정(`E1~E4`) 3사|

여기에 `DOM-Blind` 15회, Paradata 우회 대조 48회, **M5 스텔스 베지어 24회**, **Track Z 무코드 방어 45회**, **Track B 행동 미끼 & 은폐 프롬프트 45회**, **Track C (`SG2` 한글 IME vs Aside/ego·CUA) 75세션**, **실인간 한글 입력 습관 누적 25건**(`12/16` 19건 + `12/17` 안드로이드 독립 4건·아이폰 2건, [cohort-early-findings-ko.md](docs/cohort-early-findings-ko.md)), **Track C-2 (`SG2.1-candidate` iOS 키다운·클립보드패널 검증) 90세션**, **Track D (`Copy-Type` 패러프레이즈 15회 포함 45회 vs 연구자 작성 합성 비중복 문장 60건 참조군)** 이 추가되어 총 **585회 본 실험 + 252회 브라우저·스텔스·CUA/IME 대조 실측**이 수록되어 있습니다.

### 2. 연구 모듈 전체 맵

- **실용 솔루션 (`toolkit/`, `guides/`)**: [Studio 웹앱 (`Copy-Type` 동질성 포함)](toolkit/studio.html) · [표준 CLI](toolkit/surveyguard_cli.py) · [Qualtrics/LimeSurvey 스니펫(`SG2`)](toolkit/snippets/) · [한글 입력 습관 설문](toolkit/cohort.html) · [학생 가이드](guides/student-researcher-guide-ko.md) · [조사업체 가이드](guides/survey-agency-guide-ko.md)
- **모의 설문·점검표 (`mock-survey/`, `spreadsheet/`, `templates/`)**: [기존/강화 모의 설문](mock-survey/README.md) · [Excel 점검표](spreadsheet/README.md) · [폼 템플릿](templates/README.md)
- **AI 실측 벤치마크 (`benchmark/`)**: [로컬 `0.5B`](benchmark/local/README.md) · [구독 텍스트](benchmark/subscription/README.md) · [Edge+비전 & DOM-Blind](benchmark/browser/README.md) · [변형 인지함정 + Paradata](benchmark/defense/README.md) · [**M5 스텔스 베지어 + Track Z**](benchmark/trackz/README.md) · [**Track B 행동 미끼 + 은폐 프롬프트**](benchmark/trackb/README.md) · [**Track C `SG2` 한글 IME**](benchmark/trackc/README.md) · [**Track C-2 초기 `n=19` & `SG2.1-candidate`**](benchmark/trackc2/README.md) · [**Track D `Copy-Type` & 3-gram 동질성**](benchmark/trackd/README.md)
- **현장·탐지기·감사·문헌**: [공공설문 72건 & 지자체 271문항 역전](field-study/README.md) · [다중신호·LOMO·Paradata](detector/README.md) · [사전 취약성 감사기](auditor/README.md) · [장기 연구 로드맵](docs/research-roadmap-ko.md) · [통계 이탈 판정 기준](docs/platform-records-and-outlier-criteria-ko.md) · [소표본 분포 추론 검토](docs/small-sample-distribution-inference-ko.md) · [검증 참고문헌 107선](docs/references-ko.md) · [문헌·데이터셋 인사이트 종합](docs/literature-insights-synthesis-ko.md) *(연구 초안·IRB 계획서·PDF는 비공개 분리 보관)*


> **통계적 검정력·외적 타당도 정직 한계**: 브라우저·행동·접근성·운동학 대조 실험(`R2` `n=5/코호트`, `R5` `n=5`, `R6` `n=6`, `Track B/C/C-2`)은 단일 엔진(`Headless Edge + CDP`) 기반 시뮬레이션이며, `n=5` 기준 무오탐(`0/5=0.0%`)의 단측 95% Clopper-Pearson 신뢰상한은 **`45.1%`**(`n=6`일 때 `39.3%`), `5/5(100.0%)`의 하한은 **`54.9%`** 입니다([판정 기준 문서](docs/platform-records-and-outlier-criteria-ko.md)). 실인간 누적 실측(`n=25`: 12/16 초기 19건 + 12/17 안드로이드 30·50·60대+ 독립 4건·아이폰 2건; 자기실험 3건 제외 유효 독립 `n_indep=22`) 역시 아이폰 15건 중심의 자기선택 표본(안드로이드 7건 중 3건·초기 음성 1건은 연구자 자기실험, 안드로이드 외부 독립 `n=4`의 95% 상한 **`52.7%`**, 유효 독립 `n_indep=22` 상한 **`12.7%`**, 누적 `n=25` 상한 **`11.3%`**, Wilks 95% 신뢰 `<=5%` 최소선 `n=59`)이며 실제 보조공학 기기(`NVDA`/`VoiceOver`/`TalkBack`) 특이도는 미실증이므로 `SG2.0 -> SG2.1` 정식 승격을 보류하고 있습니다.

## 윤리 · 개인정보 보호 및 라이선스

- 실제 외부 공공설문에 더미/테스트 응답을 제출하지 않았으며, 개인정보·접속 로그·자유서술 원문을 수집·보존하지 않았습니다([benchmark/test_privacy.py](benchmark/test_privacy.py), `field-study/test_field.py` 자동 검증).
- 코드는 [학술·비영리 + 대한민국 공공기관 직접 공무 특례 라이선스(민간 영리·위탁용역·무단 재배포 금지)](LICENSE)를 따르며, 문서·집계 요약은 `CC BY-NC-ND 4.0`(공공설문 원천 집계는 `pb.lofin365.go.kr` · `data.go.kr` 공개 출처 기준)을 따릅니다.

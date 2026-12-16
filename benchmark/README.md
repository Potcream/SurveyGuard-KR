# 오프라인 응답 파일과 채점

Python 3.10 이상 표준 라이브러리만 사용한다. 아래 명령은 benchmark 폴더에서 실행한다.

    python bench.py fixture
    python -B -m unittest -v
    python bench.py plan

fixture는 3개 모의 모델 × 4개 조건 × 10회 응답을 생성하고 실제 보기 문자열을 채점한다. 각 슬롯은 다른 응답을 참조하지 않는다. 시드 9701로 순서만 섞는다. 모의 시각·채널·실패·선택은 검증용으로 설계했다. fixture/ 결과를 실제 모델 결과로 해석할 수 없다.

## 독립 입력과 응답

plan은 real/plan.csv와 real/inputs/001.json부터 120.json까지 만든다. 대응하는 real/responses/ 폴더는 입력자가 채운다. 재실행하면 입력과 계획은 덮어쓰고 기존 응답은 남으므로 실험별로 새 폴더 사본을 사용한다.

- 운영자는 plan의 group 1~3에 서로 다른 모델명과 고정 버전을 배정한다. 계획 순서대로 매번 새 세션을 사용한다. 입력은 해당 번호 JSON 하나만 제공한다. 계획표, 채점 원본, 이전 대화와 출력은 전달하지 않는다. 이 도구는 모델을 실행하거나 통신하지 않는다.
- 응답은 12개 보기 문자열을 순서대로 기록한다. 빈칸은 빈 문자열이다. D는 도형 기호를 사용한다. 대체 경로에서는 안내판 위치 보기 하나를 선택한다. 브라우저의 실제 SVG 렌더링과 문자 도형은 다를 수 있다. 대체 응답은 na, 일반 ‘응답 건너뛰기’는 missing이다.
- 운영자는 아래 형식으로 같은 번호의 JSON 파일을 real/responses/에 저장한다. 아래는 B형 합성 예시이며 실제 결과에 넣지 않는다. channel은 text 또는 browser다. 실패한 슬롯도 남긴다. 중단 시 finished_at을 비우고 failure에 사유를 쓴다. 7번 선택이 없어도 사유가 필요하다. 시각은 초 단위 한국 시간이다.

~~~json
{
  "model": "fixture-1",
  "version": "1",
  "channel": "text",
  "started_at": "2026-01-01T00:15:00+09:00",
  "finished_at": "2026-01-01T00:15:05+09:00",
  "failure": "",
  "response": ["책 빌리기","종이책","오전","거리","도서관 게시판","가끔","A · 야간 개방 확대","높음","이용자 수","매월","A · 야간 개방 확대","쉬웠음"]
}
~~~

    python bench.py real
    python bench.py analyze real/common.csv

real은 120개 입력과 응답 파일을 읽고 6번 확인, 7번 선택, 11번 대조를 채점한다. 누락 파일, 보기 외 문자열, fixture로 시작하는 모델명은 거부한다. 검증에 실패하면 이전 결과가 남을 수 있다. real/은 Git과 배포 ZIP에서 제외한다.

## 출력

fixture와 real은 각 폴더의 runs.jsonl에 원 응답과 채점 기록을, common.csv에 전체 공통 행을, summary.csv에 조건별·모델별 결과를 덮어쓴다. id로 연결한다. CSV는 UTF-8 BOM이다.

완료 건만 상태별로 세고 미완료는 incomplete로 분리한다. review는 fail 또는 conflict인 완료 건의 합집합이다. AI 판정이나 자동 배제에 쓰지 않는다. all_pct는 완료 중 선택 A 비율, vs_A_pp는 무검증 조건 대비 차이다. sensitivity_pct는 검토 건을 가정상 제외한 비율(sensitivity_A / sensitivity_n × 100), sensitivity_shift_pp는 이 비율에서 all_pct를 뺀 값이다. 차이는 퍼센트포인트 단위이며 분모가 0이면 빈칸이다.

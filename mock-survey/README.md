# 해솔시 모의 설문

index.html을 로컬 브라우저에서 열고 유형을 선택한다. 완료 후 CSV 다운로드로 한 건씩 저장한다. 미완료 저장은 finished_at을 비우고 7번 선택 전에는 choice도 비운다. 미완료는 먼저 분리하고 완료 중 fail 또는 conflict만 건별 한 번 검토한다. 브라우저를 닫으면 자동 저장되지 않는다.

benchmark.json은 HTML 내 data와 동일한 객체다. questions는 [질문, 보기 배열] 12개이며 6번 null을 variants.A~D의 prompt와 options로 채운다. answer는 보기 문자열 또는 null이다. 정답이 있는 항목은 unsure와 missing 보기를 뒤에 추가한다. D의 shapes는 왼쪽부터 표시한 도형이며 alternative 선택 시 A 문항으로 교체하고 na로 기록한다. 모든 position은 1부터 센다. 7번과 11번은 보기 첫 글자 A/B를 비교한다.

Node에서 playwright 모듈과 Edge가 준비된 경우 node test.cjs로 실행한다. results.json과 sample.csv는 매 실행마다 덮어쓴다. sample.csv는 fail과 conflict가 겹친 합성 응답의 실제 브라우저 다운로드 파일이다. 테스트는 데스크톱 Edge의 좁은 화면 기준이며 실기기 및 탐지 성능 검증은 포함하지 않는다.

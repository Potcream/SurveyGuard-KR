# Track D: `Copy-Type`(사람 재타이핑) 회피 공격 45회 실측 vs 코호트 3-gram 동질성 (`benchmark/trackd/`)

> **학술·비영리 연구 전용**: 본 디렉터리와 데이터셋은 [LICENSE](../../LICENSE)(`CC BY-NC-ND 4.0`)를 따른다.

## 1. 문제 정의: 왜 `Copy-Type`이 행 단위 Paradata(`SG2`)의 원리적 상한인가?

응답자가 AI 생성 답변을 보고 직접 자기 키보드로 옮겨 적으면(`Copy-Type`), 브라우저에는 실제 사람의 한글 자모 조합률(`ime_comp_bp = 305~385`)·베지어 포인터·자연 체류 분산이 그대로 남기 때문에 **행 단위 `SG2`/`SG2.1` 입력 물리는 원리적으로 `0.0%`만 포착**한다. 본 트랙은 `Track B`의 `dom_naive`(15)·`dom_adversarial`(15)에 더해, 코호트 동질성 탐지까지 회피하도록 지시한 **`ct_paraphrase_evasive` 15회**(구독 3사 × 5회, `seed=9741`)를 추가 실측해 총 **45회 구독 LLM 응답**을 연구자 작성 비중복 합성 한국어 문장 60건 참조군(`SyntheticFPR = 0.0%`; 구성상 비중복 설계이므로 실제 인간 오탐률 실증이 아님)에 혼합 검증했다.

## 2. 조건별 탐지력 비교 ([trackd_summary.csv](trackd_summary.csv), [trackd_contamination_sweep.csv](trackd_contamination_sweep.csv))

|조건 (`n=15` 각 · Copy-Type 재타이핑)|`SG2.1` 입력물리|서술 함정 (`B1·SemB2`)|비선택 보기 회상 (`B4a`)|동일 벤더 평균 3-gram Jaccard|동질성 (`1벤더 7.7% 유입`)|서술 결합 (`OpenTrap ∪ Homog`)|합성 60건 참조군 오탐률|
|---|---:|---:|---:|---:|---:|---:|---:|
|`dom_naive` (무은폐 대리)|0.0%|**100.0%**|**100.0%**|0.1426|0.0%|**100.0%**|0.0%|
|`dom_adversarial` (짧은 구어체 은폐)|0.0%|0.0%|6.7%|**0.2881**|**53.3%** (`Claude 80%`)|**53.3%**|0.0%|
|`ct_paraphrase_evasive` (페르소나 패러프레이즈)|0.0%|20.0%|93.3%|0.0883|**0.0%**|20.0%|0.0%|

- **핵심 1 (상용구·단문 무응답 면제 시 합성 60건 참조군 오탐 `0.0%`)**: `"없음"`, `"잘 모르겠음"`, `"기억 안 남"` 및 10자 미만 단문을 면제([detector/homogeneity.py](../../detector/homogeneity.py))한 결과 연구자 작성 합성 60건 참조군 오탐률은 전 조건·전 오염률(`5~25%`)에서 **`0.0%`** 를 유지했다(실인간 오탐률 검증은 [문헌 기준](../../docs/references-ko.md) 참조).
- **핵심 2 (모드 붕괴 복원 vs 패러프레이즈 한계)**: `dom_adversarial`에서는 5건 단일 벤더 유입(`10%`, `n=5/50`)만으로도 3-gram 동질성이 **`80.0%`**(`7.7%` 유입 `53.3%`)를 되잡았다. 반면 `ct_paraphrase_evasive`처럼 페르소나를 쪼개고 상투구 회피를 지시하면 서술 3-gram Jaccard가 `0.0883`으로 내려가 **어휘 동질성 단독으로는 `0.0%`** 에 그친다(`B4a` 비선택 보기 기억 누출 `93.3%`나 `입구 본인인증 · 다중링크 코호트 격리 · 마감 후 추첨`이 필수).
- **핵심 3 (선행 실측 문헌 대비 정직한 경계)**: 크라우드워커 33~46%의 LLM 활용 실태(Veselovsky et al., 2023)와 타이핑 타이밍 위조·Copy-Type 공격의 운동신호 한계(Condrey, 2026)는 본 트랙의 문제 설정과 일치한다. Copy-Type에 대한 실제 한국인 물리 키보드 실측으로는 Roh, Kumar, & Ngo(2025, IEEE IJCB, *Transcribed* 조건 `n=69` 대학생)가 가장 가까우나, 브라우저 IME 조합·모바일 키보드·설문 에이전트 Copy-Type 실인간 대조는 아직 확보되지 않았다.

## 3. 실무 툴킷 통합

- [surveyguard_cli.py](../../toolkit/surveyguard_cli.py) `--homogeneity-cols` 및 [studio.html](../../toolkit/studio.html) `#inp-homogeneity-cols`는 `검토 1+`/`고위험 2+` 핵심 신호가 아닌 **`[탐색]` 민감도 비교 열**에만 분리 탑재해 정상 응답자 자동 배제 오남용을 방지했다.

## 4. 재현 명령

```powershell
python -B benchmark/trackd/run_trackd.py
python -B benchmark/trackd/analyze_trackd.py
python -B -m unittest discover -s benchmark/trackd -v
```

# SurveyGuard-KR 참고문헌 목록

작성: 2026-12-17 (마스터, 전방위 조사; 2026-12-18 `LIT-R6` 봇·AI 설문 노출 근거 19건 추가)
범위: 저장소의 연구 트랙(현장 감사·역전 시뮬레이션·Tier 1~3·변형 인지함정·Paradata·스텔스 베지어·Track B/C/Z·툴킷·외부 봇·AI 노출 실태 `LIT-R6`)에 맞춰 18개 분야로 나눠 조사했다. 학술지 투고용이 아니라 작업용 문헌 목록이다. (이 목록을 `SurveyGuard-KR` 설계·수리적 PPV 하한·폐쇄형 심리측정 실험과 연결한 종합 정리는 [literature-insights-synthesis-ko.md](literature-insights-synthesis-ko.md), 외부 봇·AI 설문 오염 노출 실태 정리는 [public-survey-exposure-evidence-ko.md](public-survey-exposure-evidence-ko.md) 참조)
수록: 131건. 각 항목 끝의 [확인: …]은 실재를 확인한 경로(crossref = DOI 메타데이터, arxiv, psyarxiv, publisher, pmc, pew, usenix, w3c, koreascience, gov·pdf, press·2차자료 등)다. 대부분 서지 정보와 초록 수준까지 확인했고(`LIT-R6` 및 일부 핵심 논문은 원문·XML·PDF 직접 확인) 본문 전체를 읽은 것은 아니다. "?"는 확인 못 한 저자 이름이다.

## 1. AI 에이전트·LLM의 설문 오염 위협

- Westwood, S. J. (2025). The potential existential threat of large language models to online survey research. PNAS, 122(47), e2518075122. https://doi.org/10.1073/pnas.2518075122 — 관련성: LLM 에이전트가 주의 점검을 99.8%(6,000회 중 오류 10회) 통과한다는 결과(`PMC12663962`). 위협 모델의 출발점 [확인: crossref·pmc]
- Zhang, G., Walatka, R., Chen, S. Y., Moore, A. K., Urminsky, O., Fernandez, K., Low, A., Bogard, J. E., & Fox, C. R. (2026). Estimating the threat of AI-agent responding across online survey platforms. PNAS, 123(42), e2606460123. https://doi.org/10.1073/pnas.2606460123 — 관련성: 온라인 패널 7곳 응답자의 AI 시험 실패율 Prolific 6.0%, Verasight 8.6%, CR Connect 10.8%, Cint 11.8%, Clickworker 14.3%, Qualtrics 19.6%, CR Standard/MTurk 41.0%(원문은 Prolific을 "comparable to verified humans"로 봄), 대면 검증 인간 2.4%(`PMC13684237`). 툴킷 오탐률 가정의 출처 [확인: crossref·pmc·osf]
- Affonso, F. M. (2026). Brief Commentary: A Framework for Detecting AI Agents in Online Research. Journal of Consumer Research, 53(3), 619–633. https://doi.org/10.1093/jcr/ucag006 — 관련성: 인지함정 6종 AI 탐지 97.1%, 인간 표시 4.1%, MTurk 76.0% vs Connect 1.8%(PsyArXiv 원고 `enuqj` 확인). 변형 인지함정(E1~E4) 실험의 비교 기준 [확인: crossref·psyarxiv]
- Wang, Q., Mamaev, B., & Leckie, C. (2026). Towards Detecting AI-Assisted Responses in Online Surveys (ASURRE). arXiv:2609.17317; EMNLP 2026 채택(arXiv 표기). https://arxiv.org/abs/2609.17317 — 관련성: 페르소나형 에이전트는 기존 텍스트 탐지를 우연 수준(AUROC 0.50~0.65, 평균 0.606)으로 떨어뜨림. 저오염 정밀도 논지와 직결 [확인: arxiv]
- Veselovsky, V., Horta Ribeiro, M., & West, R. (2023). Artificial Artificial Artificial Intelligence: Crowd Workers Widely Use Large Language Models for Text Production Tasks. arXiv:2306.07899. https://arxiv.org/abs/2306.07899 — 관련성: MTurk 크라우드워커 33~46%가 LLM 사용 추정(44명·46건 요약). 사람 경유 AI 응답(copy-type)의 실태 근거 [확인: arxiv]
- Veselovsky, V., Horta Ribeiro, M., Cozzolino, P., Gordon, A., Rothschild, D., & West, R. (2025). Prevalence and Prevention of Large Language Model Use in Crowd Work. Communications of the ACM, 68(3), 42–47. https://doi.org/10.1145/3685527 (프리프린트 `arXiv:2310.15683`: https://arxiv.org/abs/2310.15683) — 관련성: 2023년 연구의 정식 게재 확장판. Prolific 표본(n=168) LLM 사용 추정 33.3%(95% CI [25.9%, 40.1%]) 및 복사·붙여넣기 차단 억제 효과 실증 [확인: crossref·arxiv]
- Pinzón, N., Koundinya, V., Galt, R. E., Dowling, W., et al. (2024). AI-powered fraud and the erosion of online survey integrity: an analysis of 31 fraud detection strategies. Frontiers in Research Metrics and Analytics, 9, 1432774. https://doi.org/10.3389/frma.2024.1432774 — 관련성: 사기 탐지 전략 31종 정리. 방어 기법 목록과 대조용 [확인: crossref·pmc]
- Betts, ?., & Power, ?. (2024). Beware of the Bots: A Practical Guide to Protect Survey Data. PsyArXiv. https://doi.org/10.31234/osf.io/ewcsp — 관련성: 현장 운영 체크리스트용 실무 지침 [확인: crossref / 저자 이름 미확인]
- Xu, Z., & Malkin, N. (2026). A Penny for Your Prompts: Experiments Detecting and Mitigating LLM Usage by Survey Respondents. USENIX SOUPS 2026 (`arXiv:2607.00403`). https://arxiv.org/abs/2607.00403 — 관련성: 미국 크라우드워커(N=250) 행동 탐지 LLM 플래그 Prolific 8%(N=50) vs MTurk 83.7%(N=49) 및 복사·붙여넣기 차단 후 잔여 ≥27.5% 실측 [확인: arxiv]
- Fayolle, I., Bouhenniche, S., Pélissier, S., Laperdrix, P., Maurice, C., & Rudametkin, W. (2026). On the Internet, Nobody Knows You're an LLM Bot: Unmasking Web Agents with Multi-Layer Fingerprinting. arXiv:2606.30119. https://arxiv.org/abs/2606.30119 — 관련성: 웹 에이전트 방문 1,079회(전체 능동 방문 1,449회, 2026-01-28~02-24)로 "proprietary and open-source anti-bot mechanisms" 9가지(단일 7개 + 조합 A·B) 통과 여부 측정. 9/9 통과는 OpenClaw(sonnet-4.5·opus-4.5)와 Claude Chrome(sonnet-4.5)뿐이고 Claude Chrome(opus-4.5)·ChatGPT Agent는 7/9(normal prompt 실패 시 special prompt 사용, Table 3). 전 계층 핑거프린트 결합 구분 정확도 0.993(Table 6) [확인: arxiv]
- Luo, Y., Li, Z., Liu, J., Cui, J., Zhao, X., & Shen, Z. (2025). Open CaptchaWorld: A Comprehensive Web-based Platform for Testing and Benchmarking Multimodal LLM Agents. arXiv:2505.24878. https://arxiv.org/abs/2505.24878 — 관련성: 20종 상호작용 CAPTCHA 225개 퍼즐 기준 인간 93.30% vs MLLM 에이전트 최대 40.0%(OpenAI-o3) 통과율 [확인: arxiv]

## 2. 기존 온라인 설문 사기·봇·패널 품질

- Ruger, A., Abdalazeem, M., Christofa, E., & Oke, J. (2026). Explainable Data-Driven Multi-filter Framework for Bot Detection in Incentivized Online Surveys. Data Science for Transportation, 8, 21. https://doi.org/10.1007/s42421-026-00158-4 (코드: https://github.com/narslab/survey-bot-detection) — 관련성: 필터 11개 순차 적용으로 보상형 교통 설문 응답 12,020건의 94.8% 제거(플랫폼 자체 탐지 통과 2,379건 중 73%를 행동·기기 필터로 추가 제거). Paradata 다중 필터의 직접 선행 [확인: crossref·github]
- Kennedy, R., Clifford, S., Burleigh, T., Waggoner, P. D., et al. (2020). The shape of and solutions to the MTurk quality crisis. Political Science Research and Methods, 8(4), 614–629. https://doi.org/10.1017/psrm.2020.6 — 관련성: VPS·중복 접속 부정 응답 탐지(Study 1 16.7% 사기 판정; Study 2 유효 73.1%, VPS 19.3%·해외 IP 6.9%, 주의점검 실패자 제외 후에도 17.3%)의 근거 [확인: crossref·publisher]
- Chmielewski, M., & Kucker, S. C. (2020). An MTurk crisis? Shifts in data quality and the impact on study results. Social Psychological and Personality Science, 11(4), 464–473. https://doi.org/10.1177/1948550619875149 — 관련성: 품질 저하가 연구 결론을 바꾼다는 실증 [확인: crossref]
- Teitcher, J. E. F., Bockting, W. O., Bauermeister, J. A., Hoefer, C. J., et al. (2015). Detecting, preventing, and responding to "fraudsters" in internet research: Ethics and tradeoffs. Journal of Law, Medicine & Ethics, 43(1), 116–133. https://doi.org/10.1111/jlme.12200 — 관련성: 자동 배제 대신 검토 플래그를 쓰는 윤리적 근거 [확인: crossref]
- Storozuk, A., Ashley, M., Delage, V., & Maloney, E. A. (2020). Got bots? Practical recommendations to protect online survey data from bot attacks. The Quantitative Methods for Psychology, 16(5), 472–481. https://doi.org/10.20982/tqmp.16.5.p472 — 관련성: 봇 대응 실무 권고 및 허니팟·이미지 텍스트 최저 효과 보고. 조사업체 가이드 점검표 참고 [확인: crossref·pdf]
- Pozzar, R., Hammer, M. J., Underhill-Blazey, M., Wright, A. A., et al. (2020). Threats of bots and other bad actors to data quality following research participant recruitment through social media. Journal of Medical Internet Research, 22(10), e23021. https://doi.org/10.2196/23021 (PMCID: PMC7578815) — 관련성: SNS 모집 설문(전원 $15 기프트카드) 7시간 내 271건 중 94.5% 사기+5.5% 의심 실태. 공공기관 SNS 공개 링크 설문과 같은 모집 구조 [확인: crossref·pmc]
- Griffin, M., Martino, R. J., LoSchiavo, C., Comer-Carruthers, C., et al. (2022). Ensuring survey research data integrity in the era of internet bots. Quality & Quantity, 56(4), 2841–2852. https://doi.org/10.1007/s11135-021-01252-1 — 관련성: 봇 시대 데이터 무결성 확보 절차 [확인: crossref]
- Falk, C. F., Huang, A., & Ilagan, M. J. (2024). Unsupervised (randomly responding) survey bot detection: In search of high classification accuracy. PsyArXiv. https://doi.org/10.31234/osf.io/4nmxh — 관련성: 리커트 응답만으로 비지도 봇 탐지. 라벨 없는 CSV 진단(CLI)과 직결 [확인: crossref / 프리프린트]
- Douglas, B. D., Ewell, P. J., & Brauer, M. (2023). Data quality in online human-subjects research: Comparisons between MTurk, Prolific, CloudResearch, Qualtrics, and SONA. PLOS ONE, 18(3), e0279720. https://doi.org/10.1371/journal.pone.0279720 — 관련성: 모집 플랫폼별 고품질 통과율(Prolific 67.94%·CloudResearch 61.98%·Qualtrics 53.22%·SONA 52.79%·MTurk 26.40%). 15개 플랫폼 생존성 분류(TB-R3)와 비교 [확인: crossref·publisher]
- Schneider, J., Ahuja, L., Dietch, J., Folan, A., et al. (2024). Addressing fraudulent responses in quantitative and qualitative internet research: Case studies from body image and appearance research. Ethics & Behavior, 35(7), 514–526. https://doi.org/10.1080/10508422.2024.2411400 (PMCID: PMC12276845) — 관련성: 전원 지급 보상형($15/$25 기프트카드) 설문 부정 응답 사례(Moebius 3,047건 중 63건 유지, 제거 계산값 97.9%) [확인: pmc]
- Chandler, J., Mueller, P., & Paolacci, G. (2014). Nonnaïveté among Amazon Mechanical Turk workers: Consequences and solutions for behavioral researchers. Behavior Research Methods, 46(1), 112–130. https://doi.org/10.3758/s13428-013-0365-7 — 관련성: 반복 참여자가 응답을 바꿈. 1인 1응답·재제출 차단 권고 근거 [확인: crossref]
- Kennedy, C., Hatley, N., Lau, A., Mercer, A., Keeter, S., Ferno, J., & Asare-Marfo, D. (2020). Assessing the Risks to Online Polls From Bogus Respondents. Pew Research Center. https://www.pewresearch.org/methods/2020/02/18/assessing-the-risks-to-online-polls-from-bogus-respondents/ — 관련성: 미국 성인 >60,000건 기준 옵트인 4~7% vs 확률패널 1%, bogus 84%가 표준 주의점검 통과 [확인: pew]
- Mercer, A., & Lau, A. (2023). Comparing Two Types of Online Survey Samples. Pew Research Center. https://www.pewresearch.org/methods/2023/09/07/comparing-two-types-of-online-survey-samples/ — 관련성: N=29,937 기준 옵트인 8%(18~29세 15%·히스패닉 19%) 다중 긍정(yea-saying) vs 확률패널 1~2% [확인: pew]
- Mercer, A., Kennedy, C., & Keeter, S. (2024). Online opt-in polls can produce misleading results, especially for young people and Hispanic adults. Pew Research Center. https://www.pewresearch.org/short-reads/2024/03/05/online-opt-in-polls-can-produce-misleading-results-especially-for-young-people-and-hispanic-adults/ — 관련성: 옵트인 표본 청년·소수집단 사칭(핵잠수함 면허 <30세 12%·히스패닉 24%) 및 ATP(N=5,140) 대비 왜곡 [확인: pew]
- Mercer, A. (2026). No Easy Fix for Bogus Respondents in Online Opt-In Polls. Pew Research Center. https://www.pewresearch.org/methods/2026/08/27/no-easy-fix-for-bogus-respondents-in-online-opt-in-polls/ — 관련성: 미국 옵트인 N=11,114 함정 실패 18%(1,963건), Sentry 사전검증 탈락 48.3%(5,369건), 유권자 DB 대조(64% 배제) 오차 악화 실증 [확인: pew]
- Goodrich, B., Fenton, M., Penn, J., Bovay, J., & Mountain, T. (2023). Battling bots: Experiences and strategies to mitigate fraudulent responses in online surveys. Applied Economic Perspectives and Policy, 45(2), 762–784. https://doi.org/10.1002/aepp.13353 — 관련성: Study 1 양봉가 설문(전원 $20 기프트카드, 양봉 단체 이메일·웹사이트·SNS 공지) 2,622건 중 105건(4%) 정상(사기 의심 계산값 96.0%); Study 2 버지니아 농가 설문($10 기프트카드 추첨, VCE 네트워크·농업 협회가 주 경로이고 SNS에는 링크 없이 공지만 함, p.765) 444건 중 72% 사기 판정(원문 p.763, 계산값 318/444=71.6%), 최종 유효 126건(p.772) [확인: crossref·pdf]
- Loebenberg, G., Oldham, M., Brown, J., Dinu, L., Michie, S., Field, M., et al. (2023). Bot or Not? Detecting and Managing Participant Deception When Conducting Digital Research Remotely: Case Study of a Randomized Controlled Trial. Journal of Medical Internet Research, 25, e46523. https://doi.org/10.2196/46523 (PMCID: PMC10540014) — 관련성: 영국 원격 RCT CAPTCHA 도입 전 가입 75.6% 봇(863/1,142) 대 전체 무작위배정 4.3% 인간 수동 기망(294/6,818) 분리 계측 [확인: crossref·pmc]
- Hardesty, J. J., Crespi, E., Sinamo, J. K., Nian, Q., Breland, A., Eissenberg, T., et al. (2024). From Doubt to Confidence—Overcoming Fraudulent Submissions by Bots and Other Takers of a Web-Based Survey. Journal of Medical Internet Research, 26, e60184. https://doi.org/10.2196/60184 (PMCID: PMC11686022) — 관련성: 미국 VAPER 설문 1,624건 중 363건(22.4%)만 유효(비유효 계산값 77.6%) [확인: crossref·pmc]
- Arundell, L., Salmon, J., Walsh, A., Dullaghan, K., Cheng, H., Baker, T., et al. (2025). Let's Talk aBOT Scam Online Survey Completions in Health Behavior Research: Tutorial With Case Studies, Practical Guidance, and a Checklist for Researchers. JMIR Public Health and Surveillance, 11, e76622. https://doi.org/10.2196/76622 (PMCID: PMC12780700) — 관련성: 호주 보건 설문 4개 사례 비적격률 CS1 80%·CS2 59%·CS3 16%(CS1~3 전원 상품권[AUD $10/$30 e-voucher] 지급)·CS4 7%(e-gift card 추첨) 실측 [확인: crossref·pmc]
- McDuff, K., Su, T.-T., Brown, D. A., Martin, J. M., Chan Carusone, S., O'Connell, S., et al. (2026). Battling the Bots and Defending Against Fraudulent Responses in an International Community-Engaged Web-Based Survey With People Living With Long COVID: Methodological Study. Journal of Medical Internet Research, 28, e88838. https://doi.org/10.2196/88838 (PMCID: PMC13395426) — 관련성: 장기코로나 설문(완료자 Amazon 전자 기프트카드 지급) T1 17%(798/4,663)·T2 49%(629/1,281) 유지, 허니팟 문항 응답 0건 [확인: crossref·pmc]
- Pennesi, J.-L., Pellizzer, M. L., & Wade, T. D. (2026). Safeguarding Online Research in Eating Disorders Against Fraud: Increasing Risks and Practical Recommendations. International Journal of Eating Disorders, e70083. https://doi.org/10.1002/eat.70083 (PMCID: PMC13326784) — 관련성: 호주 델파이 연구(참여자 138명, 3라운드 완료 시 디지털 기프트카드 지급) 1라운드 중 사기 가입 431건, 연구 링크를 공유한 공개 X/Twitter 게시와 시기가 겹침(reCAPTCHA v2·주의 확인 문항 등 방지책을 둔 상태에서 발생) [확인: crossref·pmc]
- Donkin, L., et al. (2025). Managing bot and fraudulent responses in digital health interventions. Interactive Journal of Medical Research, 14, e60548. https://doi.org/10.2196/60548 (PMCID: PMC11953592) — 관련성: CS1 봇 응답 때문에 마오리 자기보고가 표본의 30%(봇 대응 조치 뒤 10%), CS2 마오리 자기보고 참여자가 모집 예상치의 "almost 4 times"로 부풀려짐, CS2 설문 503명 중 실참여 확인 27명 [확인: crossref·pmc]

## 3. 주의 점검·불성실 응답

- Oppenheimer, D. M., Meyvis, T., & Davidenko, N. (2009). Instructional manipulation checks: Detecting satisficing to increase statistical power. Journal of Experimental Social Psychology, 45(4), 867–872. https://doi.org/10.1016/j.jesp.2009.03.009 — 관련성: 지시문 점검(IMC)의 원전. 단순 주의력 문항(B) 설계의 기초 [확인: crossref]
- Meade, A. W., & Craig, S. B. (2012). Identifying careless responses in survey data. Psychological Methods, 17(3), 437–455. https://doi.org/10.1037/a0028085 — 관련성: 불성실 응답 지표 정리. 다중 신호 설계 참고 [확인: crossref]
- Huang, J. L., Curran, P. G., Keeney, J., Poposki, E. M., & DeShon, R. P. (2012). Detecting and deterring insufficient effort responding to surveys. Journal of Business and Psychology, 27(1), 99–114. https://doi.org/10.1007/s10869-011-9231-8 — 관련성: 응답시간 등으로 불성실 응답 탐지·억제 [확인: crossref]
- Curran, P. G. (2016). Methods for the detection of carelessly invalid responses in survey data. Journal of Experimental Social Psychology, 66, 4–19. https://doi.org/10.1016/j.jesp.2015.07.006 — 관련성: 탐지 방법 종합 리뷰. 신호 조합 설계 참고 [확인: crossref]
- Berinsky, A. J., Margolis, M. F., & Sances, M. W. (2014). Separating the shirkers from the workers? Making sure respondents pay attention on self-administered surveys. American Journal of Political Science, 58(3), 739–753. https://doi.org/10.1111/ajps.12081 — 관련성: 주의 문항 통과 여부를 분석에 반영하는 방법 [확인: crossref]
- Hauser, D. J., & Schwarz, N. (2015). It's a trap! Instructional manipulation checks prompt systematic thinking on "tricky" tasks. SAGE Open, 5(2). https://doi.org/10.1177/2158244015584617 — 관련성: 함정 문항이 사람의 응답 태도를 바꾸는 부작용 [확인: crossref]
- Hauser, D. J., & Schwarz, N. (2016). Attentive Turkers: MTurk participants perform better on online attention checks than do subject pool participants. Behavior Research Methods, 48(1), 400–407. https://doi.org/10.3758/s13428-015-0578-z — 관련성: 모집 채널별 주의 문항 통과율 차이 [확인: crossref]
- Maniaci, M. R., & Rogge, R. D. (2014). Caring about carelessness: Participant inattention and its effects on research. Journal of Research in Personality, 48, 61–83. https://doi.org/10.1016/j.jrp.2013.09.008 — 관련성: 주의 부족이 결과에 미치는 영향 [확인: crossref]
- Ward, M. K., & Meade, A. W. (2023). Dealing with careless responding in survey data: Prevention, identification, and recommended best practices. Annual Review of Psychology, 74, 577–596. https://doi.org/10.1146/annurev-psych-040422-045007 — 관련성: 예방·탐지·권고를 정리한 최신 리뷰 [확인: crossref]

## 4. 배제 vs 유지, 민감도 분석

- DeSimone, J. A., Harms, P. D., & DeSimone, A. J. (2015). Best practice recommendations for data screening. Journal of Organizational Behavior, 36(2), 171–181. https://doi.org/10.1002/job.1962 — 관련성: 스크리닝 절차·보고 방식. 검토 열(clean/watch/high_priority_review) 설계 근거 [확인: crossref]
- DeSimone, J. A., & Harms, P. D. (2018). Dirty data: The effects of screening respondents who provide low-quality data in survey research. Journal of Business and Psychology, 33(5), 559–577. https://doi.org/10.1007/s10869-017-9514-9 — 관련성: 스크리닝 여부에 따라 결과가 바뀜. 3단계 민감도 보고서의 근거 [확인: crossref]
- Zhou, H., & Fishbach, A. (2016). The pitfall of experimenting on the web: How unattended selective attrition leads to surprising (yet false) research conclusions. Journal of Personality and Social Psychology, 111(4), 493–504. https://doi.org/10.1037/pspa0000056 — 관련성: 선택적 탈락이 결론을 왜곡. 자동 배제 금지 원칙의 근거 [확인: crossref]

## 5. AI 텍스트 탐지기의 신뢰도와 편향

- Liang, W., Yuksekgonul, M., Mao, Y., Wu, E., et al. (2023). GPT detectors are biased against non-native English writers. Patterns, 4(7), 100779. https://doi.org/10.1016/j.patter.2023.100779 — 관련성: 비원어민 글을 AI로 오판. "AI스러운 표현"으로 플래그하지 않는 원칙의 핵심 근거 [확인: crossref]
- Weber-Wulff, D., Anohina-Naumeca, A., Bjelobaba, S., Foltýnek, T., et al. (2023). Testing of detection tools for AI-generated text. International Journal for Educational Integrity, 19(1), 26. https://doi.org/10.1007/s40979-023-00146-z — 관련성: 상용 탐지 도구 정확도가 낮다는 실증 [확인: crossref]
- Mitchell, E., Lee, Y., Khazatsky, A., Manning, C. D., & Finn, C. (2023). DetectGPT: Zero-Shot Machine-Generated Text Detection using Probability Curvature. arXiv:2301.11305. https://arxiv.org/abs/2301.11305 — 관련성: 텍스트 단서 기반 탐지의 대표 기법 [확인: arxiv]
- Kirchenbauer, J., Geiping, J., Wen, Y., Katz, J., Miers, I., & Goldstein, T. (2023). A Watermark for Large Language Models. arXiv:2301.10226. https://arxiv.org/abs/2301.10226 — 관련성: 워터마크 방식은 설문 응답자 쪽 모델을 통제할 수 없어 적용 한계 [확인: arxiv]
- Krishna, K., Song, Y., Karpinska, M., Wieting, J., & Iyyer, M. (2023). Paraphrasing evades detectors of AI-generated text, but retrieval is an effective defense. arXiv:2303.13408. https://arxiv.org/abs/2303.13408 — 관련성: 바꿔 쓰기로 탐지 우회 가능 [확인: arxiv]
- Sadasivan, V. S., Kumar, A., Balasubramanian, S., Wang, W., & Feizi, S. (2023). Can AI-Generated Text be Reliably Detected? arXiv:2303.11156. https://arxiv.org/abs/2303.11156 — 관련성: 텍스트 탐지의 이론적 한계 [확인: arxiv]

## 6. LLM 응답의 동질성·실리콘 샘플·모드 붕괴

- Argyle, L. P., Busby, E. C., Fulda, N., Gubler, J. R., et al. (2023). Out of One, Many: Using Language Models to Simulate Human Samples. Political Analysis, 31(3), 337–351. https://doi.org/10.1017/pan.2023.2 — 관련성: LLM이 인구집단 응답을 흉내 낼 수 있다는 주장. 실리콘 샘플 위협의 출발점 [확인: crossref]
- Santurkar, S., Durmus, E., Ladhak, F., Lee, C., Liang, P., & Hashimoto, T. (2023). Whose Opinions Do Language Models Reflect? arXiv:2303.17548. https://arxiv.org/abs/2303.17548 — 관련성: LLM 의견이 특정 집단으로 쏠림. 모델별 정책 편향(A 0% vs 100%) 해석 근거 [확인: arxiv]
- Bisbee, J., Clinton, J. D., Dorff, C., Kenkel, B., et al. (2024). Synthetic Replacements for Human Survey Data? The Perils of Large Language Models. Political Analysis, 32(4), 401–416. https://doi.org/10.1017/pan.2024.5 — 관련성: LLM 합성 응답은 분산이 줄어듦. 모드 붕괴 코호트 신호의 근거 [확인: crossref]
- Dominguez-Olmedo, R., Hardt, M., & Mendler-Dünner, C. (2024). Questioning the Survey Responses of Large Language Models. NeurIPS 37, 45850–45878. https://doi.org/10.52202/079017-1458 — 관련성: LLM 설문 응답의 위치 편향·비일관성 [확인: crossref]
- Padmakumar, V., & He, H. (2024). Does Writing with Language Models Reduce Content Diversity? arXiv:2309.05196. https://arxiv.org/abs/2309.05196 — 관련성: LLM 보조 글쓰기의 동질화. 단문 3-gram 동형성(Z3) 배경 [확인: arxiv]
- Kirk, R., Mediratta, I., Nalmpantis, C., Luketina, J., Hambro, E., Grefenstette, E., et al. (2023). Understanding the Effects of RLHF on LLM Generalisation and Diversity. arXiv:2310.06452. https://arxiv.org/abs/2310.06452 — 관련성: 정렬 학습이 출력 다양성을 줄임. 모드 붕괴의 원인 설명 [확인: arxiv]

## 7. 웹 설문 Paradata·응답시간

- Couper, M. P., & Kreuter, F. (2013). Using paradata to explore item level response times in surveys. Journal of the Royal Statistical Society Series A, 176(1), 271–286. https://doi.org/10.1111/j.1467-985X.2012.01041.x — 관련성: 문항별 응답시간 Paradata 분석법. 화면별 체류시간 기준 설정 근거 [확인: crossref]
- Kreuter, F. (Ed.) (2013). Improving Surveys with Paradata: Analytic Uses of Process Information. Wiley. https://doi.org/10.1002/9781118596869 — 관련성: Paradata 활용 전반의 표준 참고서 [확인: crossref]
- Yan, T., & Tourangeau, R. (2008). Fast times and easy questions: The effects of age, experience and question complexity on web survey response times. Applied Cognitive Psychology, 22, 51–68. https://doi.org/10.1002/acp.1331 — 관련성: 응답 속도가 연령·경험·난이도에 따라 달라짐. 고정 임계값(<15s)의 고령층 오탐 위험 근거 [확인: crossref]
- Stieger, S., & Reips, U.-D. (2010). What are participants doing while filling in an online questionnaire: A paradata collection tool and an empirical study. Computers in Human Behavior, 26(6), 1488–1495. https://doi.org/10.1016/j.chb.2010.05.013 — 관련성: 클라이언트 측 행동 Paradata 수집 도구. paradata.py 설계와 같은 계열 [확인: crossref]
- Heerwegh, D. (2003). Explaining response latencies and changing answers using client-side paradata from a web survey. Social Science Computer Review, 21(3), 360–373. https://doi.org/10.1177/0894439303253985 — 관련성: 클라이언트 측 Paradata 연구의 출발점 [확인: crossref]
- Greszki, R., Meyer, M., & Schoen, H. (2015). Exploring the effects of removing "too fast" responses and respondents from web surveys. Public Opinion Quarterly, 79(2), 471–503. https://doi.org/10.1093/poq/nfu058 — 관련성: 속도 기준 제외의 부작용. 자동 배제 금지·민감도 비교 근거 [확인: crossref]
- Couper, M. P. (2017). New developments in survey data collection. Annual Review of Sociology, 43, 121–145. https://doi.org/10.1146/annurev-soc-060116-053613 — 관련성: 웹 조사 수집·Paradata 흐름 개관 [확인: crossref]

## 8. 마우스 궤적·행동 기반 사람/봇 판별

- Horwitz, R., Kreuter, F., & Conrad, F. (2017). Using mouse movements to predict web survey response difficulty. Social Science Computer Review, 35(3), 388–405. https://doi.org/10.1177/0894439315626360 — 관련성: 설문 중 마우스 움직임 분석. 포인터 신호(sig_pointer)의 직접 근거 [확인: crossref]
- Freeman, J. B., & Ambady, N. (2010). MouseTracker: Software for studying real-time mental processing using a computer mouse-tracking method. Behavior Research Methods, 42(1), 226–241. https://doi.org/10.3758/BRM.42.1.226 — 관련성: 마우스 궤적 기록·특징 추출 구현 참고 [확인: crossref]
- Kieslich, P. J., & Henninger, F. (2017). Mousetrap: An integrated, open-source mouse-tracking package. Behavior Research Methods, 49, 1652–1667. https://doi.org/10.3758/s13428-017-0900-z — 관련성: 궤적 전처리 파이프라인 참고 [확인: crossref]
- Acien, A., Morales, A., Fierrez, J., & Vera-Rodriguez, R. (2022). BeCAPTCHA-Mouse: Synthetic mouse trajectories and improved bot detection. Pattern Recognition, 127, 108643. https://doi.org/10.1016/j.patcog.2022.108643 — 관련성: 합성 궤적 봇 탐지. 스텔스 베지어 봇(M5) 공방의 직접 선행 [확인: crossref]
- Antal, M., Buza, K., & Fejer, N. (2021). SapiAgent: A bot based on deep learning to generate human-like mouse trajectories. IEEE Access, 9, 124396–124408. https://doi.org/10.1109/access.2021.3111098 — 관련성: 사람 같은 궤적 생성 봇. 궤적 신호의 우회 위험 근거 [확인: crossref]
- Gianvecchio, S., Xie, M., Wu, Z., & Wang, H. (2011). Humans and bots in internet chat: Measurement, analysis, and automated classification. IEEE/ACM Transactions on Networking, 19, 1557–1571. https://doi.org/10.1109/tnet.2011.2126591 — 관련성: 행동 측정 기반 사람/봇 분류의 기본 틀 [확인: crossref]
- Chu, Z., Gianvecchio, S., Koehl, A., Wang, H., & Jajodia, S. (2013). Blog or block: Detecting blog bots through behavioral biometrics. Computer Networks, 57, 634–646. https://doi.org/10.1016/j.comnet.2012.10.005 — 관련성: 행동 생체 신호 봇 탐지 [확인: crossref]
- Fitts, P. M. (1954). The information capacity of the human motor system in controlling the amplitude of movement. Journal of Experimental Psychology, 47(6), 381–391. https://doi.org/10.1037/h0055392 — 관련성: 피츠 법칙. 클릭 정밀도·미세운동학(M5/R6) 인간 기준선 [확인: crossref]

## 9. 키 입력·타이핑 신호와 한글 IME

- Condrey, D. (2026). On the Insecurity of Keystroke-Based AI Authorship Detection: Timing-Forgery Attacks Against Motor-Signal Verification. arXiv:2601.17280. https://arxiv.org/abs/2601.17280 — 관련성: 타이핑 신호는 copy-type·타이밍 위조에 취약. SG2(IME 신호)가 증명하는 범위를 한정하는 근거 [확인: arxiv]
- Palin, K., Feit, A., Kim, S., Kristensson, P. O., & Oulasvirta, A. (2019). How do People Type on Mobile Devices? Observations from a Study with 37,000 Volunteers. In Proceedings of the 21st International Conference on Human-Computer Interaction with Mobile Devices and Services (MobileHCI 2019) (pp. 1–12). https://doi.org/10.1145/3338286.3340120 — 관련성: 브라우저에서 모바일 타이핑을 기록한 37,370명 공개 데이터(Typing37K, https://userinterfaces.aalto.fi/typing37k/, 평균 36.2 WPM·미교정 오류율 2.34%, 자동교정은 속도 정(+) 상관·단어 예측 바는 속도 부(-) 상관, 원자료 SQL 4.7GB). 영어 타자 과제라 한글 IME 자모 조합 기준선은 아니나 모바일 웹 KSPC·키 입력 편차 사전분포의 선행 기준 [확인: crossref, publisher]
- Leino, K., Laine, M., Kurimo, M., & Oulasvirta, A. (2024). Mobile Typing with Intelligent Text Entry: A Large-Scale Dataset and Results. Research Square Preprint. https://doi.org/10.21203/rs.3.rs-4654512/v1 (데이터셋: Zenodo https://doi.org/10.5281/zenodo.12528163, 분석 코드: https://github.com/aalto-speech/ite-typing-dataset) — 관련성: iOS Mobile Safari·Android Chrome HTML/JS 기반 55,416명(영어 46,755·핀란드어 8,661; 정제 모바일 원어민 24,750/8,481명)의 자동교정(AC)·추천단어 바(SB, `pred_words`) 분리 라벨 공개 데이터. 정상 모바일 웹 사용자가 추천단어 바를 탭할 때 발생하는 KSPC/`keydown` 하한 꼬리 보정용 약한 사전분포 근거(한글 IME `compositionupdate`는 없음) [확인: crossref·zenodo·github]
- Moon, J., Huh, Y. L., Cho, H. Y., Kim, C., Lee, H., Jang, D. P., & Cho, B. H. (2025). Exploring Age-Related Patterns in Smartphone Keystroke Dynamics Considering Temporal Variability: Cross-Sectional Study With AI-Based Analysis. JMIR mHealth and uHealth, 13, e80094. https://doi.org/10.2196/80094 (PMCID: PMC12709153, https://pmc.ncbi.nlm.nih.gov/articles/PMC12709153/) — 관련성: 한국인 Android 커스텀 키보드 앱 177명·259만 세션(25주) 전 지표 비정규성(Shapiro-Wilk p < .001), 고연령 타건 지연·변동성 증가, `IKI <= 100ms` 아티팩트 기준 근거. 단, 원본 비공개(IRB)·쿼티 단일 자판(천지인·모아키 부재)·19~58세(30세 미만 125명·60대+ 0명)·네이티브 앱 계층 한계로 브라우저 DOM 직접 대체 불가 [확인: crossref·pmc]
- 박일섭 외 21명 (2019). 메신저 대화 자료 수집 및 말뭉치 구축 (최종 보고서(수정)). 국립국어원 연구보고서. https://www.korean.go.kr/front/reportData/reportDataView.do?mn_id=207&searchOrder=&report_seq=984&pageIndex=1 — 관련성: 참여자 10,083명의 키보드 유형 분포(표 35: 2벌식(쿼티) 6,621명 65.7%, 천지인 2,412명 23.9%, 단모음 451명 4.5%, 나랏글 236명 2.3%, 베가 0.8%·딩굴 0.7%·천지인 플러스 0.5%·모아키 0.2%, 기타 1.5%). 단, 20~30대 81.1%(10대 8.2%·40대+ 10.7%)·여성 75.6%로 청년·여성 편중이 커 일반 성인 모집단 점유율로 직접 치환 불가 [확인: gov·pdf]
- 박일섭 외 16명 (2021). 2021년 온라인 대화 자료 수집 및 정제 (결과 보고서). 국립국어원 연구보고서. https://www.korean.go.kr/front/reportData/reportDataView.do?mn_id=&report_seq=1081&pageIndex=1 — 관련성: 참여자 3,514명의 주요 기기(표 3-16: 스마트폰 3,176명 90.38%, PC 323명 9.19%, 태블릿 15명 0.43%) 및 키보드 유형(표 3-17: 2벌식(쿼티) 2,350명 66.88%, 천지인 902명 25.67%, 나랏글 95명 2.70%, 단모음 86명 2.45%, 기타 81명 2.31%; PC 323명 제외 모바일 3,191명 기준 쿼티 63.52%·천지인 28.27%·기타 소수 8.21%; 모바일 2벌식 63.52%는 PC 응답자 323명이 모두 2벌식이라는 가정으로 2,350−323을 쓴 환산값이며(천지인·기타 비율은 같은 분모 3,191명 기준) 원문 표 3-17은 PC/모바일을 나누지 않음). 20~30대 78.80%(20대 50.09%·30대 28.71%, 40대+ 11.78%)·여성 66.31% 편중 한계로 중장년 천지인 과소 추정 민감도 격자(25~45%)의 기준점으로만 사용 [확인: gov·pdf]
- 최상현 (2011. 1. 17.). 사용자 60% “천지인이 좋다”. 헤럴드경제 (2차 자료 · 언론 보도). https://biz.heraldcorp.com/article/10039162 — 관련성: 2010년 말 방송통신위원회 「한글자판 표준화 방안 관련 선호도 분석」 재인용(천지인 61.3%, 나랏글 17.1%, SKY 6.5%, 기타 1.9%, 모름/무응답 13.2%; 단, 방통위 1차 원문 보고서는 미열람이며 기사 내 성인 1,000명은 7개 소비자단체가 별도 진행한 인식조사 표본임). 피처폰→스마트폰 전환기 역사 배경 참고용 [확인: press·2차자료]
- 이해인 (2024. 3. 12.). 30년 엄지족 단골 자판 ‘천지인’이 밀려난다. 조선일보 (2차 자료 · 언론 보도). https://www.chosun.com/economy/tech_it/2024/03/12/42EQ3UVN3VCZLGTQLT4V6YPG3U/ — 관련성: 삼성전자가 2024년 갤럭시 S24 시리즈부터 기본 한글 자판을 천지인에서 쿼티로 변경했다는 보도(2차 자료; 신규 단말 젊은 층 쿼티 기본값과 기존 중장년 천지인 유지 간 세대 분화 배경) [확인: press·2차자료]
- 박영주 (2026. 9. 7.). 천지인 보다 터치횟수 줄였다…효율 높인 ‘마침 자판’ 특허출원. 파이낸셜리뷰 (2차 자료 · 언론 보도). https://www.financialreview.co.kr/news/articleView.html?idxno=44647 — 관련성: 특허 출원인이 제시한 〈국기에 대한 맹세〉 63글자 기준 자판별 타건 횟수 비교(천지인 186회, 나랏글 173회, 베가 156회, 한손모아키 125회, 단모음 124회, 쿼티 121회; 동료심사 실험이 아닌 언론 보도 2차 자료이므로 오토마타 이론 타수와의 방향성 대조 참고로만 한정) [확인: press·2차자료]
- Roh, D. H., Kumar, R., & Ngo, A. (2025). LLM-Assisted Cheating Detection in Korean Language via Keystrokes. In 2025 IEEE International Joint Conference on Biometrics (IJCB) (pp. 1–10). https://doi.org/10.1109/ijcb65343.2025.11411145 (arXiv:2507.22956) — 관련성: 한국어 키 입력으로 LLM 도움 작성을 가린 가장 가까운 선행연구. 한국 대학생 69명을 연구실에서 직접 수집했고, 물리 키보드의 KeyDown/KeyUp를 자모 단위로 기록했다. 조건은 직접 작성·ChatGPT 답 바꿔 쓰기·옮겨 치기 3가지이며, 옮겨 치기는 Track D Copy-Type과 같은 상황이다. 조합 이벤트·모바일·설문 에이전트는 다루지 않는다. 논문은 데이터 공개라고 적었으나 저장소(https://github.com/rajeshjnu2006/kkcd-ijcb2025)에는 README만 있고 저자에게 요청하는 방식이다(2026-12-17 확인) [확인: crossref, arxiv]
- Roh, D. H., & Kumar, R. (2025). Active Authentication via Korean Keystrokes Under Varying LLM Assistance and Cognitive Contexts. In 2025 International Conference on Machine Learning and Applications (ICMLA) (pp. 682–689). https://doi.org/10.1109/icmla66185.2025.00098 (arXiv:2509.24807) — 관련성: 같은 연구진이 같은 한국어 키 입력 데이터의 50명으로 한 사용자 인증 후속 연구. LLM 도움 조건에서도 한국어 타이핑 신호가 사람을 가르는지에 대한 참고 [확인: crossref]
- (공백) 한글·CJK IME 조합 이벤트(compositionstart/update)를 사람/에이전트 판별 신호로 쓴 동료심사 연구는 이번 조사에서 찾지 못함. 가장 가까운 Roh 외(2025)는 물리 키보드의 키 누름 시간을 쓰고 조합 이벤트·모바일·설문 상황은 다루지 않음 — 포지셔닝 메모의 "공개 사례 없음" 판단과 일치

## 10. 접근성·취약 사용자 오탐

- W3C (2021). Inaccessibility of CAPTCHA. W3C Group Note. https://www.w3.org/TR/turingtest/ — 관련성: CAPTCHA의 장애인 배제 문제. 키보드·스크린리더 오탐 방지 원칙의 근거 [확인: w3c]
- W3C (2024). Web Content Accessibility Guidelines (WCAG) 2.2. W3C Recommendation. https://www.w3.org/TR/WCAG22/ — 관련성: 키보드 접근·인지 부담 기준. 함정 문항·#switch 설계 점검 기준 [확인: w3c]
- Gafni, R., & Nagar, I. (2016). CAPTCHA: Impact on user experience of users with learning disabilities. Interdisciplinary Journal of e-Skills and Lifelong Learning, 12, 207–223. https://doi.org/10.28945/3612 — 관련성: 검증 문항이 학습장애 사용자에게 주는 부담 [확인: crossref]
- Dayanand, ?., Jeberson, ?., & Jeberson, ?. (2024). CAPTCHA: Impact of users with learning disabilities, and implementation of dynamic game based captcha… ICDT 2024, 1624–1630. https://doi.org/10.1109/icdt61202.2024.10489000 — 관련성: 대체 검증 경로 설계 [확인: crossref]

## 11. 프롬프트 인젝션·숨은 지시 미끼

- Greshake, K., et al. (2023). Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection. Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security (AISec '23). https://doi.org/10.1145/3605764.3623985 — 관련성: 웹 페이지에 숨긴 지시를 에이전트가 따르는 간접 인젝션의 원전. Track B 숨은 DOM 지시(B1)의 위협 모델 [확인: arxiv·crossref]
- Wang, C., Kernan Freire, S., Zhang, M., Wei, J., Goncalves, J., Kostakos, V., Sarsenbayeva, Z., Schneegass, C., Bozzon, A., & Niforatos, E. (2023/출판본). Safeguarding Crowdsourcing Surveys from ChatGPT through Prompt Injection. Proceedings of the ACM on Human-Computer Interaction. https://doi.org/10.1145/3757503 (프리프린트: https://arxiv.org/abs/2306.08833) — 관련성: 설문에 숨긴 지시로 LLM 응답을 가려내는 방식. 숨은 지시 미끼의 직접 선행 [확인: arxiv·crossref]
- Debenedetti, E., et al. (2024). AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents. NeurIPS 37. https://doi.org/10.52202/079017-2636 — 관련성: 인젝션 방어 평가 방법 참고. 하드닝 CUA 대조(TB-R1)와 연결 [확인: arxiv·crossref]
- Zhan, Q., et al. (2024). InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language Model Agents. Findings of ACL 2024. https://doi.org/10.18653/v1/2024.findings-acl.624 — 관련성: 간접 인젝션 성공률 측정 틀 [확인: arxiv·crossref]
- Liao, Z., et al. (2024). EIA: Environmental Injection Attack on Generalist Web Agents for Privacy Leakage. arXiv:2409.11295. https://arxiv.org/abs/2409.11295 — 관련성: 페이지 환경 요소로 웹 에이전트를 조작. 숨은 요소·AXTree 누출 실험과 맞닿음 [확인: arxiv]
- Liu, Y., et al. (2024). Formalizing and Benchmarking Prompt Injection Attacks and Defenses. USENIX Security 2024. https://www.usenix.org/conference/usenixsecurity24/presentation/liu-yupei — 관련성: 인젝션 공격·방어 분류 틀. 미끼 유형 정리에 사용 [확인: usenix·arxiv]
- Yi, J., et al. (2025). Benchmarking and Defending Against Indirect Prompt Injection Attacks on Large Language Models (BIPIA). KDD 2025. https://doi.org/10.1145/3690624.3709179 — 관련성: 간접 인젝션 벤치마크·방어 [확인: arxiv·crossref]
- Evtimov, I., et al. (2025). WASP: Benchmarking Web Agent Security Against Prompt Injection Attacks. arXiv:2504.18575. https://arxiv.org/abs/2504.18575 — 관련성: 실제 웹 에이전트 대상 인젝션 성공률. 웹 설문 환경과 가장 가까운 벤치마크 [확인: arxiv]

## 12. 웹·컴퓨터 사용 에이전트(위협 모델)

- Zhou, S., et al. (2023). WebArena: A Realistic Web Environment for Building Autonomous Agents. arXiv:2307.13854. https://arxiv.org/abs/2307.13854 — 관련성: 자율 웹 에이전트 평가 기준 [확인: arxiv]
- Deng, X., et al. (2023). Mind2Web: Towards a Generalist Agent for the Web. NeurIPS 36. https://doi.org/10.52202/075280-1220 — 관련성: 실제 웹사이트 과제 수행 에이전트. 설문 자동 응답 시나리오 근거 [확인: arxiv·crossref]
- Xie, T., et al. (2024). OSWorld: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments. NeurIPS 37. https://doi.org/10.52202/079017-1650 — 관련성: 화면을 보고 조작하는 컴퓨터 사용 에이전트(Track C의 Computer Use 대조) [확인: arxiv·crossref]
- Zheng, B., et al. (2024). GPT-4V(ision) is a Generalist Web Agent, if Grounded (SeeAct). ICML 2024, PMLR 235. https://proceedings.mlr.press/v235/zheng24e.html — 관련성: 스크린샷 기반 비전 웹 에이전트. Tier 3 SVG 스크린샷 실험의 모델 구조 [확인: publisher]
- Koh, J. Y., et al. (2024). VisualWebArena: Evaluating Multimodal Agents on Realistic Visual Web Tasks. ACL 2024. https://doi.org/10.18653/v1/2024.acl-long.50 — 관련성: 시각 정보가 필요한 웹 과제. DOM-Blind vs 이미지 제공 비교의 배경 [확인: arxiv·crossref]

## 13. 자동화 탐지·핑거프린팅·CAPTCHA

- Searles, A., et al. (2023). An Empirical Study & Evaluation of Modern CAPTCHAs. USENIX Security 2023. https://www.usenix.org/conference/usenixsecurity23/presentation/searles — 관련성: 현대 CAPTCHA가 자동 해결에 얼마나 취약한지 실증. 문항 트릭의 수명 한계 근거 [확인: usenix]
- Plesner, A., Vontobel, T., & Wattenhofer, R. (2024). Breaking reCAPTCHAv2. IEEE COMPSAC 2024. https://doi.org/10.1109/compsac61105.2024.00142 — 관련성: 비전 모델로 reCAPTCHA v2 돌파 [확인: crossref]
- Vastel, A., et al. (2018). FP-Scanner: The Privacy Implications of Browser Fingerprint Inconsistencies. USENIX Security 2018. https://www.usenix.org/conference/usenixsecurity18/presentation/vastel — 관련성: UA·브라우저 속성 모순으로 위장 탐지. webdriver/UA 모순 신호(sig_env) 근거 [확인: usenix]
- Vastel, A., et al. (2020). FP-Crawlers: Studying the Resilience of Browser Fingerprinting to Block Crawlers. MADWeb 2020 (NDSS Workshop). https://doi.org/10.14722/madweb.2020.23010 — 관련성: 헤드리스 크롤러 차단의 견고성 측정 [확인: crossref]
- Jonker, H., Krumnow, B., & Vlot, G. (2019). Fingerprint Surface-Based Detection of Web Bot Detectors. ESORICS 2019, LNCS. https://doi.org/10.1007/978-3-030-29962-0_28 — 관련성: 자동화 신호가 노출되는 지점(봇 탐지기가 보는 속성) 정리 [확인: crossref]

## 14. 시각-언어 모델과 착시

- Rahmanzadehgervi, P., et al. (2024). Vision language models are blind. ACCV 2024. https://openaccess.thecvf.com/content/ACCV2024/html/Rahmanzadehgervi_Vision_language_models_are_blind_ACCV_2024_paper.html — 관련성: VLM이 단순 시각 과제에서 실패. 도형 세기(Tier 3) 문항의 근거이자 최신 모델 돌파와의 대조 [확인: publisher]
- Shahgir, H. S., et al. (2024). IllusionVQA: A Challenging Optical Illusion Dataset for Vision Language Models. COLM 2024. https://doi.org/10.52202/087200-0211 — 관련성: VLM 착시 인식 한계 측정. 변형 착시 함정 E1~E3 비교 [확인: arxiv·crossref]
- Zhang, Y., et al. (2023). Grounding Visual Illusions in Language: Do Vision-Language Models Perceive Illusions Like Humans? EMNLP 2023. https://doi.org/10.18653/v1/2023.emnlp-main.348 — 관련성: 사람과 모델의 착시 지각 차이 측정 방법 [확인: arxiv·crossref]
- Gavrikov, P., et al. (2024). Are Vision Language Models Texture or Shape Biased and Can We Steer Them? arXiv:2403.09193. https://arxiv.org/abs/2403.09193 — 관련성: VLM의 질감·형태 편향 [확인: arxiv]

## 15. 국내 온라인 조사·불성실 응답 연구

- 이윤석·이지영·이경택 (2008). 온라인 조사의 응답오차에 대한 연구: 설문 응답 시간과 응답 성실성의 관계. 조사연구, 9(2), 51–83. https://koreascience.kr/article/JAKO200833337686896.page — 관련성: 온라인 패널의 응답시간과 불성실 응답의 관계를 다룬 국내 초기 연구 [확인: koreascience]
- 조성겸·주영수·조은희 (2005). 인터넷 여론조사의 정확도 관련요인. 조사연구, 6(2), 51–74. https://koreascience.kr/article/JAKO200503018286037.page — 관련성: 인터넷 여론조사 정확도와 응답자 참여 의향 등 영향 요인 [확인: koreascience]
- 허명회·조성겸 (2010). 자원자 패널에 의한 인터넷 조사의 성향조정 가중화. 조사연구, 11(2), 1–28. https://koreascience.kr/article/JAKO201031559295019.page — 관련성: 자원자 패널 인터넷 조사의 표본 편향 보정 [확인: koreascience]
- 조성겸·박아현·허명회 (2011). 생활시간 조사를 이용한 가중치 부여방법: 인터넷 조사에 대한 적용 가능성 검토. 조사연구, 12(2), 145–157. https://koreascience.kr/article/JAKO201106737199281.page — 관련성: 인터넷 조사 가중치 설계와 대면 조사 대비 정확도 [확인: koreascience]
- Jo, Dong-Gi (2016). 확률적 온라인 조사의 질문 유형별 사용자 인터페이스 연구. 조사연구, 17(1), 113–136. https://doi.org/10.20997/sr.17.1.6 — 관련성: 온라인 설문의 문항 유형별 화면 설계가 응답에 미치는 영향 [확인: crossref]
- 김우영·이태헌·장재윤 (2019). 온라인 설문에서 거울 이미지를 활용한 불성실 응답 방지 방법에 대한 연구. 한국심리학회지: 일반, 38(4), 669–698. https://doi.org/10.22257/kjp.2019.12.38.4.669 — 관련성: 온라인 설문 화면 설계로 불성실 응답을 줄이는 실험 연구 [확인: publisher]
- 장재윤·김우영·이태헌 (2024). 자기-보고형 조사에서의 불성실 응답(IER)의 원인, 탐지, 예방: 개관 및 향후 연구 제안. 한국심리학회지: 일반, 43(2), 87–128. https://doi.org/10.22257/kjp.2024.6.43.2.87 — 관련성: 불성실 응답의 원인·탐지·예방을 정리한 국내 개관 [확인: publisher]
- 장재윤·이태헌 (2026). 조사 및 측정에서의 응답 스타일의 발생 원인, 영향, 탐지, 조정, 및 예방: 문헌 개관. 한국심리학회지: 일반, 45(4), 643–686. https://doi.org/10.22257/kjp.2026.9.45.4.643 — 관련성: 응답 스타일(극단·중간·동의 편향)의 탐지와 보정 문헌 [확인: publisher]
- 이현우 (2024). 설문조사에서 불성실 응답자 판별기법과 적용. 한국정당학회보, 23(3), 63–93. https://dcollection.sogang.ac.kr/dcollection/srch/srchDetail/000000081185 — 관련성: 불성실 응답자 판별 기법을 여론조사 정확도 개선에 적용하는 방법 [확인: publisher]
- 두잇서베이(주식회사 두잇) (2021. 2. 23. · 2026. 12. 14. · 2026. 12. 15.). AI 에이전트·자동화 프로그램·매크로·다중 아이디 제한 및 약관 개정 공지. https://www.dooit.co.kr/board/notice/view/2726 ; https://www.dooit.co.kr/board/notice/view/2727 ; https://www.dooit.co.kr/board/notice/view/2081 — 관련성: 국내 보상형 설문 플랫폼이 생성형 AI·매크로·허위계정 대량가입 실재를 공식 확인하고 포인트 몰수·약관 개정 공지 [확인: publisher]
- 한국조사협회(KORA) 조사품질위원회 (2024. 12. 30.). 2024년 조사품질위원회 활동보고서 및 국가승인통계 예산추적 조사보고서. https://ikora.or.kr/Notice/?bmode=view&idx=138109884 — 관련성: 12개 회원사 66/111건(60%) 단가·예산 추적 수록; 패널 불성실·봇 비율 통계 공백 확인 근거 [확인: publisher·pdf]
- 정선아 (2026. 12. 17.). 시민 의견 묻는데 AI가 답했다… 경품 노린 ‘무성의 응답’ 골머리. 경인일보 (언론 보도). https://www.kyeongin.com/article/1777018 — 관련성: 인천 익명 공공기관 1곳 응답자 약 60% AI 비서 답변 자체 판단 보도 [확인: press]
- 김도연 (2026. 12. 16.) / 윤채현 (2026. 12. 17.). 개인용 AI 비서 '봇테크' 공공기관 퀴즈 참여 규모 보도. 서울경제 / 비즈한국 (언론 보도). https://www.sedaily.com/article/20127666 ; https://bizhankook.com/articles/ai-survey-bot-tech.html — 관련성: AI 비서 앱 '피클' DAU 150만여 명 및 공공기관 퀴즈 참여 표시 25만여 명 보도(응답 오염률과 구분) [확인: press]

## 16. 국내 주민참여·전자 참여

- 백조연·홍형득 (2009). 지방정부의 온라인 주민참여수준과 영향요인에 관한 연구: 공무원의 인식을 중심으로. 한국지방자치연구, 11(1), 47–68. https://www.earticle.net/Article/A109635 — 관련성: 지방정부 온라인 주민참여 수준 측정(주민참여예산 투표 직접 대상은 아님) [확인: publisher]
- 이향수·이성훈·정용훈 (2022). 정부의제의 국민참여를 통한 정책화 추진 전략에 관한 연구. 디지털융복합연구, 20(4), 45–54. https://doi.org/10.14400/JDC.2022.20.4.045 — 관련성: 온라인 국민참여의 정책화 사례 분석(광화문1번가 관련 내용은 검색 요약 기준) [확인: publisher]

## 17. 법령·판례

- 개인정보 보호법 (법률 제21445호, 2026. 3. 10. 일부개정, 2026. 9. 11. 시행). 국가법령정보센터. https://www.law.go.kr/법령/개인정보보호법 — 관련성: 가명처리·가명정보 처리 근거(조문 본문 미확인) [확인: law.go.kr]
- 대법원 2019. 12. 12. 선고 2017도16520 판결(자동 댓글 매크로 프로그램 개발자 사건). 법률신문 보도. https://www.lawtimes.co.kr/news/articleViewAmp.html?idxno=157994 — 관련성: 매크로를 이용한 순위 조작이 업무방해로 다뤄진 사례 [확인: press]
- 대법원 2026. 1. 15. 선고 2025도16181 판결(여론조사 결과 왜곡 공표, 공직선거법 위반). https://www.scourt.go.kr/sjudge/1768980861216_163421.pdf — 관련성: 여론조사 결과 왜곡을 처벌 대상으로 본 최근 판결(원문 미열람, 요약만 확인) [확인: gov]

## 18. 통계 방법

- Clopper, C. J., & Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. Biometrika, 26(4), 404–413. https://doi.org/10.1093/biomet/26.4.404 — 관련성: 소표본 0/n·n/n 결과의 정확 신뢰구간(로드맵의 Clopper-Pearson 상한) 원전 [확인: crossref]
- Altman, D. G., & Bland, J. M. (1994). Diagnostic tests 2: Predictive values. BMJ, 309(6947), 102. https://doi.org/10.1136/bmj.309.6947.102 — 관련성: 저오염(저유병률)에서 정밀도가 무너진다는 detector 정밀도 시뮬레이션의 근거 [확인: publisher]
- Wilks, S. S. (1941). Determination of sample sizes for setting tolerance limits. The Annals of Mathematical Statistics, 12(1), 91–96. https://doi.org/10.1214/aoms/1177731788 — 관련성: 비모수 허용구간(Beta(1,n)) 원전; 고정 보정표본 1개 배포 시 95% 신뢰수준 조건부 오탐률 <=5% 보장에 n >= 59가 필요한 수리적 근거 [확인: crossref]
- Tibshirani, R. J., Foygel Barber, R., Candès, E., & Ramdas, A. (2019). Conformal Prediction Under Covariate Shift. Advances in Neural Information Processing Systems (NeurIPS), 32. https://arxiv.org/abs/1904.06019 — 관련성: 지인 편의표본과 공공설문 모집단 간 공변량 이동 시 중요도 가중 컨포멀 예측 및 유효 표본 수(N_eff) 손실 정량화 근거 [확인: arxiv·publisher]

## 조사에서 드러난 빈 곳

- 한글·CJK IME 조합 이벤트를 사람/에이전트 판별 신호로 쓴 동료심사 연구는 찾지 못했다. 한국어 키 입력으로 LLM 도움 작성을 가린 연구(Roh 외 2025)는 있으나, 연구실 물리 키보드의 키 누름 시간 기반이고 모바일·조합 이벤트·설문 에이전트는 다루지 않는다. SG2의 고유 기여는 이 차이에 있다.
- 모바일 한글 키보드(천지인·모아키·삼성 키보드·Gboard)와 스크린리더 사용자의 브라우저 입력 이벤트를 담은 공개 데이터는 찾지 못했다. 이 층의 사람 기준선은 직접 수집이나 기기별 시험으로만 얻을 수 있다.
- 주민참여예산 온라인 투표의 대표성·조작 위험을 직접 다룬 국내 논문, 소표본 투표에 가짜 표를 넣었을 때의 순위 민감도를 다룬 연구는 찾지 못했다. 역전 시뮬레이션(271문항)이 채우는 공백이다.
- 『조사연구』 등 국내 학술지에서 봇·AI 응답을 다룬 논문은 찾지 못했다. 국내 문헌은 응답시간·불성실 응답 연구까지만 있다.

## 관측 계층 불일치로 방어기 추론에서 배제한 외부 자료

- AI Hub (2023). 인터페이스(자판/음성)별 고빈도 오류 교정 데이터 (데이터셋 번호 71560). 한국지능정보사회진흥원(NIA). https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71560 — 배제 사유: (1) 제출 후 정적 텍스트 쌍(110,000건)만 제공해 입력 중 백스페이스 수정 후 정상 제출된 세션(최종 편집 거리 = 0이나 실제 DOM `compositionupdate`·`keydown` 이벤트 2~3배 급증)이 하한 절단(in-flight backspace censoring)됨, (2) 원문 문장 저장이 Zero-PII 무원문 원칙과 충돌함, (3) 내국인 신청 제한으로 재현 배포 불가. 방어기 분포 추론에서 제외하고 레드팀 오타 모사 참고로만 한정한다.

## 확인하지 못해 뺀 것

- Zhang & Conrad(2014) 웹 설문 속도 응답 논문: 서지 확인 실패
- Aust 외(2013) 진지함 점검, Leiner(2013): DOI 확인 실패
- 드루킹(2020도16062) 등 판결: 검색 요약만 있어 제외. 생명윤리법 원문·공용IRB 면제 기준: 원문 미열람
- WebArena(ICLR 2024)·EIA(ICLR 2025)·WASP·Gavrikov 외: 학회 게재 미확인이라 arXiv로만 적음
- 방송통신위원회 (2010) 「한글자판 표준화 방안 관련 선호도 분석」 1차 원문 보고서/보도자료: 방통위 아카이브에서 원문 미열람(헤럴드경제 2011-01-17 보도의 2차 인용으로만 표시)

## 저장소 인용과 맞춰 볼 점

- Affonso(2026)·Zhang 외(2026): 원고·툴킷의 옛 자리표시 제목을 위 실제 서지로 바꿀 것(원고 참고자료는 12/16에 수정함)
- Affonso(2026)의 착시 과제 에이전트 실패율은 94% 이상이다. 원고·defense README의 "50.6~99.6%"는 착시 아닌 과제까지 섞인 범위다
- Ilagan & Falk(2024)로 인용된 비지도 봇 탐지는 Crossref 기준 저자가 Falk, Huang, Ilagan이고 동료심사 전 프리프린트다
- Wang 외(2023) 프롬프트 인젝션 논문은 출판본 제목이 "through Prompt Injection"(PACM HCI)이다
- Track D README·로드맵의 "인간 60명 기준선"은 benchmark/trackd/analyze_trackd.py에 직접 써 넣은 합성 문장 60개다. 실제 인간 대조로 적지 말 것. 사람이 AI 답을 옮겨 친 실측으로는 Roh 외(2025)의 옮겨 치기 조건이 가장 가깝다

# 전체 서비스 개선 방향 — 10개 관점 × 10라운드

검토 기준: 2026-11-03, 커밋 `4fc7183a8b63270c72af0ab5f2f6c49fb626a096`. 모델: `gpt-6.1-sol`, 추론 수준 Medium. 역할별 에이전트가 작성한 100개 기여와 10개 최종 투표지를 보존한다. 모델 에이전트 간 토론이며 서로 다른 실제 전문가의 검증을 의미하지 않는다.

- [종합 로드맵](../../service-improvement-roadmap.md)
- [토론 규칙과 역할](protocol.md)
- [기능 후보](candidates.md)
- [최종 표결과 남는 이견](vote-summary.md)
- [현재 원격 CI 실패 증거](ci-evidence.md)
- [최종 투표 규칙](ballot-instructions.md)
- [5라운드 반증 과제](round-05-challenge.md)
- [8라운드 인수 기준 과제](round-08-challenge.md)

## 라운드별 전체 기록

- [Round 01 — 10개 관점 원문](round-01.md)
- [Round 02 — 10개 관점 원문](round-02.md)
- [Round 03 — 10개 관점 원문](round-03.md)
- [Round 04 — 10개 관점 원문](round-04.md)
- [Round 05 — 10개 관점 원문](round-05.md)
- [Round 06 — 10개 관점 원문](round-06.md)
- [Round 07 — 10개 관점 원문](round-07.md)
- [Round 08 — 10개 관점 원문](round-08.md)
- [Round 09 — 10개 관점 원문](round-09.md)
- [Round 10 — 10개 관점 원문](round-10.md)

## 최종 개별 의견

| 관점 | 최종 기여 | 투표 |
|---|---|---|
| product | [10라운드](r10_product.md) | [조건·이견](votes_product.json) |
| ux | [10라운드](r10_ux.md) | [조건·이견](votes_ux.json) |
| data | [10라운드](r10_data.md) | [조건·이견](votes_data.json) |
| performance | [10라운드](r10_performance.md) | [조건·이견](votes_performance.json) |
| security | [10라운드](r10_security.md) | [조건·이견](votes_security.json) |
| sre | [10라운드](r10_sre.md) | [조건·이견](votes_sre.json) |
| statistics | [10라운드](r10_statistics.md) | [조건·이견](votes_statistics.json) |
| ml | [10라운드](r10_ml.md) | [조건·이견](votes_ml.json) |
| ai | [10라운드](r10_ai.md) | [조건·이견](votes_ai.json) |
| delivery | [10라운드](r10_delivery.md) | [조건·이견](votes_delivery.json) |

각 라운드의 개별 원문은 `rNN_ROLE.md`에 있다. 전체 기록은 원문을 결합한 스냅샷이다.

## 검증

저장소 루트에서 다음 명령으로 100개 원문과 스냅샷 일치, 교차 참조, 150개 투표의 구조와 집계를 검증한다.

```sh
python docs/reviews/service-direction-2026-11-03/validate.py
```

[audit.json](audit.json)에 각 원문 SHA256과 집계를 기록한다. 이 검증은 토론 산출물의 완전성 검사이며 앱 테스트나 운영 인수를 대체하지 않는다. 성능·기간·ROI의 실측이 없는 제안은 확정 보증으로 해석하지 않는다.

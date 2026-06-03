# ADR-0003 — 방어 타이핑 헬퍼(`_d`/`_l`/`_ld`)는 inline idiom으로 둔다 (공유 Module 아님)

- 상태: 채택 (Accepted)
- 일자: 2026-06-03
- 맥락 어휘: `CONTEXT.md` (방어 타이핑 idiom·Self-containment·Parity)
- 의존: ADR-0001 (self-contained skills)

## 맥락

`_d(x)=x if isinstance(x,dict) else {}` 류 3줄 헬퍼(`_d`·`_l`·`_ld`)가 25개 스크립트에 중복 정의돼 있다.
DRY 본능은 이를 공유 Module로 빼라고 한다. 그러나 `bible_validator`(261줄)·`easter_calculator`(355줄)
같은 **deep Module**(작은 interface·거대 implementation)과 달리, 이 헬퍼는 **trivial**(3줄)하다.

## 결정

**inline idiom으로 둔다.** 공유 Module로 빼지 않는다.

근거(deletion test + 계약 위치):
- **Deletion test 실패**: 한 사본을 지워도 집중되는 복잡성이 없다(3줄). deep Module과 달리 leverage가 없다.
- **순 복잡성 증가**: 공유하면 25개 sync 대상 + 25개 import 라인 + 폴더 결합이 추가된다 —
  ~225줄(trivial)을 줄이려고 결합·인프라를 늘리는 손해.
- **계약은 이미 구조적**: 이 헬퍼가 막는 것은 "truthy 비-dict 입력 시 raw traceback"이다. 그 계약은
  헬퍼의 locality가 아니라 **`verify_integrity.py` C7**(적대 입력 99회 실행 traceback 0 불변식)이 강제한다.
  헬퍼가 inline이든 공유든 C7이 누락을 잡는다. 즉 deepening은 *헬퍼를 합치는 것*이 아니라
  *계약을 불변식으로 만든 것*이며, 그것은 이미 완료됐다(C7).
- **self-containment(ADR-0001) 결**: inline은 각 스크립트를 import 없이 단독 읽기·실행 가능하게 둔다.

## 결과

- (+) 각 스크립트가 자기완결·가독. (+) 인프라·결합 증가 없음. (+) 방어 계약은 C7로 구조적 강제.
- (−) 같은 3줄이 25곳에 — 단, trivial하고 거의 변하지 않으며(받침 없는 보일러플레이트), C7이 누락을 잡는다.

## 재검토 조건

이 헬퍼들이 deep해지면(예: 환원 규칙이 도메인 로직을 갖게 되면) deep Module 기준이 적용돼
`shared/`로 빼고 sync(ADR-0001)·schema_guard(ADR-0002)처럼 다룰 수 있다. trivial한 동안은 inline.

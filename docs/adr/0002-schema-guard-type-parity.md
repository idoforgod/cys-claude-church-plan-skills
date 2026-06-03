# ADR-0002 — 검증기·렌더러 타입 계약을 schema_guard로 단일화 (그룹별 점진 전개)

- 상태: 채택 — 전개는 점진 (Accepted; rollout incremental)
- 일자: 2026-06-03
- 맥락 어휘: `CONTEXT.md` (Schema·Parity·Fidelity-guard·Renderer)
- 의존: ADR-0001 (self-contained skills)

## 맥락

한 그룹의 JSON 타입 계약("어느 필드가 dict/list/str인가")이 **3중으로 smear** 돼 있다:
prose `references/*-schema.md` + 검증기(`validate_*.py`)의 isinstance 검사 + 렌더러(`build_*.py`)의 gate.
검증기와 렌더러가 손으로 동기화되며, 어긋나면("검증기는 잡는데 렌더러는 크래시") 버그가 난다 —
2026-06 검증 R4/R5에서 이 **parity 버그 클래스**가 다수 발견됐다. 타입 계약에 단일 implementation이 없다.

## 결정

타입검사를 공유 Module **`schema_guard.check_types(data, SPEC)`** 으로 단일화한다.
- `shared/schema_guard.py` — 임의 깊이 SPEC을 받아 타입 위반을 보고하는 결정론 엔진(stdlib only, 자가검증 내장).
- 그룹별 `SPEC`(기계가독 타입 규칙 리스트)을 단일 정의하고, 검증기·렌더러가 **둘 다** 같은 SPEC으로 호출.
- self-containment(ADR-0001)는 sync로 충족 — schema_guard.py와 그룹 SPEC을 해당 그룹의 검증기·렌더러
  폴더에 이식 사본으로 두고 `sync_shared_assets.py` MANIFEST로 전파.
- 의미 검사(정직성 게이트 — 가짜본문·절대금액·절기 등)는 각 검증기에 잔류. schema_guard는 *타입만* 본다.

## 전개 — 점진(그룹별 TDD)

2026-06 시점 패키지는 6 검증 라운드로 결함 0 수렴 상태다. 25개 스크립트를 일괄 리팩토링하면
그 수렴을 위태롭게 한다. 따라서 **그룹 단위 TDD**로 전개:
  1. 그 그룹의 SPEC 작성 (`shared/spec_<group>.py`).
  2. 검증기·렌더러를 check_types(data, SPEC) 호출로 라우팅, 중복 isinstance 타입검사 제거(루프 continue-가드는 유지).
  3. 그 그룹의 적대·정직성·정상 입력 전수 테스트 → EXIT·parity 동일 확인.
  4. verify_integrity 통과.
한 그룹씩 안전하게. 첫 후보: signature-events·resource-aligner(최근 parity 결함 다수).

## 결과

- (+) **locality** — 타입 계약이 SPEC 한 곳. (+) **parity 구조화** — 둘이 같은 guard를 부르므로 어긋날 수 없음.
  parity 버그 클래스 구조적 소멸. (+) 검증기·렌더러가 얇은 adapter.
- (−) 전개 비용 — 그룹별 SPEC 작성 + 양쪽 라우팅 + 회귀 테스트. 점진으로 분산.
- (−) 오류 메시지 표현이 바뀜(경로 기반) — 메시지 substring에 의존하는 테스트는 갱신 필요.

## 현재 상태 (2026-06-03)

- `shared/schema_guard.py` 구축·자가검증 완료(임의 깊이 타입 SPEC 엔진).
- **signature-events 전개 완료(1/13)** — `shared/spec_signature_events.py`(SIG_SCHEMA 20규칙). TDD baseline 26케이스
  대조: EXIT 변경 1건(검증기가 놓치던 `blueprint.audience` 타입을 잡게 됨 — parity 강화)·traceback 0. validate 310→240줄.
- **resource-aligner 전개 완료(2/13)** — `shared/spec_resource_aligner.py`(RESOURCE_SCHEMA 16규칙, `scalar` kind 신설로
  `subtractions[]` 문자열 리스트 검사). TDD baseline 23케이스 대조: EXIT 변경 1건(렌더러가 놓치던
  `inputs_echo.from_action.gaps` 원소 타입을 잡게 됨 — parity 강화)·traceback 0·정상 회귀(절대금액 차단·정상어휘 통과) 유지.
  같은 타입 위반에 검증기·렌더러 *동일* 메시지(구조적 parity 증명). `schema_guard`에 `scalar` kind 추가(backward-compat, 자가검증 11건).
- 남은 11그룹: 동일 절차(SPEC 작성 → 양쪽 라우팅 → TDD baseline 대조).

이 ADR이 결정·경로·전개 상태를 기록해 미래 작업이 재논의 없이 이어간다.

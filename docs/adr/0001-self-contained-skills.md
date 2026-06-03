# ADR-0001 — 스킬은 자기완결한다 (공유 자산은 import가 아닌 이식 복사본)

- 상태: 채택 (Accepted)
- 일자: 2026-06-03
- 맥락 어휘: `CONTEXT.md` (Skill·Shared deterministic asset·Self-containment)

## 맥락

여러 스킬이 같은 결정론 Module을 쓴다 — `bible_validator.py`(정경 검증, 9개 스킬),
`easter_calculator.py`(교회력 계산, 5개 스킬). 자연스러운 본능은 공유 패키지로 한 번 정의하고
import하는 것(DRY).

그러나 각 **Skill**은 Claude Code가 **독립적으로 로드·설치·실행**하는 단위다. 한 스킬이
다른 스킬의 폴더나 사외 패키지를 런타임에 import하면, 그 스킬을 단독으로 가져갔을 때 깨진다.
실제로 여러 SKILL.md가 "외부 패키지 런타임 의존 없음 · 이식 복사본 · 자기완결"을 명시 가드레일로 둔다.

## 결정

공유 결정론 자산은 **각 스킬의 `scripts/` 폴더에 바이트 동일 사본으로 이식**한다.
스킬 간 런타임 import·심볼릭 링크·사외 패키지 의존을 두지 않는다. 검증기/렌더러는
**같은 폴더의** 사본을 `from bible_validator import …`로 import한다(폴더 로컬, 스킬 경계 안).

## 결과

- (+) 모든 스킬이 단독으로 동작 — 한 스킬만 복사해 가도 깨지지 않는다.
- (+) 스킬 경계가 명확 — 런타임 의존 그래프가 스킬 안에 닫힌다.
- (−) **DRY 상실** — 같은 implementation이 N곳(현재 bible 9·easter 5). 정경/Computus 변경이 N번.
- (−) **드리프트 위험** — 사본이 손으로 어긋날 수 있다.

## 완화 (이 ADR을 살리는 구조)

DRY 상실·드리프트 위험은 **유지보수를 단일 원천화**해서 막는다(런타임 self-containment는 유지):

- `shared/` 에 **canonical 원본** 1부. 사본은 거기서 **생성**(derived artifact).
- `scripts/sync_shared_assets.py` — canonical → 각 스킬 사본 전파(멱등).
- `scripts/verify_integrity.py` C5 — 모든 사본이 canonical과 바이트 동일인지 검사(드리프트 시 실패).

→ "단일 진실"이 **규율(손으로 cp+md5)** 에서 **구조(생성물 + 불변식 검사)** 로 격상.
   self-containment 제약은 그대로 — 사본은 여전히 각 스킬과 함께 배포된다.

## 재검토 조건

Claude Code가 스킬 간 공유 런타임 모듈을 1급으로 지원하게 되면(예: 플러그인 공통 lib 로딩),
이 ADR을 재검토해 import 기반으로 전환할 수 있다. 그 전까지 이식 복사본이 유일한 self-containment 수단.

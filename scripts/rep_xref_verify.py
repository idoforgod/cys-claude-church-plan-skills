#!/usr/bin/env python3
"""rep_xref_verify.py — 13 대표 스킬 6요소 결정론 1:1 대조 (출처 기반 visible 증명).

이전 rep_test.py 의 XREF 는 `present=True` 하드코딩(마스터 임의 해석)이라 "출처 없는 판정=FAIL".
본 스크립트는 그것을 결정론으로 환원한다:
  (출처1) resources/00_스킬패키지_마스터정리.md 4장 — 대표별 6요소 정의를 *프로그램이 파싱*해 추출.
  (출처2) skills/churchplan-<group>/SKILL.md — 대표 스킬 원문.
  (게이트) skills/churchplan-<group>-fidelity-guard/scripts/validate_*.py — 실제 [위반] 코드를 추출.

각 요소(목적·트리거·입력·기능·출력물·가드레일)에 대해:
  · 마스터정리 정의문에서 내용 앵커 토큰을 추출(조사 제거·불용어 제거).
  · 그 앵커 토큰이 SKILL.md 원문에 실재하는지 결정론 탐색(전체/어간 부분일치).
  · coverage = 매칭 앵커 / 전체 앵커. 매칭·누락 토큰과 SKILL.md 근거 문장을 visible 인용.
  · 가드레일·기능: 검증기에서 추출한 실제 게이트 코드를 결정론 강제 증거로 인용.
모든 판정의 출처는 두 파일의 *실제 원문*이며 마스터의 해석이 아니다.

PASS 기준(요소): coverage ≥ 0.5 AND 매칭 앵커 ≥ 2.  PASS 기준(대표): 존재하는 전 요소 PASS.
사용: python3 scripts/rep_xref_verify.py   종료코드 0 = 13 대표 전부 전요소 대조 통과.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SK = ROOT / "skills"
MASTER = (ROOT / "resources" / "00_스킬패키지_마스터정리.md").read_text(encoding="utf-8")

ELEMENTS = ["목적", "트리거", "입력", "기능", "출력물", "가드레일"]
GROUPS = ["guided-recall", "diagnostics", "vision-discernment", "goal-architect",
          "sermon-planner-52", "signature-events", "ministry-calendar", "action-planner",
          "resource-aligner", "review-rhythm", "plan-compiler", "prayer-scripture-kit",
          "plan-reinforce"]

# 검증기 경로(group → validate_*.py). 게이트 코드 추출용.
VALIDATOR = {
    "guided-recall": "validate_recall_dataset.py", "diagnostics": "validate_diagnostics.py",
    "vision-discernment": "validate_vision.py", "goal-architect": "validate_goals.py",
    "sermon-planner-52": "validate_sermon_plan.py", "signature-events": "validate_events.py",
    "ministry-calendar": "validate_calendar.py", "action-planner": "validate_action.py",
    "resource-aligner": "validate_resource.py", "review-rhythm": "validate_review.py",
    "plan-compiler": "validate_package.py", "prayer-scripture-kit": "validate_kit.py",
    "plan-reinforce": "validate_reinforce.py",
}

# 조사·어미·보조사(토큰 끝에서 제거해 어간 확보). 길수록 먼저. (뿐·조차·마저·만큼·밖에=보조사)
JOSA = sorted(["으로서", "으로써", "에게서", "이라는", "이라고", "에서는", "으로", "로서", "로써",
               "에서", "에게", "까지", "부터", "보다", "처럼", "마다", "이나", "이라", "라는",
               "라고", "들을", "들이", "들의", "들에", "조차", "마저", "만큼", "밖에",
               "을", "를", "이", "가", "은", "는", "에", "뿐",
               "의", "로", "와", "과", "도", "만", "들", "나", "라", "께", "한"], key=len, reverse=True)

# 불용어(문법·일반어 — 앵커에서 제외). 내용 없는 토큰.
STOP = set("""그것 이것 저것 그리고 또는 또한 그러나 그런 이런 저런 위한 통해 대한 각각 다음 모든
함께 한다 된다 한다는 만든다 돕는다 한다면 있으면 있는 없는 같은 더한 보조 기반 위해 으로 에서
바로 단지 항상 늘 매우 가장 더욱 한쪽 양쪽 서로 어느 무엇 어떤 모두 전혀 결코 다시 우선 먼저
나중 이미 아직 다만 만약 비록 즉시 직접 간접 대비 관련 해당 일부 전체 등을 등의 등이 등은 등에
스킬 패키지 목사 교회 올해 그것을 이를 그를 이것을 자료 사용 제공 작성 변환 생성 구성 설계 점검
도출 식별 분석 표시 구분 시각 안내 경고 명시 강제 차단 검증 통과 산출 입력 출력 기능 목적 트리거
가드레일 결정 자동""".split())

LATIN = re.compile(r"^[a-z0-9./+-]{3,}$")
KO = re.compile(r"[가-힣]")


def norm(s):
    """마크다운·공백·문장부호 제거 정규화(부분일치 견고화)."""
    s = re.sub(r"[*`_>#]", "", s)
    s = re.sub(r"\s+", "", s)
    return s


def stem(tok):
    for j in JOSA:
        if tok.endswith(j) and len(tok) - len(j) >= 2:
            return tok[: -len(j)]
    return tok


def anchors(text):
    """정의문 → 내용 앵커 토큰 집합(원형 + 어간). 조사 제거·불용어 제거·길이 필터."""
    # 괄호 속 보조설명·예시는 유지하되 기호 제거
    raw = re.sub(r"[(){}\[\]<>「」“”\"'·,.…/\\|+~=:;!?★①②③④⑤⑥⑦⑧⑨→←↑↓↔]", " ", text)
    out = []
    for w in raw.split():
        w = w.strip("-—")
        if not w:
            continue
        low = w.lower()
        if LATIN.match(low):
            out.append((low, low)); continue
        if not KO.search(w):
            continue
        st = stem(w)
        # 원형·어간 모두 불용어면 제외
        if w in STOP or st in STOP:
            continue
        if len(st) < 2:
            continue
        out.append((w, st))
    # 중복 제거(어간 기준)
    seen, uniq = set(), []
    for full, st in out:
        if st in seen:
            continue
        seen.add(st); uniq.append((full, st))
    return uniq


def parse_master():
    """마스터정리 4장 → {group: {element: 정의문}}. 프로그램 파싱(임의 해석 아님)."""
    blocks = {}
    # 각 ### [N] `group` ... 블록을 다음 ### / ## 까지 캡처
    for m in re.finditer(r"^### \[\d+\] `([^`]+)`.*?$(.*?)(?=^### |\Z)", MASTER, re.S | re.M):
        grp, body = m.group(1), m.group(2)
        if grp not in GROUPS:
            continue
        fields = {}
        for fm in re.finditer(r"^- \*\*(목적|트리거|입력|기능|출력물|가드레일)\*\*\s*:\s*(.+)$", body, re.M):
            fields[fm.group(1)] = fm.group(2).strip()
        blocks[grp] = fields
    return blocks


def gate_codes(group):
    """검증기 원문 → 실제 [위반] 게이트 코드(errors/warns.append 의 한글 코드)."""
    vp = SK / f"churchplan-{group}-fidelity-guard" / "scripts" / VALIDATOR[group]
    if not vp.exists():
        return []
    src = vp.read_text(encoding="utf-8")
    codes = re.findall(r"(?:errors|warns|warnings|errs)\.append\(\s*[\"']\[([가-힣]{2,})\]", src)
    seen, out = set(), []
    for c in codes:
        if c not in seen:
            seen.add(c); out.append(c)
    return out


def evidence_line(skill_md, matched_set):
    """SKILL.md 에서 매칭 앵커를 가장 많이 포함한 문장(원문 인용 근거)."""
    best, best_n = "", 0
    # 줄 + frontmatter 문장 단위
    units = re.split(r"[\n。.]", skill_md)
    for u in units:
        nu = norm(u)
        n = sum(1 for st in matched_set if st in nu)
        if n > best_n and len(u.strip()) > 4:
            best_n, best = n, u.strip()
    return re.sub(r"\s+", " ", best)[:96]


def run(verbose=True):
    """13 대표 6요소 결정론 대조 실행 → {group: rep_ok} 반환. verbose면 visible 인용 로그 출력."""
    if verbose:
        print("=" * 100)
        print("13 대표 스킬 — 6요소 결정론 1:1 대조 (출처: 마스터정리.md 4장 ↔ SKILL.md 원문 ↔ 검증기 게이트)")
        print("=" * 100)
    master = parse_master()
    all_pass = True
    rep_summary = []

    for group in GROUPS:
        mfields = master.get(group, {})
        skill_md = (SK / f"churchplan-{group}" / "SKILL.md").read_text(encoding="utf-8")
        sk_norm = norm(skill_md)
        gates = gate_codes(group)
        print(f"\n{'─' * 100}\n◆ [{group}]  (마스터정리 정의 {len(mfields)}요소 · 검증기 게이트 {len(gates)}종)")
        elem_results = []
        for elem in ELEMENTS:
            src = mfields.get(elem)
            if not src:
                print(f"  · {elem:5}: (마스터정리에 미정의 — 대조 생략)")
                continue
            anc = anchors(src)
            if not anc:
                continue
            matched = [(full, st) for full, st in anc if st in sk_norm or norm(full) in sk_norm]
            missing = [full for full, st in anc if not (st in sk_norm or norm(full) in sk_norm)]
            cov = len(matched) / len(anc)
            mset = {st for _, st in matched}
            ev = evidence_line(skill_md, mset)
            ok = cov >= 0.5 and len(matched) >= 2
            elem_results.append(ok)
            mark = "✓" if ok else "✗"
            print(f"  {mark} {elem:5} cov {len(matched):2}/{len(anc):<2} ({cov*100:3.0f}%)")
            print(f"       ├─출처[마스터]: 「{src[:80]}」")
            print(f"       ├─근거[SKILL]: 「{ev}」")
            print(f"       ├─매칭앵커: {', '.join(st for _, st in matched[:12])}")
            if missing:
                print(f"       └─누락앵커: {', '.join(missing[:8])}")
            if elem in ("기능", "가드레일") and gates:
                print(f"       └─결정론게이트: {' '.join('[' + g + ']' for g in gates[:10])}")
        rep_ok = all(elem_results) and len(elem_results) > 0
        all_pass = all_pass and rep_ok
        rep_summary.append((group, rep_ok, sum(elem_results), len(elem_results)))

    if verbose:
        print("\n" + "=" * 100)
        for g, ok, n, t in rep_summary:
            print(f"  {'✓' if ok else '✗'} {g:22} {n}/{t} 요소 결정론 대조 통과")
        print("=" * 100)
        print(f"13 대표: {'전부 요소 1:1 대조 통과 (출처=두 파일 원문, 게이트=검증기 실코드) ✓' if all_pass else '일부 미달 ✗'}")
    return {g: ok for g, ok, _, _ in rep_summary}


def main():
    res = run(verbose=True)
    return 0 if res and all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())

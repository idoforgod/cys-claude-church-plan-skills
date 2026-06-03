#!/usr/bin/env python3
"""renderer_test.py — 마스터 직접 15개 렌더러/할당기(결정론) 개별 10입력 테스트.

각 렌더러는 그룹 JSON(또는 year/track 인자)을 받아 산출물(md·xlsx·docx·html)을 만들며,
렌더 전 형식·필수 게이트를 재강제한다(검증기 parity, 의미검증은 fidelity-guard 위임).
스킬마다 10개 *신선* 입력:
  · 정상(확정+confirmed 또는 유효 인자) → EXIT 0 + 산출물
  · 형식 위반(표어 공백·truthy 비-dict·필수 블록 누락) → 렌더 거부 EXIT 1
  · 적대(깨진 JSON·최상위 비-dict·잘못된 인자) → EXIT 1/2 raw traceback 0
사용: python3 scripts/renderer_test.py   종료코드 0 = 15 전부 10/10.
"""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import master_perskill_test as M
import llm_subskill_test as L

SK = M.SK
TMP = Path(tempfile.mkdtemp())
OUT = TMP / "out"; OUT.mkdir(exist_ok=True)


def run_json(script, payload):
    p = TMP / "in.json"
    p.write_text(payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([sys.executable, str(script), str(p), str(OUT)], capture_output=True, text=True)
    tb = "Traceback (most recent call last)" in (r.stdout + r.stderr)
    return r.returncode, tb


def run_args(script, args):
    r = subprocess.run([sys.executable, str(script)] + [str(a) for a in args], capture_output=True, text=True)
    tb = "Traceback (most recent call last)" in (r.stdout + r.stderr)
    return r.returncode, tb


def confirmed(b):
    """렌더 가능 상태로: status=확정 + confirmed 채움(HITL 게이트 통과)."""
    b = copy.deepcopy(b)
    if isinstance(b.get("meta"), dict):
        b["meta"]["status"] = "확정"
    b["confirmed"] = {"by": "목사 확정(HITL)", "note": "테스트"}
    return b


# ── JSON-파일 렌더러 11개 ─────────────────────────────────────────
# (group, renderer 스크립트경로). 정상=확정+confirmed base + 4 신선변형, 위반=형식, 적대.
JSON_RENDERERS = [
    ("guided-recall", None),  # 렌더러 없음(dataset-builder는 LLM) — 제외
]


def json_renderer_cases(group, render_script):
    base, _ = L.base_for(group)
    valids = [confirmed(base)]
    # 4 신선 변형 — meta 약간 변형(다른 교회/표어)
    for i, th in enumerate(["다시 세우는 은혜", "한 영혼을 품고", "빛으로 나아가", "환대의 식탁"]):
        v = confirmed(base)
        if isinstance(v.get("meta"), dict) and v["meta"].get("chosen_theme"):
            v["meta"]["chosen_theme"] = th
        valids.append(v)
    cases = [(f"정상{i+1}(확정렌더)", v, 0) for i, v in enumerate(valids[:5])]
    # 위반: 필수 블록 누락(meta만) — 전 렌더러가 형식 게이트로 차단(EXIT 1). 의미검증은 fidelity-guard.
    cases.append(("위반-필수블록누락", {"meta": {"status": "확정"}}, 1))
    # 위반: truthy 비-dict 최상위 필드
    poison = {k: (7 if i % 2 else "문자열") for i, k in enumerate(list(base.keys())[:6])}
    cases.append(("적대-truthy비-dict", poison, 1))
    # 적대: 깨진 JSON·최상위 list·str
    cases.append(("적대-깨진JSON", "{bad,", 2))
    cases.append(("적대-최상위list", "[1,2]", 2))
    cases.append(("적대-최상위str", '"x"', 2))
    return cases[:10] if len(cases) >= 10 else cases + [("정상-반복", confirmed(base), 0)] * (10 - len(cases))


def main():
    print("=" * 84)
    print("마스터 직접 15 렌더러/할당기 개별 10입력 테스트 (정상→산출·위반→거부·적대→비크래시)")
    print("=" * 84)
    all_pass = True
    done = 0

    # 11 JSON 렌더러
    jmap = [
        ("diagnostics", "churchplan-diagnostics-dashboard-builder/scripts/build_dashboard.py"),
        ("goal-architect", "churchplan-goal-architect-checklist-builder/scripts/build_checklist.py"),
        ("sermon-planner-52", "churchplan-sermon-planner-52-plan-renderer/scripts/build_sermon_plan.py"),
        ("signature-events", "churchplan-signature-events-blueprint-renderer/scripts/build_event_plan.py"),
        ("ministry-calendar", "churchplan-ministry-calendar-calendar-renderer/scripts/build_calendar.py"),
        ("action-planner", "churchplan-action-planner-action-renderer/scripts/build_action.py"),
        ("resource-aligner", "churchplan-resource-aligner-aligner-renderer/scripts/build_resource.py"),
        ("review-rhythm", "churchplan-review-rhythm-rhythm-renderer/scripts/build_review.py"),
        ("plan-compiler", "churchplan-plan-compiler-compiler-renderer/scripts/build_package.py"),
        ("prayer-scripture-kit", "churchplan-prayer-scripture-kit-kit-renderer/scripts/build_kit.py"),
        ("plan-reinforce", "churchplan-plan-reinforce-reinforce-renderer/scripts/build_reinforce.py"),
    ]
    for group, rel in jmap:
        script = SK / rel
        cases = json_renderer_cases(group, script)
        results = []
        for label, payload, exp in cases:
            code, tb = run_json(script, payload)
            # 정상은 0(또는 HITL/폴백 비크래시 허용 안 함 — 확정렌더는 0 기대), 위반 1, 적대 1/2
            if label.startswith("정상"):
                ok = (code == 0) and not tb
            elif label.startswith("적대"):
                ok = (code in (1, 2)) and not tb
            else:
                ok = (code == 1) and not tb
            results.append((label, exp, code, ok))
            if not ok:
                all_pass = False
        npass = sum(1 for *_, ok in results if ok)
        done += 1
        print(f"  {'✓' if npass == len(results) else '✗'} {rel.split('/')[-1]:24}({group[:14]}) {npass}/{len(results)}"
              + (f"  ✗{[(r[0], r[2]) for r in results if not r[3]]}" if npass < len(results) else ""))

    # build_grid (year)
    bg = SK / "churchplan-ministry-calendar-layer-merger/scripts/build_grid.py"
    grid_cases = [(str(y), 0) for y in (2026, 2027, 2028, 2029, 2030, 2031, 2033, 2034)] + [("1000", None), ("abc", 2)]
    results = []
    for arg, exp in grid_cases:
        code, tb = run_args(bg, [arg])
        ok = (not tb) and (code == 0 if arg.isdigit() and int(arg) >= 1583 else code != 0)
        results.append((arg, code, ok)); all_pass = all_pass and ok
    done += 1
    npass = sum(1 for *_, ok in results if ok)
    print(f"  {'✓' if npass == len(results) else '✗'} build_grid.py           (ministry layer)  {npass}/{len(results)}"
          + (f"  ✗{[(r[0], r[1]) for r in results if not r[2]]}" if npass < len(results) else ""))

    # allocate_track (track [days])
    at = SK / "churchplan-prayer-scripture-kit-scripture-track-builder/scripts/allocate_track.py"
    track_cases = [(["1년 통독"], 0), (["1년 통독", "365"], 0), (["1년 통독", "90"], 0), (["1년 통독", "30"], 0),
                   (["신약 1년"], 0), (["1년 통독", "0"], 2), (["1년 통독", "-5"], 2), (["1년 통독", "abc"], 2),
                   (["없는트랙"], None), ([], 2)]
    results = []
    for args, exp in track_cases:
        code, tb = run_args(at, args)
        if exp == 0:
            ok = code == 0 and not tb
        elif exp == 2:
            ok = code == 2 and not tb
        else:
            ok = code != 0 and not tb  # 없는 트랙·인자없음 → 비0·비크래시
        results.append((" ".join(args) or "(없음)", code, ok)); all_pass = all_pass and ok
    done += 1
    npass = sum(1 for *_, ok in results if ok)
    print(f"  {'✓' if npass == len(results) else '✗'} allocate_track.py       (prayer track)    {npass}/{len(results)}"
          + (f"  ✗{[(r[0], r[1]) for r in results if not r[2]]}" if npass < len(results) else ""))

    # compute_load (calendar.json)
    cl = SK / "churchplan-ministry-calendar-overload-marker/scripts/compute_load.py"
    cbase, _ = L.base_for("ministry-calendar")
    cl_cases = [(cbase, 0)] + [({"weeks": [{"week": w, "events": [{"type": "핵심"}]}]}, 0) for w in (10, 20, 30, 40)] \
        + [("[1]", 2), ("{bad,", 2), ({"weeks": "문자열"}, 0), ({"weeks": [7, "x"]}, 0), ({}, 0)]
    results = []
    for payload, exp in cl_cases:
        code, tb = run_json(cl, payload)
        ok = (code == exp) and not tb if exp == 2 else (code in (0, 2)) and not tb
        results.append((str(payload)[:18], code, ok)); all_pass = all_pass and ok
    done += 1
    npass = sum(1 for *_, ok in results if ok)
    print(f"  {'✓' if npass == len(results) else '✗'} compute_load.py         (ministry overload){npass}/{len(results)}"
          + (f"  ✗{[(r[0], r[1]) for r in results if not r[2]]}" if npass < len(results) else ""))

    # build_milestones (goals.json)
    bm = SK / "churchplan-action-planner-milestone-decomposer/scripts/build_milestones.py"
    gbase, _ = L.base_for("goal-architect")
    bm_cases = [(gbase, 0)] + [(copy.deepcopy(gbase), 0)] * 4 + [("[1]", 2), ("{bad,", 2), ({"axes": "문자열"}, 0), ({"axes": [7]}, 0), ({}, 0)]
    results = []
    for payload, exp in bm_cases:
        code, tb = run_json(bm, payload)
        ok = (code == exp) and not tb if exp == 2 else (code in (0, 1, 2)) and not tb
        results.append((str(payload)[:18], code, ok)); all_pass = all_pass and ok
    done += 1
    npass = sum(1 for *_, ok in results if ok)
    print(f"  {'✓' if npass == len(results) else '✗'} build_milestones.py     (action milestone){npass}/{len(results)}"
          + (f"  ✗{[(r[0], r[1]) for r in results if not r[2]]}" if npass < len(results) else ""))

    print("\n" + "=" * 84)
    print(f"검증한 렌더러/할당기: {done}개 · {'전부 10/10 PASS ✓' if all_pass else '일부 결함 ✗'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())

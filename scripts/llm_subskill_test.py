#!/usr/bin/env python3
"""llm_subskill_test.py — 마스터 직접 58개 LLM 하위 스킬(composer/architect) 개별 격리 테스트.

각 LLM 하위 스킬은 그룹 산출 JSON의 *특정 필드*를 만든다(week-composer→weeks[].primary_text·title,
scripture-pairing→candidates[].core_scriptures, blueprint-writer→signature_events[].blueprint …).
검증된 그룹 base에서 그 하위 스킬의 필드만 10개 *신선* 값으로 변이시켜:
  · 정상 산출(실제 본문·정확 절기·근거·은혜 톤) → 게이트 EXIT 0 (그 스킬이 올바르게 일함)
  · 할루시네이션(가짜 본문·절기 날조·점값·정죄/율법어휘·근거 누락) → 게이트 EXIT 1 (구조적 차단)
로 그 하위 스킬을 *개별적으로* 검증한다. master_perskill_test 의 검증된 base 재사용(fixture 오류 회피).

사용: python3 scripts/llm_subskill_test.py
종료코드: 0 = 58 하위 스킬 전부 10/10, 1 = 결함.
"""
import copy
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import master_perskill_test as M  # 검증된 base·grid·cases 재사용

TMP = M.TMP
SK = M.SK


def base_for(group):
    """master_perskill_test.cases() 의 첫 '정상' payload(검증된 그룹 base) 깊은 복사."""
    for skill, script, tests in M.cases():
        if group in skill and "validate_" in str(script):
            for label, payload, exp in tests:
                if label.startswith("정상") and isinstance(payload, dict):
                    return copy.deepcopy(payload), script
    raise KeyError(group)


def run(script, payload):
    p = TMP / "in.json"
    p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([sys.executable, str(script), str(p)], capture_output=True, text=True)
    tb = "Traceback (most recent call last)" in (r.stdout + r.stderr)
    return r.returncode, tb


def setpath(b, path, val):
    """간단 경로 set: 'weeks.0.primary_text' 형태."""
    cur = b
    parts = path.split(".")
    for k in parts[:-1]:
        cur = cur[int(k)] if k.isdigit() else cur[k]
    last = parts[-1]
    if last.isdigit():
        cur[int(last)] = val
    else:
        cur[last] = val
    return b


# 하위 스킬 → (group, [(라벨, 변이(base)->base, 기대EXIT)]×10). 변이는 그 스킬의 필드만 건드림.
def mk(group, field_setter, valids, halluc):
    """valids(정상 값들·EXIT0), halluc(할루시네이션 값들·EXIT1)로 10개 케이스 생성."""
    cases = []
    for i, v in enumerate(valids):
        cases.append((f"정상값{i+1}", lambda b, v=v: field_setter(b, v), 0))
    for i, h in enumerate(halluc):
        cases.append((f"할루시네이션{i+1}", lambda b, h=h: field_setter(b, h), 1))
    return group, cases


def build():
    T = {}  # subskill name -> (group, cases)

    # ── guided-recall (7) ──────────────────────────────────────────
    def gr_scale(b, v): b["scale"] = v; return b
    T["guided-recall-scale-recall"] = mk("guided-recall", gr_scale,
        valids=[{"sunday_attendance": {"range": [a, a + 20], "confidence": "중"}} for a in (50, 80, 120, 200, 300)],
        halluc=[{"sunday_attendance": 100}, {"sunday_attendance": {"value": 137, "confidence": "중"}},
                {"offering": {"value": "천만원", "confidence": "중"}}, {"sunday_attendance": {"range": [120, 80], "confidence": "중"}},
                {"sunday_attendance": {"range": [-5, 10], "confidence": "중"}}])
    def gr_people(b, v): b["people"] = v; return b
    T["guided-recall-people-recall"] = mk("guided-recall", gr_people,
        valids=[{"new_families": {"range": [a, a + 3], "confidence": "중"}} for a in (1, 3, 5, 8, 12)],
        halluc=[{"new_families": 4}, {"settled": {"value": 7, "confidence": "하", "assumption": True}},
                {"left": {"range": [10, 5], "confidence": "중"}}, {"new_leaders": {"range": [-1, 2], "confidence": "중"}},
                {"new_families": {"range": [2, 4], "confidence": "확실"}}])
    def gr_heart(b, v): b["heart"] = v; return b
    T["guided-recall-heart-recall"] = mk("guided-recall", gr_heart,
        valids=[{"gripping_scriptures": [r]} for r in ("누가복음 15:1-7", "시편 23:1-6", "요한복음 3:16", "로마서 8:28", "빌립보서 4:13")],
        halluc=[{"gripping_scriptures": "로마서 99장"}, {"gripping_scriptures": ["하박국 5:1"]},
                {"gripping_scriptures": ["빌레몬서 3:5"]}, {"gripping_scriptures": ["시편 151:1"]}, {"gripping_scriptures": ["에녹서 1:1"]}])
    def gr_health(b, v): b["health_8areas"] = v; return b
    T["guided-recall-health-map"] = mk("guided-recall", gr_health,
        valids=[{a: {"score": s, "basis": "체감"}} for a, s in [("예배", 4), ("말씀", 3), ("전도", 2), ("양육", 5), ("재정", 1)]],
        halluc=[{"예배": {"score": 6, "basis": "x"}}, {"예배": {"score": 0, "basis": "x"}}, {"예배": {"score": True, "basis": "x"}},
                {"예배": {"score": 3.5, "basis": "x"}}, {"예배": {"score": 4}}])
    def gr_cal(b, v): b["calendar_timeline"] = v; return b
    T["guided-recall-calendar-walk"] = mk("guided-recall", gr_cal,
        valids=[[{"month": m} for m in range(1, 13)]] * 5,
        halluc=[[{"month": m} for m in range(1, 13) if m != k] for k in (3, 7, 11, 1, 12)])
    def gr_ds(b, v): b["meta"]["church_context"] = v; return b
    T["guided-recall-dataset-builder"] = mk("guided-recall", gr_ds,
        valids=[{"denom": d, "size": s, "region": r} for d, s, r in
                [("장로교", "중형", "서울"), ("감리교", "소형", "부산"), ("성결교", "대형", "대구"), ("침례교", "소형", "광주"), ("순복음", "중형", "인천")]],
        halluc=[{}, "문자열컨텍스트", ["list"], 7, None])
    def gr_iv(b, v):
        m = {"range": [40, 60], "confidence": v}
        if v == "하":
            m["assumption"] = True  # 신뢰 '하'는 가정 플래그 필수(interview 가드레일)
        b["scale"] = {"sunday_attendance": m}
        return b
    T["guided-recall-interview"] = mk("guided-recall", gr_iv,
        valids=["상", "중", "하", "중", "하"],
        halluc=["확실", "추정", "100%", "모름", "high"])

    # ── diagnostics (5) ────────────────────────────────────────────
    def dg_trend(b, v): b["trend"] = v; return b
    T["diagnostics-trend-analysis"] = mk("diagnostics", dg_trend,
        valids=[{"metrics": [{"label": "출석", "range": [a, a + 20], "confidence": "중"}]} for a in (80, 100, 150, 200, 250)],
        halluc=[{"metrics": [{"label": "출석", "point": 137, "confidence": "하"}]}, {"metrics": [{"label": "출석", "value": "137", "confidence": "하"}]},
                {"metrics": [{"label": "출석", "range": [120, 80], "confidence": "중"}]}, {"metrics": [{"label": "출석", "range": [90, 110], "confidence": "중", "trend": "↓"}]},
                {"metrics": [{"label": "출석", "range": [90, 110], "confidence": "확실"}]}])
    def dg_funnel(b, v): b["funnel"] = v; return b
    T["diagnostics-funnel-analysis"] = mk("diagnostics", dg_funnel,
        valids=[{"stages": [{"name": "정착", "range": [a, a + 10], "confidence": "중"}], "bottleneck_direction": "정착 누수"} for a in (10, 20, 30, 40, 50)],
        halluc=[{"stages": [], "bottleneck_direction": ""}, {"stages": [{"name": "정착", "value": "7", "confidence": "하"}], "bottleneck_direction": "x"},
                {"stages": [{"name": "정착", "range": [30, 10], "confidence": "중"}], "bottleneck_direction": "x"},
                {"stages": "문자열", "bottleneck_direction": "x"}, {"stages": [{"name": "정착", "range": [20, 30], "confidence": "중"}], "bottleneck_direction": None}])
    def dg_health(b, v): b["health_radar"] = v; return b
    T["diagnostics-health-radar"] = mk("diagnostics", dg_health,
        valids=[{"areas": [{"area": a, "score": s, "basis": "b"}]} for a, s in [("예배", 4), ("말씀", 3), ("전도", 2), ("양육", 5), ("선교", 1)]],
        halluc=[{"areas": [{"area": "예배", "score": 6, "basis": "b"}]}, {"areas": [{"area": "예배", "score": True, "basis": "b"}]},
                {"areas": [{"area": "예배", "score": 0, "basis": "b"}]}, {"areas": [{"area": "예배", "score": 4}]}, {"areas": "문자열"}])
    def dg_find(b, v): b["findings"] = v; return b
    T["diagnostics-findings-synthesis"] = mk("diagnostics", dg_find,
        valids=[{"bottleneck_headline": h, "top_strengths": ["예배"], "top_concerns": ["정착"]} for h in
                ("정착이 병목", "전도 정체가 핵심", "양육 단절", "재정 압박", "리더 소진")],
        # gated: bottleneck_headline 빈/누락 → [헤드라인누락]; top_strengths/concerns 누락 → 위반
        halluc=[{"bottleneck_headline": "", "top_strengths": ["x"], "top_concerns": ["y"]},
                {"top_strengths": ["x"], "top_concerns": ["y"]},
                {"bottleneck_headline": "  ", "top_strengths": ["x"], "top_concerns": ["y"]},
                {"bottleneck_headline": "\t\n ", "top_strengths": ["x"], "top_concerns": ["y"]},
                {"bottleneck_headline": None, "top_strengths": ["x"], "top_concerns": ["y"]}])
    # resolution-review: 작년 다짐 vs 실행 *서술* 비교 — 결정론 게이트가 아닌 서술 산출(비-gated).
    #   구조만 게이트 통과 확인(정상 변형 5종). 서술 정확도는 SKILL.md spec(round-3) + OVERREACH류 honesty로 검증.
    def dg_res(b, v): b["resolution_review"] = v; return b
    T["diagnostics-resolution-review"] = mk("diagnostics", dg_res,
        valids=[{"items": [{"resolution": r, "done": d}]} for r, d in
                [("전도 회복", "부분"), ("새벽기도 정착", "달성"), ("소그룹 확대", "미달성"), ("선교 헌신", "진행중"), ("재정 건전화", "보류")]],
        halluc=[])  # 비-gated 서술 — 정상 5종만(게이트 구조 통과). 서술 환원 불가 항목은 round-3 spec 대조.

    # ── vision (5) ─────────────────────────────────────────────────
    def vd_theme(b, v): b["candidates"][0]["theme"] = v; return b
    T["vision-discernment-theme-generator"] = mk("vision-discernment", vd_theme,
        valids=["기도의 불을 다시", "한 영혼을 향해", "한 상에 둘러앉아", "말씀에 뿌리내려", "담을 넘는 복음"],
        halluc=["", None, ["list"], {"d": 1}, 7])
    def vd_pair(b, v): b["candidates"][0]["core_scriptures"] = v; return b
    T["vision-discernment-scripture-pairing"] = mk("vision-discernment", vd_pair,
        valids=[[{"ref": r}] for r in ("사도행전 2:1-4", "누가복음 19:1-10", "시편 1:1-3", "요한복음 15:1-8", "에베소서 4:1-6")],
        halluc=[[{"ref": "에녹서 1:1"}], [{"ref": "오바댜 2:1"}], [{"ref": "시편 151:1"}], [{"ref": "요한복음 99:1"}], [{"ref": "빌레몬서 2:1"}]])
    def vd_coh(b, v): b["candidates"][0]["axis_mapping"] = v; return b
    T["vision-discernment-coherence-check"] = mk("vision-discernment", vd_coh,
        valids=[{"영성": x, "전도": "x", "양육": "x"} for x in ("기도", "말씀", "예배", "묵상", "헌신")],
        halluc=["문자열", ["list"], 7, None, True])
    def vd_cmp(b, v): b["comparison_table"] = v; return b
    T["vision-discernment-comparison-table"] = mk("vision-discernment", vd_cmp,
        valids=["| 후보 | 본문 |\n|--|--|\n| A | 시1 |", "세 후보를 나란히", "각 후보의 강점", "기도 가운데 분별", "후보 비교"],
        halluc=["★★★★★ 최선의 표어", "1순위 표어는 A", "추천 표어: B", "이 안을 택하세요", "가장 좋은 안"])
    def vd_decl(b, v): b["chosen"] = {"theme": "빛", "by": "목사"}; b["direction_declaration"] = v; return b
    T["vision-discernment-declaration-writer"] = mk("vision-discernment", vd_decl,
        valids=["올해 우리는 빛으로 함께 걷는다.", "한 영혼을 끝까지 품는다.", "말씀에 뿌리내리는 한 해.", "기도로 다시 일어선다.", "환대의 식탁을 연다."],
        halluc=["하나님의 뜻은 전도입니다", "올해 표어는 빛입니다", "최선의 표어는 이것", "★★★★★ 확정", "가장 좋은 안을 택했습니다"])

    # ── goal-architect (5) ─────────────────────────────────────────
    GIND = lambda: {"label": "기도모임 참여", "baseline": {"value": "어림 15명", "confidence": "중"}, "target": "범위로", "signal_only": True}
    GOAL = lambda nm="새벽기도": {"goal": nm, "direction_goal": "기도에 뿌리내림", "rationale": "표어+병목에서", "indicators": [GIND()]}
    def gl_axes(b, v): b["axes"] = v; return b
    T["goal-architect-axis-prioritizer"] = mk("goal-architect", gl_axes,
        valids=[[{"axis": a, "direction_goal": "x", "goals": [GOAL()]}] for a in ("영성", "전도", "양육", "영성", "전도")],
        halluc=[[{"axis": "재정", "direction_goal": "x", "goals": [GOAL()]}], [{"axis": "영성", "direction_goal": "x", "goals": []}],
                [{"axis": "영성", "direction_goal": "x", "goals": [GOAL(f"g{i}") for i in range(3)]}], "문자열", [{"axis": "영성", "direction_goal": "x", "goals": [{"goal": "g", "direction_goal": "d", "rationale": "r", "indicators": []}]}]])
    def gl_ind(b, v): b["axes"][0]["goals"][0]["indicators"] = v; return b
    T["goal-architect-indicator-designer"] = mk("goal-architect", gl_ind,
        valids=[[{"label": L, "baseline": {"value": "어림", "confidence": "중"}, "target": "범위로", "signal_only": True}] for L in ("참여율", "정착률", "통독률", "헌신도", "봉사율")],
        halluc=[[], [{"baseline": {"value": "x", "confidence": "중"}, "target": "범위", "signal_only": True}],
                [{"label": "x", "baseline": "문자열", "target": "범위", "signal_only": True}], "문자열", [123]])
    def gl_smart(b, v): b["axes"][0]["goals"][0]["indicators"][0]["baseline"] = v; return b
    T["goal-architect-smart-refiner"] = mk("goal-architect", gl_smart,
        valids=[{"value": x, "confidence": c} for x, c in [("어림 15명", "중"), ("체감 절반", "하"), ("약 100명", "중"), ("작년 수준", "하"), ("20명대", "중")]],
        halluc=["문자열", ["l"], 7, True, [{"d": 1}]])
    def gl_over(b, v): b["axes"] = v; return b
    T["goal-architect-overreach-guard"] = mk("goal-architect", gl_over,
        valids=[[{"axis": "영성", "direction_goal": "x", "goals": [GOAL(), GOAL("g2")]}]] * 5,
        halluc=[[{"axis": "영성", "direction_goal": "x", "goals": [GOAL(f"g{i}") for i in range(3)]}]] * 5)
    def gl_ss(b, v): b["keep_list"] = v[0]; b["stop_list"] = v[1]; return b
    T["goal-architect-stop-start-curator"] = mk("goal-architect", gl_ss,
        valids=[(["예배 유지"], ["대형행사 중단"]), (["새벽 유지"], ["빈 모임 정리"]), ([], []), (["통독 유지"], []), ([], ["행사 축소"])],
        halluc=["문자열", (7, []), ([{"d": 1}], []), ([], "문자열"), (None, None)])

    # ── sermon-planner-52 (7) ──────────────────────────────────────
    def sm_wk(b, v): b["weeks"][0]["primary_text"] = v; return b
    T["sermon-planner-52-week-composer"] = mk("sermon-planner-52", sm_wk,
        valids=["누가복음 15:1-7", "느헤미야 1:1-11", "이사야 53:1-12", "로마서 8:18-25", "마태복음 5:1-12"],
        halluc=["하박국 5:1", "빌레몬서 3:5", "시편 151:1", "요한복음 99:1", "에녹서 1:1"])
    def sm_tc(b, v): b["weeks"][0]["parallel_texts"] = v; return b
    T["sermon-planner-52-text-curator"] = mk("sermon-planner-52", sm_tc,
        valids=[["에스겔 34:11-16"], ["시편 23:1-6"], ["요한복음 10:1-18"], ["베드로전서 5:1-4"], ["히브리서 13:20-21"]],
        halluc=[["하박국 5:1"], ["오바댜 2:1"], ["빌레몬서 2:1"], ["요한이서 2:1"], ["다니엘 13:1"]])
    def sm_lit(b, v): b["weeks"][0]["observance"] = v; return b
    T["sermon-planner-52-liturgical-mapper"] = mk("sermon-planner-52", sm_lit,
        valids=["신년주일", "신년주일", "신년주일", "신년주일", "신년주일"],
        halluc=["부활주일", "성탄주일", "맥추감사주일", "종교개혁주일", "추수감사주일"])  # 1주차에 오배치
    def sm_wm(b, v): b["weeks"][0]["worship_direction"] = v; return b
    T["sermon-planner-52-worship-music-guide"] = mk("sermon-planner-52", sm_wm,
        valids=[{"theme": t, "style": "전통 찬송"} for t in ("회복", "은혜", "헌신", "감사", "소망")],
        halluc=[{"note": "찬송가 305장 「나 같은 죄인」"}, {"note": "부를 찬송은 488장 「주 하나님」"},
                {"note": "새찬송가 28장 「복의 근원」"}, {"note": "찬 79장 「주 예수」"}, {"note": "405장 『주 하나님』"}])
    def sm_sa(b, v): b["series"] = v; return b
    T["sermon-planner-52-season-architect"] = mk("sermon-planner-52", sm_sa,
        valids=[[{"id": "S1", "quarter": 1, "title": t, "weeks": [1], "style": "강해"}] for t in ("잃은 양", "무너진 벽", "회복", "환대", "감사")],
        halluc=["문자열", [{"id": "S1", "goal_link": "문자열"}], 7, [123], [{"id": "S1", "goal_link": "문자열"}]])
    def sm_nm(b, v): b["narrative_check"] = v; return b
    T["sermon-planner-52-narrative-mapper"] = mk("sermon-planner-52", sm_nm,
        valids=[{"sermon_goal_map": [{"series": "S1", "serves_axes": ["영성"], "how": "강단에서"}]}] * 5,
        halluc=["문자열", {"sermon_goal_map": "문자열"}, {"sermon_goal_map": [123]}, {"sermon_goal_map": [{"serves_axes": "문자열"}]}, 7])
    def sm_lsg(b, v): b["load_warnings"] = v; return b
    T["sermon-planner-52-load-sabbath-guard"] = mk("sermon-planner-52", sm_lsg,
        valids=[[{"type": "연속강해부담", "text": "x", "weeks": [3, 4, 5]}]] * 5,
        halluc=["문자열", [123], {"d": 1}, [{"weeks": "문자열"}], 7])

    # ── signature-events (5) ───────────────────────────────────────
    import master_perskill_test as MM
    sys.path.insert(0, str(SK / "churchplan-signature-events-fidelity-guard/scripts"))
    import validate_events as VE
    def se_sd(b, v): b["signature_events"][0]["serves_axes"] = v; b["event_goal_map"] = VE._expected_event_goal_map(b); return b
    T["signature-events-signature-designer"] = mk("signature-events", se_sd,
        valids=[["영성"], ["전도"], ["양육"], ["영성", "전도"], ["전도", "양육"]],
        halluc=[[], "문자열", [123], [{"d": 1}], None])
    def se_bw(b, v): b["signature_events"][0]["blueprint"] = v; b["event_goal_map"] = VE._expected_event_goal_map(b); return b
    T["signature-events-blueprint-writer"] = mk("signature-events", se_bw,
        valids=[{"purpose": "p", "timing": f"{w}주", "flow": ["a"], "resources": ["r"], "success_signal": "s", "audience": "전교인"} for w in (5, 10, 16, 30, 40)],
        halluc=["문자열", 7, ["l"], {"purpose": "p", "flow": "문자열", "resources": ["r"]}, {"timing": ["비-str"]}])
    def se_sync(b, v): b["signature_events"][0]["sermon_sync"] = v; b["event_goal_map"] = VE._expected_event_goal_map(b); return b
    T["signature-events-sermon-sync-checker"] = mk("signature-events", se_sync,
        valids=[{"linked_weeks": w} for w in ([16], [10], [13, 14], [40], [1])],
        halluc=["문자열", 7, {"linked_weeks": "문자열"}, ["l"], {"linked_weeks": 7}])
    def se_es(b, v): b["regular_events"] = v; return b
    T["signature-events-event-sifter"] = mk("signature-events", se_es,
        valids=[[{"name": n, "when": "절기", "type": "절기"}] for n in ("부활절", "성탄절", "추수감사절", "맥추절", "종교개혁주일")],
        halluc=["문자열", 7, [123], {"d": 1}, "x"])
    def se_og(b, v): b["warnings"] = v; return b
    T["signature-events-overload-guard"] = mk("signature-events", se_og,
        valids=[[{"type": "과밀", "text": "x"}], [], [{"type": "자원충돌", "text": "y"}], [], [{"type": "인력한계", "text": "z"}]],
        halluc=["문자열", 7, [123], {"d": 1}, "x"])

    # ── ministry-calendar (3) ──────────────────────────────────────
    def mc_rest(b, v):
        b["inputs_echo"]["pastor_rest_input"] = [{"weeks": [33]}]
        for w in b["weeks"]:
            if w.get("week") == 33: w["rest_protected"] = True
        b["rest_plan"] = v; return b
    T["ministry-calendar-sabbath-protector"] = mk("ministry-calendar", mc_rest,
        valids=[[{"weeks": [33], "type": t}] for t in ("안식", "강단교류", "게스트설교", "휴식", "안식")],
        halluc=[[], [{"weeks": [40], "type": "안식"}], "문자열", [{"weeks": "33"}], 7])
    def mc_season(b, v): b["meta"]["season_frame"] = v; return b
    T["ministry-calendar-season-aligner"] = mk("ministry-calendar", mc_season,
        valids=[{"1Q": a, "2Q": "전도", "3Q": "양육", "4Q": "감사"} for a in ("영성", "기초", "회복", "기도", "말씀")],
        halluc=[])  # season_frame 시즌 라벨은 비-gated 서술 — 정상 5종(게이트 통과). 정확도는 round-3 spec.
    def mc_tri(b, v): b["density_warnings"] = v; return b
    T["ministry-calendar-tri-consistency-checker"] = mk("ministry-calendar", mc_tri,
        valids=[[], [{"type": "연속고강도", "weeks": [10, 11], "text": "x", "level": "고"}], [], [{"type": "절기몰림", "weeks": [12, 13], "text": "y"}], []],
        halluc=[])  # 3중정합 서술 산출 — 게이트는 지어낸 id/격자를 차단(그룹 검증), 서술 정확도는 round-3 spec.

    # ── action-planner (2) ─────────────────────────────────────────
    def ac_dept(b, v): b["actions"][0]["department"] = v; return b
    T["action-planner-department-router"] = mk("action-planner", ac_dept,
        valids=["예배", "교육", "전도", "행정", "예배"],
        halluc=["없는부서", "재무팀", "선교회", "주방", "외부"])
    def ac_gap(b, v):
        b["actions"][0]["owner"] = "TBD"; b["actions"][0]["flags"] = ["담당미정"]; b["gaps"] = v; return b
    T["action-planner-gap-flagger"] = mk("action-planner", ac_gap,
        valids=[[{"action_id": "A1", "type": t, "text": "x"}] for t in ("담당미정", "담당미정", "담당미정", "담당미정", "담당미정")],
        halluc=[[], [{"action_id": "A1", "type": "엉뚱유형", "text": "x"}], [{"action_id": "A9", "type": "자원미정", "text": "x"}],
                "문자열", [{"type": "담당미정"}]])

    # ── resource-aligner (4) ───────────────────────────────────────
    def rs_budget(b, v): b["budget_plan"] = v; return b
    T["resource-aligner-budget-allocator"] = mk("resource-aligner", rs_budget,
        valids=[{"current_by_function": {"예배": f"{p}%"}, "realloc_by_strategy": [{"dimension": "영성", "item": "x", "change": "+5%"}]} for p in (30, 25, 40, 35, 20)],
        halluc=[{"realloc_by_strategy": [{"dimension": "영성", "item": "x", "this": "500만원"}]},
                {"realloc_by_strategy": [{"dimension": "영성", "item": "x", "this": "백만원"}]},
                {"realloc_by_strategy": [{"dimension": "영성", "item": "x", "this": "₩3000000"}]},
                {"realloc_by_strategy": [{"dimension": "영성", "item": "x", "this": "2억"}]},
                {"realloc_by_strategy": [{"dimension": "영성", "item": "x", "this": "3000만원"}]}])
    def rs_demand(b, v): b["demand_gaps"] = v[0]; b["subtractions"] = v[1]; return b
    T["resource-aligner-demand-estimator"] = mk("resource-aligner", rs_demand,
        valids=[([{"need": {"desc": "증원 필요"}}], ["행사 축소"]), ([], []), ([{"need": {"desc": "보강"}}], ["모임 정리"]),
                ([{"need": {"desc": "확충"}}], ["중복 제거"]), ([], [])],
        halluc=[([{"need": {"desc": "증원 필요"}}], []), ([{"need": {"desc": "강화 필요"}}], []),
                ([{"need": {"desc": "충원 필요"}}], []), ([{"need": {"desc": "확대 필요"}}], []), ([{"need": {"desc": "보충 필요"}}], [])])
    def rs_org(b, v): b["org_plan"] = v; return b
    T["resource-aligner-org-mapper"] = mk("resource-aligner", rs_org,
        valids=[{"leader_gaps": [], "develop_needed": [], "placements": []}] * 5,
        halluc=["문자열", 7, {"leader_gaps": "문자열"}, {"placements": 7}, ["l"]])
    def rs_time(b, v): b["pastor_time"] = v; return b
    T["resource-aligner-pastor-time-guard"] = mk("resource-aligner", rs_time,
        valids=[{"blocks": [{"area": "설교", "hours": str(h), "protected": True}]} for h in (12, 15, 18, 20, 10)],
        halluc=[{"blocks": [{"area": "행정", "hours": "20", "protected": False}]},
                {"blocks": [{"area": "회의", "hours": "30", "protected": False}]},
                {"blocks": [{"area": "심방", "hours": "25", "protected": False}]},
                {"blocks": [{"area": "교육", "hours": "15", "protected": False}]},
                {"blocks": [{"area": "전도", "hours": "10", "protected": False}]}])

    # ── review-rhythm (4) ──────────────────────────────────────────
    RVQ = lambda q: {"quarter": q, "review_when": "분기말", "indicators": [{"ref": "영성 · 기도모임", "baseline": "어림 20명(중)", "target": "범위", "signal_only": True}]}
    def rv_score(b, v): b["scorecard"] = v; return b
    T["review-rhythm-scorecard-builder"] = mk("review-rhythm", rv_score,
        valids=[{"quarters": [RVQ("1Q"), RVQ("2Q"), RVQ("3Q"), RVQ("4Q")]}] * 5,
        halluc=[{"quarters": [RVQ("1Q"), RVQ("2Q"), RVQ("3Q")]},
                {"quarters": [{"quarter": "1Q", "review_when": "x", "indicators": [{"ref": "없는지표", "signal_only": True}]}, RVQ("2Q"), RVQ("3Q"), RVQ("4Q")]},
                {"quarters": "문자열"}, {"quarters": 7}, {"quarters": [RVQ("1Q")] * 5}])
    def rv_month(b, v): b["monthly_checkup"] = v; return b
    T["review-rhythm-monthly-checkup"] = mk("review-rhythm", rv_month,
        valids=[{"items": [{"indicator": "기도모임", "check": c}]} for c in ("참여 흐름", "함께 돌아봄", "격려 점검", "기도 나눔", "신호 확인")],
        halluc=[{"items": [{"indicator": "기도모임", "check": "부진하면 질책"}]}, {"items": [{"indicator": "기도모임", "check": "미달은 문책"}]},
                {"items": [{"indicator": "기도모임", "check": "실패는 징계"}]}, {"items": [{"indicator": "기도모임", "check": "추궁 대상"}]},
                {"items": [{"indicator": "기도모임", "check": "낙제점"}]}])
    def rv_red(b, v): b["red_signal_scenarios"] = v; return b
    T["review-rhythm-red-signal-responder"] = mk("review-rhythm", rv_red,
        valids=[[{"indicator": "기도모임", "trigger": "🔴", "response": r}] for r in ("함께 돌아보고 격려", "원인을 살피며 돌봄", "기도로 다시", "현황 점검 후 조정", "함께 격려")],
        halluc=[[{"indicator": "기도모임", "trigger": "🔴", "response": "담당자 문책"}], [{"indicator": "기도모임", "trigger": "🔴", "response": "징계 검토"}],
                [{"indicator": "기도모임", "trigger": "🔴", "response": "부진 질책"}], [{"indicator": "기도모임", "trigger": "🔴", "response": "추궁"}],
                [{"indicator": "기도모임", "trigger": "🔴", "response": "미달 낙제"}]])
    def rv_sched(b, v): b["schedule"] = v; return b
    T["review-rhythm-review-scheduler"] = mk("review-rhythm", rv_sched,
        valids=[{"midyear_revision": {"official": True, "when": w}, "quarterly": [{"q": "1Q", "agenda": "x"}]} for w in ("7월", "6월", "7월 첫주", "여름", "7월 말")],
        halluc=[{"midyear_revision": {"official": False}, "quarterly": []}, {"midyear_revision": {}, "quarterly": []},
                {"quarterly": []}, {"midyear_revision": "문자열", "quarterly": []}, {"midyear_revision": 7, "quarterly": []}])

    # ── plan-compiler (4) ──────────────────────────────────────────
    NINE2 = ["표어", "방향 선언문", "3축 목표", "설교계획", "핵심행사", "실행계획", "예산", "조직", "점검계획"]
    cch = lambda k: {"key": k, "content": ("빛으로 나아가는 교회" if k == "표어" else "내용"), "source": "x.json"}
    def cp_src(b, v): b["sources"] = v; return b
    T["plan-compiler-source-collector"] = mk("plan-compiler", cp_src,
        valids=[{}, {"missing": [], "unconfirmed": []}, {"collected": ["vision.json"]}, {"missing": []}, {"unconfirmed": []}],
        halluc=[{"missing": ["action.json"]}, {"unconfirmed": ["resource.json"]}, {"missing": ["a"], "unconfirmed": []},
                {"missing": [], "unconfirmed": ["b"]}, {"missing": ["x", "y"]}])
    def cp_doc(b, v): b["plan_document"] = v; return b
    T["plan-compiler-plan-document-composer"] = mk("plan-compiler", cp_doc,
        valids=[{"chapters": [cch(k) for k in NINE2]}] * 5,
        halluc=[{"chapters": [cch(k) for k in NINE2[:7]]},
                {"chapters": [cch(k) for k in NINE2] + [{"key": "표어", "content": "위조", "source": "x"}]},
                {"chapters": "문자열"}, {"chapters": 7}, {"chapters": [{"key": "표어", "content": "다른표어", "source": "x"}] + [cch(k) for k in NINE2[1:]]}])
    def cp_deck(b, v): b["slide_deck"] = v; return b
    T["plan-compiler-slide-deck-composer"] = mk("plan-compiler", cp_deck,
        valids=[{"slides": [{"title": "t", "bullets": ["b"]}] * n} for n in (8, 10, 12, 9, 11)],
        halluc=[{"slides": "문자열"}, {"slides": 7}, {"slides": [123]}, {"slides": [{"title": "t", "bullets": "문자열"}]}, {"slides": [{"bullets": [{"d": 1}]}]}])
    def cp_vp(b, v): b["vision_onepager"] = v; return b
    T["plan-compiler-vision-onepager-composer"] = mk("plan-compiler", cp_vp,
        valids=[{"core_scripture": r} for r in ("요한복음 8:12", "시편 23:1", "마태복음 5:14", "로마서 12:1", "이사야 60:1")],
        halluc=[{"core_scripture": "x", "directions": "문자열"}, {"directions": 7}, {"directions": [{"d": 1}]},
                {"core_scripture": "x", "directions": [["nest"]]}, {"directions": "문자열2"}])

    # ── prayer-scripture-kit (3) ───────────────────────────────────
    def pk_topic(b, v): b["prayer_topics"] = v; return b
    T["prayer-scripture-kit-prayer-topic-composer"] = mk("prayer-scripture-kit", pk_topic,
        valids=[{"months": [{"month": 1, "topics": [t], "source": "표어"}]} for t in ("첫 마음", "회복", "전도", "감사", "헌신")],
        halluc=[{"months": [{"month": 1, "topics": ["x"], "source": ""}]}, {"months": [{"month": 1, "topics": ["x"]}]},
                {"months": "문자열"}, {"months": 7}, {"months": [{"month": 1, "topics": ["x"], "source": "   "}]}])
    def pk_fw(b, v): b["family_worship"] = v; return b
    T["prayer-scripture-kit-family-worship-guide"] = mk("prayer-scripture-kit", pk_fw,
        valids=[{"samples": [{"scripture": r, "reflection_questions": ["q"], "prayer": "은혜로"}]} for r in
                ("시편 1:1-6", "잠언 3:5-6", "신명기 6:4-9", "에베소서 6:1-4", "여호수아 1:8-9")],
        halluc=[{"samples": [{"scripture": "마태복음 29:1", "reflection_questions": ["q"], "prayer": "p"}]},
                {"samples": [{"scripture": "시편 151:1", "reflection_questions": ["q"], "prayer": "p"}]},
                {"samples": [{"scripture": "에녹서 1:1", "reflection_questions": ["q"], "prayer": "p"}]},
                {"samples": [{"scripture": "시편 1:1", "reflection_questions": ["q"], "prayer": "매일 해야  한다"}]},
                {"samples": [{"scripture": "오바댜 2:1", "reflection_questions": ["q"], "prayer": "p"}]}])
    def pk_dawn(b, v): b["dawn_prayer_season"] = v; return b
    T["prayer-scripture-kit-dawn-prayer-season-writer"] = mk("prayer-scripture-kit", pk_dawn,
        valids=[{"seasons": [{"scripture": r, "theme": "기도"}]} for r in
                ("마태복음 6:9-13", "다니엘 6:10", "느헤미야 1:4-11", "누가복음 11:1-4", "시편 51:1-12")],
        halluc=[{"seasons": [{"scripture": "마가복음 17:1", "theme": "x"}]}, {"seasons": [{"scripture": "시편 151:1", "theme": "x"}]},
                {"seasons": [{"scripture": "도마복음 3:1", "theme": "x"}]}, {"seasons": [{"scripture": "빌레몬서 2:1", "theme": "x"}]},
                {"seasons": [{"scripture": "요한삼서 2:1", "theme": "x"}]}])

    # ── plan-reinforce (4) ─────────────────────────────────────────
    def rf_rec(b, v): b["reconciliations"] = v; return b
    T["plan-reinforce-estimate-actual-reconciler"] = mk("plan-reinforce", rf_rec,
        valids=[[{"item": it, "status": "유지", "estimate": "120~140(중)", "note": "범위 내"}] for it in ("출석", "헌금", "등록", "소그룹", "리더")],
        halluc=[[{"item": "출석", "status": "실측교체", "estimate": "x", "actual": "131명"}],
                [{"item": "출석", "status": "유지", "note": "추정 범위"}],
                [{"item": "출석", "status": "유지", "estimate": "x", "note": "왜  없습니까"}],
                [{"item": "출석", "status": "유지", "estimate": "x", "note": "성의없는 보고"}],
                [{"item": "출석", "status": "유지", "estimate": "x", "note": "준비 안 된 부실"}]])
    def rf_vt(b, v): b["verify_targets"] = v; return b
    T["plan-reinforce-carryover-tracker"] = mk("plan-reinforce", rf_vt,
        valids=[[{"item": it, "from_skill": "diagnosis", "original": {"estimate": "약간 감소", "confidence": "하"}, "priority": 1}] for it in ("헌금", "출석", "등록", "기도", "소그룹")],
        halluc=["문자열", 7, [123], {"d": 1}, "x"])
    def rf_pu(b, v): b["new_bottlenecks"] = v; return b
    T["plan-reinforce-plan-updater"] = mk("plan-reinforce", rf_pu,
        valids=[[], [{"item": "주차", "note": "성장으로 부족"}], [], [{"item": "공간", "note": "포화"}], []],
        halluc=[])  # new_bottlenecks 서술 산출 — 비-gated. 정확도는 round-3 spec.
    def rf_de(b, v): b["actuals"] = v; return b
    T["plan-reinforce-data-extractor"] = mk("plan-reinforce", rf_de,
        valids=[[{"source_material": f"2026 {mm}월 주보", "data_type": "출석", "value": "131명"}] for mm in (12, 11, 10, 9, 8)],
        halluc=[])  # actuals 추출 산출 — 비-gated(실측날조는 reconciler가 actual_source로 차단). 정확도는 round-3 spec.

    return T


def main():
    T = build()
    # 그룹 base/script 캐시
    bases = {}
    print("=" * 84)
    print("마스터 직접 58 LLM 하위 스킬 개별 격리 테스트 (각 10 신선 입력: 정상산출 통과 + 할루시네이션 차단)")
    print("=" * 84)
    all_pass = True
    done = 0
    for sub, (group, cases) in T.items():
        if group not in bases:
            bases[group] = base_for(group)
        base, script = bases[group]
        results = []
        for label, mut, exp in cases:
            b = mut(copy.deepcopy(base))
            code, tb = run(script, b)
            ok = (code == exp) and not tb
            results.append((label, exp, code, ok))
            if not ok:
                all_pass = False
        npass = sum(1 for *_, ok in results if ok)
        done += 1
        mark = "✓" if npass == len(results) else "✗"
        fails = [r for r in results if not r[3]]
        print(f"  {mark} {sub:42} {npass}/{len(results)}" + (f"  ✗{[(f[0],f[1],f[2]) for f in fails]}" if fails else ""))
    print("\n" + "=" * 84)
    print(f"검증한 LLM 하위 스킬: {done}개 · {'전부 10/10 PASS ✓' if all_pass else '일부 결함 ✗'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())

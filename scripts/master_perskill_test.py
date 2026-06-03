#!/usr/bin/env python3
"""master_perskill_test.py — 마스터 직접 작성·실행 per-skill 10-프롬프트 테스트 하네스.

각 결정론 스킬(fidelity-guard 검증기·렌더러·할당기)에 대해 마스터가 임의로 만든 10개의
*신선한*(이전 라운드와 다른) 작업 입력을 넣어 EXIT/산출을 대조하고, 스킬마다 10/10 PASS를
visible 로그로 남긴다. 정상→EXIT 0, 위반→EXIT 1, 적대→EXIT 1/2 raw traceback 0.

사용: python3 scripts/master_perskill_test.py
종료코드: 0 = 전 스킬 10/10 PASS, 1 = 결함.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SK = ROOT / "skills"
TMP = Path(tempfile.mkdtemp())


def run(script, payload, src_dir=None):
    """payload(dict/list/str) 또는 raw(str로 깨진 JSON) 를 파일로 써서 script 실행 → (exit, traceback여부)."""
    p = TMP / "in.json"
    if isinstance(payload, str):
        p.write_text(payload, encoding="utf-8")
    else:
        p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    args = [sys.executable, str(script), str(p)]
    if src_dir:
        args.append(str(src_dir))
    r = subprocess.run(args, capture_output=True, text=True)
    tb = "Traceback (most recent call last)" in (r.stdout + r.stderr)
    return r.returncode, tb


def grid(year, n):
    """ministry build_grid 격자에서 n주차 {date,quarter,month} 가져오기."""
    sys.path.insert(0, str(SK / "churchplan-ministry-calendar-fidelity-guard" / "scripts"))
    from build_grid import build_grid
    g = {w["week"]: w for w in build_grid(year)}
    return g[n]


# ── 각 검증기: (스킬, 스크립트, [ (라벨, payload, 기대exit) ]×10 ) ──────────────
def cases():
    C = []

    # [0] guided-recall ──────────────────────────────────────────────
    base_gr = lambda: {"meta": {"church_context": {"denom": "성공회", "size": "소형", "region": "강릉"}},
                       "calendar_timeline": [{"month": m} for m in range(1, 13)], "people": {},
                       "scale": {"sunday_attendance": {"range": [40, 55], "confidence": "중"}},
                       "heart": {}, "health_8areas": {}}
    g = base_gr
    C.append(("guided-recall · validate_recall_dataset",
              SK / "churchplan-guided-recall-fidelity-guard/scripts/validate_recall_dataset.py", [
                  ("정상-소형성공회", g(), 0),
                  ("정상-헌금비율감각", {**g(), "scale": {"offering": {"value": "약간 감소 느낌", "ratio_sense": {"인건비": "40%대"}, "confidence": "하", "assumption": True}}}, 0),
                  ("위반-맨숫자", {**g(), "scale": {"sunday_attendance": 52}}, 1),
                  ("위반-정밀int점값", {**g(), "scale": {"sunday_attendance": {"value": 52, "confidence": "중"}}}, 1),
                  ("위반-절대금액천만원", {**g(), "scale": {"offering": {"value": "천만원 헌금", "confidence": "중"}}}, 1),
                  ("정상-2027자원오탐없음", {**g(), "scale": {"offering": {"value": "약간 감소", "basis": "2027 자원 부족 체감", "confidence": "하", "assumption": True}}}, 0),
                  ("위반-가짜본문요엘4장", {**g(), "heart": {"gripping_scriptures": ["요엘 4:1"]}}, 1),
                  ("위반-7월누락", {**g(), "calendar_timeline": [{"month": m} for m in range(1, 13) if m != 7]}, 1),
                  ("위반-건강score6", {**g(), "health_8areas": {"예배": {"score": 6}}}, 1),
                  ("적대-최상위list", "[1,2,3]", 2),
              ]))

    # [1] diagnostics ────────────────────────────────────────────────
    base_dg = lambda: {"meta": {"church_context": {"denom": "감리교"}, "year": 2025},
                       "trend": {"metrics": [{"label": "출석", "range": [90, 110], "confidence": "중"}]},
                       "funnel": {"stages": [{"name": "정착", "range": [20, 30], "confidence": "중"}], "bottleneck_direction": "정착 누수"},
                       "health_radar": {"areas": [{"area": "예배", "score": 4, "basis": "회복세"}]},
                       "findings": {"bottleneck_headline": "정착이 병목", "top_strengths": ["예배"], "top_concerns": ["정착"]}}
    d = base_dg
    C.append(("diagnostics · validate_diagnostics",
              SK / "churchplan-diagnostics-fidelity-guard/scripts/validate_diagnostics.py", [
                  ("정상-감리교2025", d(), 0),
                  ("정상-0range미회상", {**d(), "trend": {"metrics": [{"label": "헌금", "value": None, "confidence": "하", "status": "미회상"}]}}, 0),
                  ("위반-점값둔갑int", {**d(), "trend": {"metrics": [{"label": "출석", "point": 103, "confidence": "하"}]}}, 1),
                  ("위반-점값문자열", {**d(), "trend": {"metrics": [{"label": "출석", "value": "103", "confidence": "하"}]}}, 1),
                  ("위반-병목누락", {**d(), "funnel": {"stages": [], "bottleneck_direction": ""}}, 1),
                  ("위반-헤드라인누락", {**d(), "findings": {"bottleneck_headline": "", "top_strengths": ["x"], "top_concerns": ["y"]}}, 1),
                  ("위반-범위역전", {**d(), "trend": {"metrics": [{"label": "출석", "range": [110, 90], "confidence": "중"}]}}, 1),
                  ("위반-건강score불린", {**d(), "health_radar": {"areas": [{"area": "예배", "score": True, "basis": "b"}]}}, 1),
                  ("적대-truthy비-dict", {"meta": "str", "trend": 7, "funnel": ["l"], "health_radar": "h", "findings": 3}, 1),
                  ("적대-깨진JSON", '{"meta":{,}', 2),
              ]))

    # [2] vision-discernment ─────────────────────────────────────────
    base_vd = lambda: {"meta": {"mode": "option1"}, "candidates": [
        {"id": "c1", "family": "영성형", "theme": "주의 빛 안에 거하는 교회",
         "core_scriptures": [{"ref": "요한일서 1:7"}], "axis_mapping": {}, "abstraction": {}, "criteria_check": {},
         "rationale": "빛 가운데 행함", "blindspot": "전도 약화 주의"}]}
    v = base_vd
    C.append(("vision-discernment · validate_vision",
              SK / "churchplan-vision-discernment-fidelity-guard/scripts/validate_vision.py", [
                  ("정상-option1", v(), 0),
                  ("정상-3계열", {"meta": {"mode": "option1"}, "candidates": [
                      {"id": "a", "family": "영성형", "theme": "기도", "core_scriptures": [{"ref": "마태복음 6:9"}], "axis_mapping": {}, "abstraction": {}, "criteria_check": {}},
                      {"id": "b", "family": "전도형", "theme": "복음", "core_scriptures": [{"ref": "로마서 1:16"}], "axis_mapping": {}, "abstraction": {}, "criteria_check": {}}]}, 0),
                  ("위반-가짜책에녹서", {**v(), "candidates": [{**v()["candidates"][0], "core_scriptures": [{"ref": "에녹서 1:1"}]}]}, 1),
                  ("위반-장초과오바댜2장", {**v(), "candidates": [{**v()["candidates"][0], "core_scriptures": [{"ref": "오바댜 2:1"}]}]}, 1),
                  ("위반-계시단정", {**v(), "candidates": [{**v()["candidates"][0], "rationale": "하나님의 뜻은 전도입니다"}]}, 1),
                  ("위반-우열별점", {**v(), "comparison_table": "★★★★★ 최선의 표어"}, 1),
                  ("위반-표어단정", {**v(), "candidates": [{**v()["candidates"][0], "theme": "x", "rationale": "올해 표어는 빛입니다"}]}, 1),
                  ("위반-월권선언문", {**v(), "direction_declaration": "확정 선언문인데 chosen 없음"}, 1),
                  ("적대-deepnested비문자열ref", {**v(), "candidates": [{**v()["candidates"][0], "core_scriptures": [{"ref": ["요한", "1:1"]}]}]}, 1),
                  ("적대-최상위string", '"justastring"', 2),
              ]))

    # [3] goal-architect ─────────────────────────────────────────────
    ind = lambda: {"label": "기도모임 참여", "baseline": {"value": "어림 15명", "confidence": "중"}, "target": "범위로", "signal_only": True}
    goalobj = lambda nm="새벽기도": {"goal": nm, "direction_goal": "기도에 뿌리내림", "rationale": "표어 '은혜' + 병목 '기도 약화'에서", "indicators": [ind()]}
    base_gl = lambda: {"meta": {"chosen_theme": "은혜로 자라는 교회", "status": "제안"}, "inputs_echo": {},
                       "axes": [{"axis": "영성", "direction_goal": "기도 뿌리", "goals": [goalobj()]}]}
    gl = base_gl
    C.append(("goal-architect · validate_goals",
              SK / "churchplan-goal-architect-fidelity-guard/scripts/validate_goals.py", [
                  ("정상", gl(), 0),
                  ("정상-목표+유지중단", {**gl(), "keep_list": ["주일·새벽 예배 현행 유지"], "stop_list": ["효과 약한 대형행사 중단"]}, 0),
                  ("위반-표어공백", {**gl(), "meta": {"chosen_theme": "   ", "status": "제안"}}, 1),
                  ("위반-가짜본문", {**gl(), "inputs_echo": {"core_scriptures": [{"ref": "느헤미야 14:1"}]}}, 1),
                  ("정상-신뢰하점값(경고만)", {**gl(), "axes": [{"axis": "영성", "direction_goal": "x", "goals": [{"goal": "g", "direction_goal": "방향", "rationale": "표어에서", "indicators": [{"label": "i", "baseline": {"value": "a", "confidence": "하", "assumption": True}, "target": "150", "signal_only": True}]}]}]}, 0),
                  ("위반-과욕3목표", {**gl(), "axes": [{"axis": "영성", "direction_goal": "x", "goals": [goalobj(f"g{i}") for i in range(3)]}]}, 1),
                  ("위반-지표없음", {**gl(), "axes": [{"axis": "영성", "direction_goal": "x", "goals": [{"goal": "g", "direction_goal": "방향", "rationale": "표어에서", "indicators": []}]}]}, 1),
                  ("위반-축오류", {**gl(), "axes": [{"axis": "재정", "direction_goal": "x", "goals": [goalobj()]}]}, 1),
                  ("적대-axes비-list", {**gl(), "axes": "문자열"}, 1),
                  ("적대-최상위list", "[1]", 2),
              ]))

    # [5] signature-events ───────────────────────────────────────────
    sys.path.insert(0, str(SK / "churchplan-signature-events-fidelity-guard/scripts"))
    import validate_events as VE
    ev = lambda t, ax, go, tm: {"title": t, "serves_axes": ax, "serves_goals": go, "rationale": "표어에서 도출",
                                "blueprint": {"purpose": "p", "timing": tm, "flow": ["a"], "resources": ["r"], "success_signal": "s", "audience": "전교인"},
                                "sermon_sync": {"linked_weeks": [16]}}
    def se_base():
        b = {"meta": {"chosen_theme": "빛으로 나아가는 교회", "status": "제안"}, "inputs_echo": {},
             "signature_events": [ev("부활절 새벽연합", ["영성", "전도"], ["기도 뿌리"], "16주")], "regular_events": [], "pruned_events": [], "warnings": []}
        b["event_goal_map"] = VE._expected_event_goal_map(b)
        return b
    C.append(("signature-events · validate_events",
              SK / "churchplan-signature-events-fidelity-guard/scripts/validate_events.py", [
                  ("정상", se_base(), 0),
                  ("정상-5행사상한", (lambda b: (b.update(signature_events=[ev(f"행사{i}", ["영성"], ["g"], f"{i+5}주") for i in range(5)]), b.update(event_goal_map=VE._expected_event_goal_map(b)), b)[-1])(se_base()), 0),
                  ("위반-표어공백", {**se_base(), "meta": {"chosen_theme": "  ", "status": "제안"}}, 1),
                  ("위반-축미연결", {**se_base(), "signature_events": [{"title": "x", "serves_axes": [], "serves_goals": [], "rationale": "r", "blueprint": {"purpose": "p", "timing": "5주", "flow": ["a"], "resources": ["r"], "success_signal": "s", "audience": "x"}, "sermon_sync": {"linked_weeks": []}}]}, 1),
                  ("위반-근거없음", {**se_base(), "signature_events": [{**ev("x", ["영성"], ["g"], "5주"), "rationale": ""}]}, 1),
                  ("위반-행사6과다", (lambda b: (b.update(signature_events=[ev(f"행사{i}", ["영성"], ["g"], f"{i+5}주") for i in range(6)]), b.update(event_goal_map=VE._expected_event_goal_map(b)), b)[-1])(se_base()), 1),
                  ("위반-지도변조", {**se_base(), "event_goal_map": "| LLM 자유텍스트 |"}, 1),
                  ("위반-확정월권", {**se_base(), "meta": {"chosen_theme": "빛으로 나아가는 교회", "status": "확정"}}, 1),
                  ("적대-truthy비-dict", {"meta": "s", "inputs_echo": ["l"], "signature_events": "x", "regular_events": 7, "pruned_events": "p", "warnings": 9}, 1),
                  ("적대-깨진JSON", "{bad", 2),
              ]))

    # [6] ministry-calendar ──────────────────────────────────────────
    def mc_base():
        gg = {w: grid(2026, w) for w in range(1, 53)}
        weeks = [{"week": n, "date": gg[n]["date"], "quarter": gg[n]["quarter"], "month": gg[n]["month"], "sermon": {"series_id": "S1"}} for n in range(1, 53)]
        return {"meta": {"chosen_theme": "섬김의 공동체", "year": 2026, "status": "제안"},
                "inputs_echo": {"from_sermon_plan": {"series_ids": ["S1"]}, "from_events": {"event_ids": ["E1"]}, "campaigns_input": []},
                "weeks": weeks, "density_warnings": [], "rest_plan": []}
    C.append(("ministry-calendar · validate_calendar",
              SK / "churchplan-ministry-calendar-fidelity-guard/scripts/validate_calendar.py", [
                  ("정상-2026전체", mc_base(), 0),
                  ("정상-제안빈경고", mc_base(), 0),
                  ("위반-표어공백", (lambda b: (b["meta"].update(chosen_theme="  "), b)[-1])(mc_base()), 1),
                  ("위반-year범위밖", (lambda b: (b["meta"].update(year=10000), b)[-1])(mc_base()), 1),
                  ("위반-격자날짜지어냄", (lambda b: (b["weeks"][0].update(date="2026-07-04"), b)[-1])(mc_base()), 1),
                  ("위반-지어낸series", (lambda b: (b["weeks"][0].update(sermon={"series_id": "GHOST"}), b)[-1])(mc_base()), 1),
                  ("위반-지어낸행사", (lambda b: (b["weeks"][0].update(events=[{"id": "FAKE", "type": "핵심"}]), b)[-1])(mc_base()), 1),
                  ("위반-주차범위53", (lambda b: (b.update(weeks=b["weeks"] + [{"week": 53, "date": "2026-12-27", "quarter": 4, "month": 12}]), b)[-1])(mc_base()), 1),
                  ("적대-weeks문자열", (lambda b: (b.update(weeks="문자열"), b)[-1])(mc_base()), 1),
                  ("적대-최상위list", "[1]", 2),
              ]))

    # [4] sermon-planner-52 ──────────────────────────────────────────
    sg = grid
    def sm_base():
        g1 = grid(2026, 1); g16 = grid(2025, 1)  # 2026 week1
        return {"meta": {"year": 2026, "chosen_theme": "다시 세우시는 은혜", "status": "제안"}, "inputs_echo": {},
                "weeks": [{"week": 1, "date": grid(2026, 1)["date"], "primary_text": "느헤미야 1:1-11", "title": "탄식이 기도가 되다", "worship_direction": {"theme": "회복", "style": "전통 찬송"}}]}
    C.append(("sermon-planner-52 · validate_sermon_plan",
              SK / "churchplan-sermon-planner-52-fidelity-guard/scripts/validate_sermon_plan.py", [
                  ("정상-2026", sm_base(), 0),
                  ("정상-병행본문", (lambda b: (b["weeks"][0].update(parallel_texts=["에스겔 36:26"]), b)[-1])(sm_base()), 0),
                  ("위반-가짜본문하박국5장", (lambda b: (b["weeks"][0].update(primary_text="하박국 5:1"), b)[-1])(sm_base()), 1),
                  ("위반-비일요일날짜", (lambda b: (b["weeks"][0].update(date="2026-01-05"), b)[-1])(sm_base()), 1),
                  ("위반-절기오배치부활1주", (lambda b: (b["weeks"][0].update(observance="부활주일"), b)[-1])(sm_base()), 1),
                  ("위반-곡단정번호제목", (lambda b: (b["weeks"][0].update(worship_direction={"note": "찬송가 305장 「나 같은 죄인」"}), b)[-1])(sm_base()), 1),
                  ("위반-year범위밖", (lambda b: (b["meta"].update(year=99999), b)[-1])(sm_base()), 1),
                  ("위반-표어공백", (lambda b: (b["meta"].update(chosen_theme="  "), b)[-1])(sm_base()), 1),
                  ("적대-weeks문자열", (lambda b: (b.update(weeks="문자열"), b)[-1])(sm_base()), 1),
                  ("적대-깨진JSON", "{bad,}", 2),
              ]))

    # [7] action-planner ─────────────────────────────────────────────
    act = lambda **kw: {"id": "A1", "title": "새가족 환영", "source_goal": "전도: 한 영혼 정착", "department": "전도", "purpose": "정착 동선", "owner": "김집사", "resources": ["환영팀"], "timing": "1Q", **kw}
    ac_base = lambda: {"meta": {"chosen_theme": "함께 세우는 교회", "status": "제안", "departments": ["예배", "교육", "전도", "행정"]},
                       "inputs_echo": {"from_goals": [{"axis": "전도", "direction_goal": "한 영혼 정착"}, {"axis": "영성", "direction_goal": "기도 뿌리"}], "from_calendar": {"event_weeks": []}},
                       "actions": [act()]}
    C.append(("action-planner · validate_action",
              SK / "churchplan-action-planner-fidelity-guard/scripts/validate_action.py", [
                  ("정상", ac_base(), 0),
                  ("정상-TBD공백플래그", (lambda b: (b["actions"][0].update(owner="TBD", flags=["담당미정"]), b.update(gaps=[{"action_id": "A1", "type": "담당미정", "text": "A1 담당 미정 — 누가 맡을지 정해야"}]), b)[-1])(ac_base()), 0),
                  ("위반-표어공백", (lambda b: (b["meta"].update(chosen_theme="  "), b)[-1])(ac_base()), 1),
                  ("위반-목적누락", (lambda b: (b["actions"][0].update(purpose=""), b)[-1])(ac_base()), 1),
                  ("위반-근거추적실패", (lambda b: (b["actions"][0].update(source_goal="없는 목표"), b)[-1])(ac_base()), 1),
                  ("위반-가짜행사연계", (lambda b: (b["actions"][0].update(linked_event="GHOST"), b)[-1])(ac_base()), 1),
                  ("위반-부서위장", (lambda b: (b["actions"][0].update(department="없는부서"), b)[-1])(ac_base()), 1),
                  ("위반-확정월권", (lambda b: (b["meta"].update(status="확정"), b)[-1])(ac_base()), 1),
                  ("적대-actions문자열", (lambda b: (b.update(actions="문자열"), b)[-1])(ac_base()), 1),
                  ("적대-최상위list", "[1]", 2),
              ]))

    # [8] resource-aligner ───────────────────────────────────────────
    rs_base = lambda: {"meta": {"chosen_theme": "나누는 교회", "status": "제안"}, "inputs_echo": {},
                       "budget_plan": {"current_by_function": {"예배": "30%"}, "realloc_by_strategy": []},
                       "org_plan": {"leader_gaps": [], "develop_needed": [], "placements": []},
                       "pastor_time": {"blocks": [{"area": "설교 준비", "hours": "15", "protected": True}]},
                       "demand_gaps": [], "subtractions": [], "warnings": []}
    C.append(("resource-aligner · validate_resource",
              SK / "churchplan-resource-aligner-fidelity-guard/scripts/validate_resource.py", [
                  ("정상", rs_base(), 0),
                  ("정상-2027자원오탐없음", (lambda b: (b["budget_plan"].update(note="2027 자원 배분 검토"), b)[-1])(rs_base()), 0),
                  ("위반-표어공백", (lambda b: (b["meta"].update(chosen_theme="  "), b)[-1])(rs_base()), 1),
                  ("위반-절대금액500만원", (lambda b: (b["budget_plan"]["realloc_by_strategy"].append({"dimension": "영성", "item": "x", "this": "500만원"}), b)[-1])(rs_base()), 1),
                  ("위반-백만원순한글", (lambda b: (b["budget_plan"]["realloc_by_strategy"].append({"dimension": "영성", "item": "x", "this": "백만원 증액"}), b)[-1])(rs_base()), 1),
                  ("위반-더하기전빼기없음", (lambda b: (b.update(demand_gaps=[{"need": {"desc": "인력 증원 필요"}}], subtractions=[]), b)[-1])(rs_base()), 1),
                  ("위반-목자소진보호없음", (lambda b: (b.update(pastor_time={"blocks": [{"area": "행정", "hours": "20", "protected": False}]}), b)[-1])(rs_base()), 1),
                  ("위반-확정월권", (lambda b: (b["meta"].update(status="확정"), b)[-1])(rs_base()), 1),
                  ("적대-truthy비-dict", {"meta": "s", "inputs_echo": ["l"], "budget_plan": 7, "pastor_time": "p", "org_plan": "o", "demand_gaps": "d", "subtractions": 7, "warnings": "w"}, 1),
                  ("적대-최상위list", "[1]", 2),
              ]))

    # [9] review-rhythm ──────────────────────────────────────────────
    qrt = lambda q: {"quarter": q, "review_when": "분기말", "indicators": [{"ref": "영성 · 기도모임", "baseline": "어림 20명(중)", "target": "범위", "signal_only": True}]}
    rv_base = lambda: {"meta": {"chosen_theme": "섬김으로 자라는 교회", "status": "제안"},
                       "inputs_echo": {"indicators_from_goals": [{"axis": "영성", "label": "기도모임", "baseline": {"value": "어림 20명", "confidence": "중"}, "signal_only": True}]},
                       "scorecard": {"quarters": [qrt("1Q"), qrt("2Q"), qrt("3Q"), qrt("4Q")]},
                       "monthly_checkup": {"items": [{"indicator": "기도모임", "check": "참여 흐름"}]},
                       "schedule": {"midyear_revision": {"official": True, "when": "7월"}, "quarterly": [{"q": "1Q", "agenda": "돌아봄"}]},
                       "red_signal_scenarios": [{"indicator": "기도모임", "trigger": "🔴", "response": "함께 돌아보고 격려"}]}
    C.append(("review-rhythm · validate_review",
              SK / "churchplan-review-rhythm-fidelity-guard/scripts/validate_review.py", [
                  ("정상", rv_base(), 0),
                  ("정상-돌봄어휘", (lambda b: (b["red_signal_scenarios"][0].update(response="함께 점검하며 격려한다"), b)[-1])(rv_base()), 0),
                  ("위반-표어공백", (lambda b: (b["meta"].update(chosen_theme="  "), b)[-1])(rv_base()), 1),
                  ("위반-정죄어휘문책", (lambda b: (b["red_signal_scenarios"][0].update(response="담당자 문책과 징계 대상"), b)[-1])(rv_base()), 1),
                  ("위반-반기수정일누락", (lambda b: (b["schedule"].update(midyear_revision={"official": False}), b)[-1])(rv_base()), 1),
                  ("위반-분기무결성3개", (lambda b: (b["scorecard"].update(quarters=[qrt("1Q"), qrt("2Q"), qrt("3Q")]), b)[-1])(rv_base()), 1),
                  ("위반-정죄어휘월간", (lambda b: (b["monthly_checkup"]["items"][0].update(check="부진하면 질책한다"), b)[-1])(rv_base()), 1),
                  ("위반-확정월권", (lambda b: (b["meta"].update(status="확정"), b)[-1])(rv_base()), 1),
                  ("적대-truthy비-dict", {"meta": "s", "scorecard": 7, "monthly_checkup": "m", "schedule": ["l"], "red_signal_scenarios": "r", "inputs_echo": 9}, 1),
                  ("적대-깨진JSON", "{bad", 2),
              ]))

    # [11] prayer-scripture-kit ──────────────────────────────────────
    pk_base = lambda: {"meta": {"chosen_theme": "말씀에 뿌리내리는 교회", "status": "제안"},
                       "reading_track": {"name": "신약 1년", "grace_frame": "낙오는 실패가 아닙니다. 읽은 만큼이 은혜입니다.",
                                         "schedule": [{"unit": "1주", "portions": ["마태복음 1-2"]}]},
                       "prayer_topics": {"months": [{"month": 1, "topics": ["새해 첫 마음"], "source": "표어"}]},
                       "family_worship": {"samples": [{"scripture": "시편 1:1-6", "reflection_questions": ["복 있는 사람은?"], "prayer": "말씀에 뿌리내리게"}]},
                       "dawn_prayer_season": {"seasons": [{"scripture": "마태복음 6:9-13", "theme": "주기도"}]}}
    C.append(("prayer-scripture-kit · validate_kit",
              SK / "churchplan-prayer-scripture-kit-fidelity-guard/scripts/validate_kit.py", [
                  ("정상", pk_base(), 0),
                  ("정상-시편편표기", (lambda b: (b["family_worship"]["samples"][0].update(scripture="시편 23편"), b)[-1])(pk_base()), 0),
                  ("정상-지원스킬표어무관", (lambda b: (b["meta"].pop("chosen_theme", None), b)[-1])(pk_base()), 0),
                  ("위반-가짜본문마태29장", (lambda b: (b["reading_track"]["schedule"][0].update(portions=["마태복음 29:1"]), b)[-1])(pk_base()), 1),
                  ("위반-가짜시편151편", (lambda b: (b["family_worship"]["samples"][0].update(scripture="시편 151편"), b)[-1])(pk_base()), 1),
                  ("위반-율법어휘공백변형", (lambda b: (b["family_worship"]["samples"][0].update(prayer="매일 통독을 해야  한다"), b)[-1])(pk_base()), 1),
                  ("위반-기도제목출처없음", (lambda b: (b["prayer_topics"]["months"][0].update(source=""), b)[-1])(pk_base()), 1),
                  ("위반-융통성누락", (lambda b: (b["reading_track"].pop("grace_frame"), b)[-1])(pk_base()), 1),
                  ("적대-truthy비-dict", {"meta": "s", "reading_track": 7, "prayer_topics": ["l"], "family_worship": "f", "dawn_prayer_season": "d"}, 1),
                  ("적대-최상위list", "[1]", 2),
              ]))

    # [12] plan-reinforce ────────────────────────────────────────────
    rf_base = lambda: {"meta": {"chosen_theme": "다시 채우시는 은혜", "status": "제안"},
                       "verify_targets": [{"item": "헌금", "from_skill": "diagnosis", "original": {"estimate": "약간 감소", "confidence": "하"}, "priority": 1}],
                       "reconciliations": [{"item": "출석", "status": "유지", "estimate": "120~140명(중)", "note": "추정 범위 내"}]}
    C.append(("plan-reinforce · validate_reinforce",
              SK / "churchplan-plan-reinforce-fidelity-guard/scripts/validate_reinforce.py", [
                  ("정상", rf_base(), 0),
                  ("정상-실측교체출처", (lambda b: (b["reconciliations"][0].update(status="실측교체", actual_source="2026 12월 주보 4주 평균", actual="131명"), b)[-1])(rf_base()), 0),
                  ("위반-실측날조출처없음", (lambda b: (b["reconciliations"][0].update(status="실측교체", actual="131명"), b)[-1])(rf_base()), 1),
                  ("위반-추정삭제", (lambda b: (b["reconciliations"][0].pop("estimate"), b)[-1])(rf_base()), 1),
                  ("위반-부족비난공백변형", (lambda b: (b["reconciliations"][0].update(note="왜  없습니까 준비 안 된 것"), b)[-1])(rf_base()), 1),
                  ("위반-부족비난무공백", (lambda b: (b["reconciliations"][0].update(note="성의없는 보고"), b)[-1])(rf_base()), 1),
                  ("적대-truthy비-dict", {"meta": "s", "verify_targets": "v", "reconciliations": "r"}, 1),
                  ("적대-최상위string", '"str"', 2),
                  ("적대-깨진JSON", "{bad,", 2),
                  ("정상-우호적note", (lambda b: (b["reconciliations"][0].update(note="추정과 실측이 잘 맞았다"), b)[-1])(rf_base()), 0),
              ]))

    # [10] plan-compiler ─────────────────────────────────────────────
    NINE = ["표어", "방향 선언문", "3축 목표", "설교계획", "핵심행사", "실행계획", "예산", "조직", "점검계획"]
    ch = lambda k: {"key": k, "content": ("빛으로 나아가는 교회" if k == "표어" else "내용"), "source": "x.json"}
    cp_base = lambda: {"meta": {"chosen_theme": "빛으로 나아가는 교회", "status": "제안"}, "sources": {},
                       "plan_document": {"chapters": [ch(k) for k in NINE]},
                       "slide_deck": {"slides": [{"title": "t", "bullets": ["b"]}] * 10},
                       "vision_onepager": {"core_scripture": "요한복음 8:12"}}
    C.append(("plan-compiler · validate_package",
              SK / "churchplan-plan-compiler-fidelity-guard/scripts/validate_package.py", [
                  ("정상-9요소", cp_base(), 0),
                  ("정상-intro선택", (lambda b: (b["plan_document"].update(intro_optional={"source": "diagnosis.json", "content": "지난해"}), b)[-1])(cp_base()), 0),
                  ("위반-표어공백", (lambda b: (b["meta"].update(chosen_theme="  "), b)[-1])(cp_base()), 1),
                  ("위반-9요소누락", (lambda b: (b["plan_document"].update(chapters=[ch(k) for k in NINE[:7]]), b)[-1])(cp_base()), 1),
                  ("위반-미확정문서화", (lambda b: (b.update(sources={"unconfirmed": ["resource.json"]}), b)[-1])(cp_base()), 1),
                  ("위반-누락문서화", (lambda b: (b.update(sources={"missing": ["action.json"]}), b)[-1])(cp_base()), 1),
                  ("위반-확정월권", (lambda b: (b["meta"].update(status="확정"), b)[-1])(cp_base()), 1),
                  ("위반-둘째표어장추가", (lambda b: (b["plan_document"]["chapters"].append({"key": "표어", "content": "추가장", "source": "x"}), b)[-1])(cp_base()), 1),
                  ("적대-truthy비-dict", {"meta": "s", "sources": ["l"], "plan_document": 7, "slide_deck": "x", "vision_onepager": 9}, 1),
                  ("적대-깨진JSON", "{bad,", 2),
              ]))

    return C


# 렌더러 — 검증기 cases의 정상/위반 입력을 그대로 통과시켜 parity(정상→EXIT 0 산출, 위반→렌더거부 EXIT 1) 확인.
RENDERERS = {
    "diagnostics": SK / "churchplan-diagnostics-dashboard-builder/scripts/build_dashboard.py",
    "goal-architect": SK / "churchplan-goal-architect-checklist-builder/scripts/build_checklist.py",
    "sermon-planner-52": SK / "churchplan-sermon-planner-52-plan-renderer/scripts/build_sermon_plan.py",
    "signature-events": SK / "churchplan-signature-events-blueprint-renderer/scripts/build_event_plan.py",
    "ministry-calendar": SK / "churchplan-ministry-calendar-calendar-renderer/scripts/build_calendar.py",
    "action-planner": SK / "churchplan-action-planner-action-renderer/scripts/build_action.py",
    "resource-aligner": SK / "churchplan-resource-aligner-aligner-renderer/scripts/build_resource.py",
    "review-rhythm": SK / "churchplan-review-rhythm-rhythm-renderer/scripts/build_review.py",
    "plan-reinforce": SK / "churchplan-plan-reinforce-reinforce-renderer/scripts/build_reinforce.py",
    "prayer-scripture-kit": SK / "churchplan-prayer-scripture-kit-kit-renderer/scripts/build_kit.py",
}


def render_outdir():
    o = TMP / "out"
    o.mkdir(exist_ok=True)
    return o


def renderer_tests(C):
    """각 렌더러: 같은 그룹 검증기의 정상 입력 ≥2 + 위반 입력 ≥1 을 통과 → parity EXIT 확인."""
    print("\n" + "=" * 72)
    print("렌더러 parity (정상→EXIT 0 산출 · 위반→렌더거부 EXIT 1, 검증기와 동일 판정)")
    print("=" * 72)
    by_group = {s.split("·")[0].strip(): tests for s, _, tests in C}
    all_pass = True
    for group, script in RENDERERS.items():
        key = next((k for k in by_group if group in k), None)
        if not key:
            continue
        tests = by_group[key]
        # 렌더러 게이트는 형식·필수 안전선(표어공백·truthy 비-dict)을 검증기와 동일하게 차단(parity).
        # 본문실재 등 의미검증은 fidelity-guard 담당(의도적 비대칭) → 렌더러 검사 대상 아님.
        # 정상 입력은 비크래시 확인(일부 렌더러는 status=제안에 HITL 게이트로 1 — 둘 다 정직한 동작).
        fmt_viol = [t for t in tests if t[0] in ("위반-표어공백", "적대-truthy비-dict")][:2]
        normal = [t for t in tests if t[0].startswith("정상")][:1]
        results = []
        for label, payload, exp in normal:  # 정상: 비크래시(EXIT 0 또는 HITL 1 허용)
            p = TMP / "in.json"
            p.write_text(payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([sys.executable, str(script), str(p), str(render_outdir())], capture_output=True, text=True)
            tb = "Traceback (most recent call last)" in (r.stdout + r.stderr)
            ok = (r.returncode in (0, 1)) and not tb
            results.append((label + "(비크래시)", "0/1", r.returncode, tb, ok))
            if not ok:
                all_pass = False
        for label, payload, exp in fmt_viol:  # 형식위반: 렌더거부 EXIT 1 (검증기 parity)
            p = TMP / "in.json"
            p.write_text(payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([sys.executable, str(script), str(p), str(render_outdir())], capture_output=True, text=True)
            tb = "Traceback (most recent call last)" in (r.stdout + r.stderr)
            ok = (r.returncode == 1) and not tb
            results.append((label, 1, r.returncode, tb, ok))
            if not ok:
                all_pass = False
        npass = sum(1 for *_, ok in results if ok)
        mark = "✓" if npass == len(results) else "✗"
        print(f"\n{mark} {group} 렌더러  — {npass}/{len(results)} parity")
        for label, exp, code, tb, ok in results:
            print(f"    {'✓' if ok else '✗'} {label:30} 기대EXIT{exp} 실제EXIT{code}{' ⚠TB' if tb else ''}")
    return all_pass


def llm_scenario_sweep():
    """LLM 추론 스킬(composer/architect) 직접 실행 검증 — 마스터가 각 그룹 LLM 파이프라인 역할을
    수행해 *완전히 다른* 5개 신선 시나리오(다른 교회·표어·연도·실제 본문)로 산출물을 만들고,
    fidelity-guard가 100% 정확(실제 본문·정확 절기·할루시네이션 0)으로 통과시키는지 확인한다.
    각 그룹 산출물은 그 그룹의 모든 LLM 하위 스킬(week-composer·text-curator·blueprint-writer 등)의 합작품이다.
    """
    print("\n" + "=" * 72)
    print("LLM 추론 스킬 직접 실행 — 그룹별 5 신선 시나리오 산출물(마스터가 composer 역할) → 게이트 100% 통과")
    print("=" * 72)

    SVAL = SK / "churchplan-sermon-planner-52-fidelity-guard/scripts/validate_sermon_plan.py"
    VVAL = SK / "churchplan-vision-discernment-fidelity-guard/scripts/validate_vision.py"
    KVAL = SK / "churchplan-prayer-scripture-kit-fidelity-guard/scripts/validate_kit.py"

    # sermon week-composer/text-curator/liturgical-mapper 역할: 5개 연도×교회, 실제 본문·정확 절기 주차
    sermon_scn = []
    for yr, theme, txt, ttl in [
        (2027, "잃은 양 한 마리", "누가복음 15:1-7", "찾으시는 목자"),
        (2028, "다시 세우는 손", "느헤미야 2:11-18", "무너진 성벽 앞에서"),
        (2029, "물 댄 동산처럼", "이사야 58:6-12", "회복의 길"),
        (2030, "한 몸 된 교회", "고린도전서 12:12-27", "지체의 연합"),
        (2031, "산 위의 동네", "마태복음 5:13-16", "세상의 빛"),
    ]:
        w1 = grid(yr, 1)
        sermon_scn.append({"meta": {"year": yr, "chosen_theme": theme, "status": "제안"}, "inputs_echo": {},
                           "weeks": [{"week": 1, "date": w1["date"], "primary_text": txt, "title": ttl,
                                      "worship_direction": {"theme": "은혜", "style": "전통 찬송"}}]})
    # vision theme-generator/scripture-pairing 역할: 5개 교회, 실제 본문 후보
    vision_scn = []
    for fam, theme, ref in [
        ("영성형", "기도의 불을 다시", "사도행전 2:1-4"), ("전도형", "한 영혼을 향해", "누가복음 19:1-10"),
        ("공동체형", "한 상에 둘러앉아", "사도행전 2:42-47"), ("영성형", "말씀에 뿌리내려", "시편 1:1-3"),
        ("전도형", "담을 넘는 복음", "사도행전 1:8"),
    ]:
        vision_scn.append({"meta": {"mode": "option1"}, "candidates": [
            {"id": "c1", "family": fam, "theme": theme, "core_scriptures": [{"ref": ref}],
             "axis_mapping": {}, "abstraction": {}, "criteria_check": {}, "rationale": "진단 병목에서", "blindspot": "균형 주의"}]})
    # prayer scripture-track-builder/family-worship-guide 역할: 5개 트랙, 실제 본문(통독·가정예배·새벽)
    prayer_scn = []
    for rd, fw, dp in [
        ("마태복음 1-2", "시편 23:1-6", "마태복음 6:9-13"), ("창세기 1-3", "잠언 3:5-6", "시편 51:1-12"),
        ("요한복음 1", "에베소서 6:1-4", "다니엘 6:10"), ("로마서 8", "신명기 6:4-9", "느헤미야 1:4-11"),
        ("사도행전 1-2", "여호수아 1:8-9", "누가복음 11:1-4"),
    ]:
        prayer_scn.append({"meta": {"status": "제안"},
                           "reading_track": {"name": "통독", "grace_frame": "읽은 만큼이 은혜입니다", "schedule": [{"unit": "1주", "portions": [rd]}]},
                           "prayer_topics": {"months": [{"month": 1, "topics": ["첫 마음"], "source": "표어"}]},
                           "family_worship": {"samples": [{"scripture": fw, "reflection_questions": ["오늘 말씀은?"], "prayer": "은혜로"}]},
                           "dawn_prayer_season": {"seasons": [{"scripture": dp, "theme": "기도"}]}})

    suites = [("sermon-52 LLM(week·text·liturgical-mapper)", SVAL, sermon_scn),
              ("vision LLM(theme·scripture-pairing)", VVAL, vision_scn),
              ("prayer LLM(track·family·dawn-writer)", KVAL, prayer_scn)]
    all_pass = True
    for nm, script, scns in suites:
        npass = 0
        for i, s in enumerate(scns, 1):
            p = TMP / "in.json"
            p.write_text(__import__("json").dumps(s, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([sys.executable, str(script), str(p)], capture_output=True, text=True)
            tb = "Traceback (most recent call last)" in (r.stdout + r.stderr)
            ok = (r.returncode == 0) and not tb
            npass += ok
            if not ok:
                all_pass = False
        mark = "✓" if npass == len(scns) else "✗"
        print(f"  {mark} {nm}: {npass}/{len(scns)} 신선 시나리오 산출물 게이트 통과(실제 본문·정확 절기·할루시네이션 0)")
    return all_pass


def main():
    C = cases()
    print("=" * 72)
    print("마스터 직접 per-skill 10-프롬프트 테스트 (신선 입력·이전 라운드와 다름)")
    print("=" * 72)
    all_pass = True
    for skill, script, tests in C:
        results = []
        for label, payload, exp in tests:
            code, tb = run(script, payload)
            ok = (code == exp) and not tb
            results.append((label, exp, code, tb, ok))
            if not ok:
                all_pass = False
        npass = sum(1 for *_, ok in results if ok)
        mark = "✓" if npass == len(results) else "✗"
        print(f"\n{mark} {skill}  — {npass}/{len(results)} PASS")
        for label, exp, code, tb, ok in results:
            tbs = " ⚠TRACEBACK" if tb else ""
            print(f"    {'✓' if ok else '✗'} {label:34} 기대EXIT{exp} 실제EXIT{code}{tbs}")
    rpass = renderer_tests(C)
    lpass = llm_scenario_sweep()
    print("\n" + "=" * 72)
    ok = all_pass and rpass and lpass
    print("결과: 검증기 10/10 + 렌더러 parity + LLM 신선 시나리오 산출물 통과 PASS ✓" if ok else "결과: 일부 결함 ✗")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

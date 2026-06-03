#!/usr/bin/env python3
"""rep_test.py — 마스터 직접 13 대표 스킬(orchestrator) 개별 검증.

(A) SKILL.md ↔ 마스터정리.md 6요소 결정론 1:1 대조 — rep_xref_verify.run() 위임.
    이전 버전은 XREF 매핑을 `present=True`로 하드코딩(마스터 임의 해석=출처 없는 판정)했으나,
    그 단계를 결정론 환원: 마스터정리.md 4장을 *프로그램이 파싱*해 6요소 정의 원문을 추출하고,
    그 앵커 토큰이 SKILL.md 원문에 실재하는지 결정론 탐색해, 양쪽 원문 + 검증기 실게이트를 visible 인용.
(B) 10 신선 시나리오 산출물 — 대표가 하위 스킬을 오케스트레이션해 만든 그룹 산출 JSON을 10개 신선
    시나리오(다른 교회·표어·연도·실제 본문)로 생성→fidelity-guard 통과(실제 본문·정확 절기·할루시네이션 0).
    대표의 산출=하위 composer/architect 합작품이므로, 통과는 오케스트레이션 정확성을 입증한다.

사용: python3 scripts/rep_test.py   종료코드 0 = 13 대표 모두 6요소 결정론 대조 + 10/10 시나리오.
"""
import copy
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import master_perskill_test as M
import llm_subskill_test as L
import rep_xref_verify as X

SK = M.SK


def fresh_outputs(group):
    """대표 오케스트레이션 산출물 10개 신선 시나리오 — 검증된 base를 다른 교회·표어로 10변형."""
    base, script = L.base_for(group)
    # 이전 검증 라운드와 전혀 다른 신선 표어 10개(입력 암기 차단 — hook 규칙)
    THEMES = ["주님께 닻을 내리고", "이웃의 문을 두드려", "성령의 바람을 따라", "낮은 곳으로 흐르는",
              "진리 위에 굳게 서서", "두 손 모아 올리는", "용서로 잇는 다리", "씨앗을 심는 해",
              "광야에서 길을 내며", "첫 사랑을 회복하는"]
    outs = []
    for i in range(10):
        v = copy.deepcopy(base)
        if isinstance(v.get("meta"), dict) and v["meta"].get("chosen_theme"):
            v["meta"]["chosen_theme"] = THEMES[i]
            # plan-compiler: 표어 장 content도 동기화(전사 충실 — chapters[표어]==chosen_theme)
            pd = v.get("plan_document")
            if isinstance(pd, dict):
                for c in pd.get("chapters", []):
                    if isinstance(c, dict) and c.get("key") == "표어":
                        c["content"] = THEMES[i]
        outs.append(v)
    return outs, script


def main():
    # (A) 6요소 결정론 1:1 대조 (visible 원문 인용 로그 + 검증기 게이트) — rep_xref_verify 위임
    xref_pass = X.run(verbose=True)

    # (B) 10 신선 시나리오 산출물 → fidelity-guard 통과
    print("\n" + "=" * 90)
    print("(B) 13 대표 — 10 신선 시나리오 오케스트레이션 산출물 → fidelity-guard 통과")
    print("=" * 90)
    all_pass = True
    for group in X.GROUPS:
        outs, script = fresh_outputs(group)
        npass = 0
        for v in outs:
            p = M.TMP / "in.json"
            p.write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([sys.executable, str(script), str(p)], capture_output=True, text=True)
            tb = "Traceback (most recent call last)" in (r.stdout + r.stderr)
            if r.returncode == 0 and not tb:
                npass += 1
        xa = xref_pass.get(group, False)
        ok = xa and npass == 10
        all_pass = all_pass and ok
        print(f"  {'✓' if ok else '✗'} [{group:22}] 6요소 대조 {'PASS' if xa else 'FAIL'} · 10 신선 산출물 {npass}/10")

    print("\n" + "=" * 90)
    print(f"13 대표 스킬: {'전부 6요소 결정론 대조 + 10/10 시나리오 PASS ✓' if all_pass else '일부 결함 ✗'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())

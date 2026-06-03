#!/usr/bin/env python3
"""church-plan 패키지 전-파일 무결성 검증 (결정론·자기완결).

전 파일을 훑어 잠복 결함을 단일 pass/fail로 드러낸다. 각 검사는 '검사 건수'를 함께
출력해 공허한 통과를 차단한다. CI·세션 회귀 가드로 사용.

  C1 모든 .py 구문 컴파일
  C2 SKILL.md 프론트매터 (--- 구분·name=디렉토리·대표 3-Layer·하위 disable-model-invocation)
  C3 SKILL.md 교차참조 — `…scripts/X.py`·`references/Y.md` 경로 실재
  C4 검증기 import 자산(bible_validator·easter_calculator) 동일폴더 사본 실재
  C5 공유자산 드리프트 (사본 바이트 동일)
  C6 위생 — junk(__pycache__·*.pyc·.DS_Store)가 git 추적되거나 ignore 누락이면 결함
  C7 적대 실행 — 모든 validate_*/build_* 등을 poison·최상위 비-dict로 돌려 raw traceback 0
  C8 마스터문서 정합 — 13 대표 스킬 디렉토리 실재

사용:  python3 scripts/verify_integrity.py
종료코드: 0 = 전 파일 통과, 1 = 결함, 2 = 환경 오류.
"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
if not SKILLS.is_dir():
    print(f"[오류] skills/ 디렉토리 없음: {SKILLS}")
    sys.exit(2)

fails = []
counts = {}

MASTERS = {
    "churchplan-action-planner", "churchplan-diagnostics", "churchplan-goal-architect",
    "churchplan-guided-recall", "churchplan-ministry-calendar", "churchplan-plan-compiler",
    "churchplan-plan-reinforce", "churchplan-prayer-scripture-kit", "churchplan-resource-aligner",
    "churchplan-review-rhythm", "churchplan-sermon-planner-52", "churchplan-signature-events",
    "churchplan-vision-discernment",
}


def group_master(name_dir):
    for mst in MASTERS:
        if name_dir == mst or name_dir.startswith(mst + "-"):
            return mst
    return None


# ── C1 컴파일 (skills/ + shared/ + scripts/) ──
pys = sorted(SKILLS.rglob("*.py"))
all_pys = pys + sorted((ROOT / "shared").glob("*.py")) + sorted((ROOT / "scripts").glob("*.py"))
for f in all_pys:
    r = subprocess.run([sys.executable, "-c",
                        f"import py_compile;py_compile.compile({str(f)!r},doraise=True)"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        fails.append(("C1-compile", str(f.relative_to(ROOT)), (r.stderr.strip().splitlines() or ["?"])[-1]))
counts["C1 컴파일 .py"] = len(all_pys)
# 공유 Module 자가검증 (schema_guard)
sg = ROOT / "shared" / "schema_guard.py"
if sg.exists():
    r = subprocess.run([sys.executable, str(sg)], capture_output=True, text=True)
    counts["C1 schema_guard 자가검증"] = "통과" if r.returncode == 0 else "실패"
    if r.returncode != 0:
        fails.append(("C1-selftest", "shared/schema_guard.py", (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr) else "?"))

# ── C2 프론트매터 + C3 교차참조 ──
skill_mds = sorted(SKILLS.rglob("SKILL.md"))
REF_PAT = re.compile(r"`([^`]*?(?:scripts/[\w./-]+\.py|references/[\w./가-힣-]+\.md))`")
xref_checked = 0
for f in skill_mds:
    d = f.parent
    name_dir = d.name
    text = f.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        fails.append(("C2-frontmatter", name_dir, "첫 줄 '---' 아님")); continue
    fm = []
    for ln in lines[1:]:
        if ln.strip() == "---":
            break
        fm.append(ln)
    fm_text = "\n".join(fm)
    m = re.search(r"^name:\s*(\S+)", fm_text, re.M)
    name = m.group(1) if m else None
    if name != name_dir:
        fails.append(("C2-name", name_dir, f"name='{name}'"))
    is_master = name_dir in MASTERS
    has_dmi = bool(re.search(r"^disable-model-invocation:\s*true", fm_text, re.M))
    if is_master:
        for layer in ("## TLDR", "## Triggers", "## Detailed Methodology"):
            if layer not in text:
                fails.append(("C2-3layer", name_dir, f"'{layer}' 없음"))
        if has_dmi:
            fails.append(("C2-dmi", name_dir, "대표인데 disable-model-invocation 있음"))
    elif not has_dmi:
        fails.append(("C2-dmi", name_dir, "하위인데 disable-model-invocation 없음"))
    for ref in set(REF_PAT.findall(text)):
        rc = re.sub(r"^<[^>]*>/", "", ref.strip().lstrip("./"))
        mref = re.search(r"((?:scripts|references)/[\w./가-힣-]+\.(?:py|md))$", rc)
        if not mref:
            continue
        rel = mref.group(1)
        xref_checked += 1
        if (d / rel).exists():
            continue
        mst = group_master(name_dir)
        if mst and (SKILLS / mst / rel).exists():
            continue
        fails.append(("C3-xref", name_dir, f"참조 '{rel}' 실재 안 함"))
counts["C2 프론트매터 SKILL.md"] = len(skill_mds)
counts["C3 교차참조 검사"] = xref_checked

# ── C4 import 자산 ──
import_checked = 0
for f in pys:
    text = f.read_text(encoding="utf-8")
    for asset in ("bible_validator", "easter_calculator"):
        if re.search(rf"from {asset} import|import {asset}\b", text):
            import_checked += 1
            if not (f.parent / f"{asset}.py").exists():
                fails.append(("C4-import", str(f.relative_to(ROOT)), f"{asset} import하나 사본 없음"))
counts["C4 import 검사"] = import_checked

# ── C5 드리프트 (shared/ canonical 대조 — sync_shared_assets가 권위, ADR-0001) ──
sync = ROOT / "scripts" / "sync_shared_assets.py"
if sync.exists():
    r = subprocess.run([sys.executable, str(sync), "--check"], capture_output=True, text=True)
    counts["C5 공유자산 sync --check"] = "통과" if r.returncode == 0 else "실패"
    if r.returncode != 0:
        for ln in (r.stdout + r.stderr).splitlines():
            if "✗" in ln or "드리프트" in ln or "미관리" in ln:
                fails.append(("C5-drift", "shared", ln.strip().lstrip("✗ ")))
else:
    # 폴백: 사본 상호 바이트 동일만 검사
    for asset in ("bible_validator.py", "easter_calculator.py"):
        hs = {hashlib.md5(p.read_bytes()).hexdigest() for p in SKILLS.rglob(asset)}
        counts[f"C5 {asset} 사본"] = len(list(SKILLS.rglob(asset)))
        if len(hs) > 1:
            fails.append(("C5-drift", asset, f"해시 {len(hs)}종"))

# ── C6 위생 (git 추적/ignore 기준) ──
def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
in_git = git("rev-parse", "--is-inside-work-tree").returncode == 0
junk_tracked_n = ignore_missing_n = 0
if in_git:
    tracked = git("ls-files").stdout.splitlines()
    for t in tracked:
        if "__pycache__" in t or t.endswith(".pyc") or t.endswith(".DS_Store"):
            fails.append(("C6-tracked", t, "junk이 git 추적됨")); junk_tracked_n += 1
    junk_files = [p for p in SKILLS.rglob("*")
                  if p.name == "__pycache__" or p.suffix == ".pyc" or p.name == ".DS_Store"]
    for p in junk_files[:5]:
        if git("check-ignore", str(p)).returncode != 0:
            fails.append(("C6-ignore", str(p.relative_to(ROOT)), "junk인데 gitignore 누락")); ignore_missing_n += 1
counts["C6 junk 추적/ignore"] = f"git={in_git} · 추적 {junk_tracked_n} · ignore누락 {ignore_missing_n}"

# ── C7 적대 실행 (poison 입력 내부 생성, 자기완결) ──
POISON = {
    "meta": "오염문자열", "inputs_echo": ["리스트오염"], "weeks": "str", "series": 7,
    "narrative_check": ["l"], "load_warnings": "x", "trend": "t", "funnel": 7,
    "health_radar": "h", "findings": ["f"], "scorecard": 7, "monthly_checkup": "m",
    "schedule": "s", "red_signal_scenarios": 7, "budget_plan": "b", "pastor_time": "p",
    "org_plan": "o", "demand_gaps": "d", "subtractions": 7, "warnings": "w",
    "plan_document": "d", "sources": "s", "slide_deck": 7, "vision_onepager": ["v"],
    "reading_track": "r", "prayer_topics": 7, "family_worship": "f", "dawn_prayer_season": ["d"],
    "candidates": "c", "comparison_table": 7, "core_scriptures": "cs", "reconciliations": "rc",
    "actions": "a", "gaps": 7, "axes": "ax", "signature_events": "se", "regular_events": 7,
    "events": "e", "liturgical_calendar": "lc", "department_table": "dt", "reconciliation": "x",
}
adv_runs = 0
with tempfile.TemporaryDirectory() as td:
    tdp = Path(td)
    (tdp / "poison.json").write_text(json.dumps(POISON, ensure_ascii=False), encoding="utf-8")
    (tdp / "list.json").write_text('["not","a","dict"]', encoding="utf-8")
    (tdp / "str.json").write_text('"justastring"', encoding="utf-8")
    inputs = [tdp / "poison.json", tdp / "list.json", tdp / "str.json"]
    exec_prefixes = ("validate_", "build_", "flag_", "allocate_", "collect_", "classify_", "compute_")
    exec_scripts = [f for f in pys if f.name.startswith(exec_prefixes)]
    for f in exec_scripts:
        for inp in inputs:
            adv_runs += 1
            r = subprocess.run([sys.executable, str(f), str(inp)], capture_output=True, text=True)
            if "Traceback (most recent call last)" in (r.stderr + r.stdout):
                fails.append(("C7-traceback", str(f.relative_to(ROOT)), f"적대입력 {inp.name}에 raw traceback"))
counts["C7 적대 실행"] = adv_runs

# ── C8 마스터문서 정합 ──
master_doc = ROOT / "resources" / "00_스킬패키지_마스터정리.md"
if master_doc.exists():
    counts["C8 대표 스킬"] = len(MASTERS)
    for mst in MASTERS:
        if not (SKILLS / mst / "SKILL.md").exists():
            fails.append(("C8-master", mst, "대표 스킬 SKILL.md 없음"))
else:
    fails.append(("C8-doc", "resources/00_스킬패키지_마스터정리.md", "마스터 정리 문서 없음"))

# ── 위생: 검증으로 생성된 __pycache__ 정리 ──
for pc in SKILLS.rglob("__pycache__"):
    if pc.is_dir():
        for child in pc.iterdir():
            child.unlink(missing_ok=True)
        pc.rmdir()

# ── 보고 ──
print("church-plan 전-파일 무결성 검증")
print("=" * 50)
for k, v in counts.items():
    print(f"  {k}: {v}")
if fails:
    print(f"\n결함 {len(fails)}건:")
    for chk, loc, det in fails:
        print(f"  ✗ [{chk}] {loc}: {det}")
    print("\n결과: 실패 — 위 결함을 보완하라.")
    sys.exit(1)
print("\n결과: 통과 ✓ — C1~C8 전 검사 결함 0 (전 파일 무결).")
sys.exit(0)

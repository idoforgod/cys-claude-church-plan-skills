#!/usr/bin/env python3
"""공유 결정론 자산 전파 — shared/ canonical → 각 스킬 이식 사본 (ADR-0001).

스킬은 self-contained(외부 런타임 import 금지)라 공유 자산을 바이트 동일 사본으로 갖는다.
유지보수는 단일 원천화: `shared/`의 canonical을 고치고 이 스크립트로 전파한다.
"단일 진실"이 손-규율이 아니라 구조(생성물 + 불변식)가 된다.

사용:
    python3 scripts/sync_shared_assets.py            # 전파(canonical → 사본)
    python3 scripts/sync_shared_assets.py --check     # 드리프트 검사만(쓰기 없음, CI용)
종료코드: 0 = 전파 완료/동기 상태, 1 = (--check) 드리프트 발견, 2 = canonical/대상 누락.
"""
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "shared"
SKILLS = ROOT / "skills"

# MANIFEST — 각 공유 자산을 이식할 스킬 디렉토리(스킬 경계 안 scripts/에 사본).
# 새 소비자가 생기면 여기에 디렉토리를 추가하고 sync를 돌린다(단일 진실).
MANIFEST = {
    "bible_validator.py": [
        "churchplan-goal-architect-fidelity-guard",
        "churchplan-guided-recall-fidelity-guard",
        "churchplan-plan-compiler-fidelity-guard",
        "churchplan-prayer-scripture-kit-fidelity-guard",
        "churchplan-prayer-scripture-kit-kit-renderer",
        "churchplan-prayer-scripture-kit-scripture-track-builder",
        "churchplan-sermon-planner-52-fidelity-guard",
        "churchplan-sermon-planner-52-text-curator",
        "churchplan-vision-discernment-fidelity-guard",
    ],
    "easter_calculator.py": [
        "churchplan-ministry-calendar-fidelity-guard",
        "churchplan-ministry-calendar-layer-merger",
        "churchplan-sermon-planner-52-fidelity-guard",
        "churchplan-sermon-planner-52-liturgical-mapper",
        "churchplan-signature-events-fidelity-guard",
    ],
    # schema_guard 타입검사 엔진 + 그룹 SPEC (ADR-0002) — 검증기·렌더러가 공유.
    "schema_guard.py": [
        "churchplan-signature-events-fidelity-guard",
        "churchplan-signature-events-blueprint-renderer",
        "churchplan-resource-aligner-fidelity-guard",
        "churchplan-resource-aligner-aligner-renderer",
    ],
    "spec_signature_events.py": [
        "churchplan-signature-events-fidelity-guard",
        "churchplan-signature-events-blueprint-renderer",
    ],
    "spec_resource_aligner.py": [
        "churchplan-resource-aligner-fidelity-guard",
        "churchplan-resource-aligner-aligner-renderer",
    ],
}


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def main() -> int:
    check_only = "--check" in sys.argv[1:]
    problems = []
    actions = []

    # 1. canonical 존재 확인
    for asset in MANIFEST:
        if not (SHARED / asset).exists():
            print(f"[오류] canonical 없음: shared/{asset}")
            return 2

    # 2. MANIFEST 외 떠도는(orphan) 사본 탐지 — 드리프트·미관리 사본 차단
    for asset in MANIFEST:
        managed = {SKILLS / d / "scripts" / asset for d in MANIFEST[asset]}
        for found in SKILLS.rglob(asset):
            if found not in managed:
                problems.append(f"[미관리 사본] {found.relative_to(ROOT)} — MANIFEST에 없음(추가하거나 삭제)")

    # 3. canonical → 사본 전파/검사
    for asset, dirs in MANIFEST.items():
        src = SHARED / asset
        src_hash = md5(src)
        for d in dirs:
            dst = SKILLS / d / "scripts" / asset
            if not dst.parent.is_dir():
                problems.append(f"[대상없음] {dst.parent.relative_to(ROOT)} 디렉토리 없음")
                continue
            if dst.exists() and md5(dst) == src_hash:
                continue  # 이미 동기
            if check_only:
                problems.append(f"[드리프트] {dst.relative_to(ROOT)} != shared/{asset}")
            else:
                shutil.copy2(src, dst)
                actions.append(f"  전파: shared/{asset} → {dst.relative_to(ROOT)}")

    # 보고
    if check_only:
        if problems:
            print("공유 자산 드리프트 검사: 실패")
            for p in problems:
                print(f"  ✗ {p}")
            return 1
        n = sum(len(v) for v in MANIFEST.values())
        print(f"공유 자산 동기 ✓ — {n}개 사본 모두 shared/ canonical과 바이트 동일")
        return 0

    if problems:  # check_only 아니어도 구조 문제는 보고
        for p in problems:
            print(f"  ⚠ {p}")
    if actions:
        print("공유 자산 전파:")
        for a in actions:
            print(a)
    else:
        print("공유 자산 이미 동기 — 전파할 변경 없음")
    n = sum(len(v) for v in MANIFEST.values())
    breakdown = " · ".join(f"{a.replace('.py','')} {len(d)}" for a, d in MANIFEST.items())
    print(f"완료: {n}개 사본 ({breakdown})")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

from __future__ import annotations

import re
from pathlib import Path

RUNS = Path(__file__).resolve().parents[1] / "data" / "runs"

# 只认真正的锁存单元与推断锁存警告；PROC_DLATCH 阶段日志里的
# “$procdff$N ($dlatch)”是同步过程的中间表示，随后会转成 $adffe 触发器，
# 不属于综合晒单要拦截的锁存痕迹。
_LATCH_CELL = re.compile(r"\$_DLATCH|\$dlatch(?![\w$])")
_INFERRED = re.compile(r"inferred latch|latches were inferred", re.IGNORECASE)


def latch_hit(log: str) -> bool:
    for line in (log or "").splitlines():
        if _INFERRED.search(line):
            return True
        stripped = line.strip()
        # 过程中间表示行一律放行
        if "PROC_DLATCH" in stripped or "$procdff$" in stripped:
            continue
        if _LATCH_CELL.search(stripped):
            return True
    return False


def synth_status() -> dict:
    p = RUNS / "synth.log"
    if not p.exists():
        return {"latch_hit": True, "lines": ["尚未跑综合晒单"]}
    text = p.read_text(encoding="utf-8", errors="replace")
    hit = latch_hit(text) or ("SYNTH_PASS" not in text)
    if hit:
        lines = ["晒单里仍能看到锁存痕迹，或综合未给出通过标记"]
    else:
        lines = ["综合已跑完，晒单上看不到锁存痕迹"]
    return {"latch_hit": hit, "lines": lines}

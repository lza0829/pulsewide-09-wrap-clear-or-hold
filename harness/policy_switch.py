"""回绕待生效去留口径的唯一权威源。

策略文本放在 policies/wrap_policy.conf，RTL 侧通过生成的
rtl_gen/wrap_policy_defs.vh 读取同一个口径；harness 各页也从这里取值，
保证周期刻度页的回绕标记、占空对照的下一圈开场高拍与终局并读全程同口径。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONF = ROOT / "policies" / "wrap_policy.conf"
GEN_DIR = ROOT / "data" / "rtl_gen"
GEN_VH = GEN_DIR / "wrap_policy_defs.vh"

WRAP_CLEAR = "wrap_clear"
WRAP_HOLD = "wrap_hold"
CHOICES = (WRAP_CLEAR, WRAP_HOLD)

POLICY_LABEL = {
    WRAP_CLEAR: "清掉待生效：下一圈沿用回绕前已生效档",
    WRAP_HOLD: "带进下一圈：下一圈开场按待生效档执行",
}


def current_policy() -> str:
    text = CONF.read_text(encoding="utf-8")
    for line in text.splitlines():
        token = line.strip()
        if token and not token.startswith("#"):
            if token not in CHOICES:
                raise ValueError(f"未知回绕口径: {token!r}，只允许 {CHOICES}")
            return token
    raise ValueError("wrap_policy.conf 里没有有效口径")


def sync_defs() -> Path:
    """把当前口径翻译成 Verilog 宏定义，供仿真与综合共同包含。"""
    policy = current_policy()
    GEN_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        "// 由 harness/policy_switch.py 依据 policies/wrap_policy.conf 生成，勿手改",
        "`ifndef WRAP_POLICY_DEFS_VH",
        "`define WRAP_POLICY_DEFS_VH",
        f"// 当前口径：{policy}（{POLICY_LABEL[policy]}）",
        "`ifdef WRAP_POLICY_CLEAR",
        "`undef WRAP_POLICY_CLEAR",
        "`endif",
        "`ifdef WRAP_POLICY_HOLD",
        "`undef WRAP_POLICY_HOLD",
        "`endif",
    ]
    if policy == WRAP_CLEAR:
        lines.append("`define WRAP_POLICY_CLEAR 1")
    else:
        lines.append("`define WRAP_POLICY_HOLD 1")
    lines += ["`endif", ""]
    GEN_VH.write_text("\n".join(lines), encoding="utf-8")
    return GEN_VH


def switch(policy: str) -> str:
    if policy not in CHOICES:
        raise ValueError(f"未知回绕口径: {policy!r}，只允许 {CHOICES}")
    header = CONF.read_text(encoding="utf-8").splitlines()
    kept = [ln for ln in header if ln.lstrip().startswith("#")]
    CONF.write_text("\n".join(kept + [policy, ""]), encoding="utf-8")
    sync_defs()
    return policy


if __name__ == "__main__":
    if len(sys.argv) >= 2:
        chosen = switch(sys.argv[1].strip())
        print(f"WRAP_POLICY={chosen} {POLICY_LABEL[chosen]}")
        print(f"defs -> {GEN_VH.relative_to(ROOT)}")
    else:
        sync_defs()
        print(f"WRAP_POLICY={current_policy()} defs -> {GEN_VH.relative_to(ROOT)}")

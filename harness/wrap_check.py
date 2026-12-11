"""回绕待生效去留的对拍层。

四处落点（回绕前两拍 / 回绕当拍 / 回绕之后 / 无待生效对照）的期望由
harness 自己的参考模型按当前口径推出，再与 testbench 跑出来的
WRAP_CASE 行逐点对拍；周期刻度页的回绕标记与占空对照的下一圈开场高拍
必须出自同一口径，任何一处脱节整页判红。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from harness import policy_switch
from harness.tool_env import tool_env

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
WRAP_LOG = RUNS / "wrap.log"

DUTY_OLD = 6
DUTY_NEW = 11

LANDINGS = (
    ("pre_wrap_two_tick", "待生效写在回绕前两拍"),
    ("at_wrap_tick", "待生效写在回绕当拍"),
    ("post_wrap_write", "回绕之后才写入"),
    ("plain_wrap", "无待生效常规回绕对照"),
    ("cold_start", "冷启动交付"),
)


def expected_open(policy: str, landing: str) -> int:
    """参考模型：给定口径与落点，下一圈开场高拍应当是几档。"""
    if landing in ("plain_wrap", "cold_start"):
        return DUTY_OLD
    if policy == policy_switch.WRAP_HOLD:
        return DUTY_NEW
    return DUTY_OLD


def reference_rows(policy: str) -> list[list[str]]:
    return [
        [name, label, str(expected_open(policy, name))]
        for name, label in LANDINGS
    ]


def parse_wrap_log() -> dict[str, dict[str, int]]:
    """从 wrap.log 提取每个落点的开场档与整圈高拍。"""
    out: dict[str, dict[str, int]] = {}
    if not WRAP_LOG.exists():
        return out
    for line in WRAP_LOG.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("WRAP_CASE "):
            continue
        kv = {}
        landing = ""
        for token in line.split():
            if "=" in token:
                k, v = token.split("=", 1)
                if k == "landing":
                    landing = v
                else:
                    try:
                        kv[k] = int(v)
                    except ValueError:
                        pass
        if landing:
            out[landing] = kv
    return out


def run_wrap() -> dict:
    policy_switch.sync_defs()
    proc = subprocess.run(
        ["sh", str(ROOT / "scripts" / "run_wrap.sh")],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=180,
        env=tool_env(),
    )
    log = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    ok_run = proc.returncode == 0 and "TB_PASS" in log
    return {"ok_run": ok_run, "log": log}


def wrap_view() -> dict:
    policy = policy_switch.current_policy()
    ran = run_wrap()
    got = parse_wrap_log()
    rows: list[list[str]] = []
    mismatches: list[str] = []
    for name, label in LANDINGS:
        expect = expected_open(policy, name)
        case = got.get(name)
        if case is None:
            rows.append([label, f"缺记录（应 {expect}）", "脱节"])
            mismatches.append(name)
            continue
        open_d = case.get("open_duty")
        highs = case.get("ring_highs")
        aligned = open_d == expect and highs == expect
        rows.append([
            label,
            f"开场档 {open_d} / 整圈高拍 {highs}",
            "同口径" if aligned else f"脱节（应 {expect}）",
        ])
        if not aligned:
            mismatches.append(name)

    # 周期刻度页回绕标记与占空对照开场高拍必须共用同一口径：
    # log 里的口径标记必须等于权威配置，且每个落点都与参考模型一致。
    log_text = WRAP_LOG.read_text(encoding="utf-8", errors="replace") if WRAP_LOG.exists() else ""
    tag_ok = f"WRAP_POLICY_TAG {policy}" in log_text
    ok = ran["ok_run"] and tag_ok and not mismatches

    summary = (
        f"回绕口径「{policy_switch.POLICY_LABEL[policy]}」四处落点已同口径对拍"
        if ok
        else "回绕标记与占空开场高拍脱节，或回绕夹具未过"
    )
    lines = [
        f"权威口径：{policy}（{policy_switch.POLICY_LABEL[policy]}）",
        f"波形口径标记：{'一致' if tag_ok else '脱节'}",
        "无待生效常规回绕维持旧档绿灯"
        if got.get("plain_wrap", {}).get("open_duty") == DUTY_OLD
        else "常规回绕对照异常",
        "冷启动交付无挂账，开场即默认已生效档"
        if got.get("cold_start", {}).get("open_duty") == DUTY_OLD
        else "冷启动交付异常",
    ]
    return {
        "title": "回绕待生效去留",
        "summary": summary,
        "lines": lines,
        "table": {
            "headers": ["落点", "波形实测", "口径对拍"],
            "rows": rows,
        },
        "ok": ok,
        "policy": policy,
    }


def cross_check_status() -> dict:
    """供周期刻度页与终局并读复用的同口径状态。

    ok 只在「同口径波形已跑且实测与参考模型脱节」时为 False；
    未跑或切换口径后的陈旧日志属于 stale，提示重跑而不判红。
    """
    policy = policy_switch.current_policy()
    log_text = WRAP_LOG.read_text(encoding="utf-8", errors="replace") if WRAP_LOG.exists() else ""
    if not log_text:
        return {
            "policy": policy,
            "label": policy_switch.POLICY_LABEL[policy],
            "tag_ok": False,
            "aligned": False,
            "stale": True,
            "ok": True,
        }
    tag_ok = f"WRAP_POLICY_TAG {policy}" in log_text
    if not tag_ok:
        # 日志是另一口径留下的陈旧结果，重跑即可
        return {
            "policy": policy,
            "label": policy_switch.POLICY_LABEL[policy],
            "tag_ok": False,
            "aligned": False,
            "stale": True,
            "ok": True,
        }
    got = parse_wrap_log()
    aligned = all(
        got.get(name, {}).get("open_duty") == expected_open(policy, name)
        and got.get(name, {}).get("ring_highs") == expected_open(policy, name)
        for name, _ in LANDINGS
    )
    return {
        "policy": policy,
        "label": policy_switch.POLICY_LABEL[policy],
        "tag_ok": True,
        "aligned": aligned,
        "stale": False,
        "ok": aligned,
    }

"""仿真/综合工具链探测：系统装了就用系统的，否则回退用户本地前缀。"""

from __future__ import annotations

import os
from pathlib import Path


def tool_env() -> dict[str, str]:
    env = dict(os.environ)
    local_root = Path.home() / ".local" / "opt" / "pulsewide" / "usr"
    local_bin = local_root / "bin"
    have = any(
        (Path(p) / "iverilog").exists()
        for p in os.environ.get("PATH", "").split(os.pathsep)
        if p
    )
    if not have and local_bin.exists():
        local_ivl = local_root / "x86_64-linux-gnu" / "ivl"
        local_lib = local_root / "lib" / "x86_64-linux-gnu"
        env["PATH"] = os.pathsep.join(
            [str(local_bin), str(local_ivl), env.get("PATH", "")]
        )
        env["LD_LIBRARY_PATH"] = os.pathsep.join(
            [str(local_lib), env.get("LD_LIBRARY_PATH", "")]
        )
    return env

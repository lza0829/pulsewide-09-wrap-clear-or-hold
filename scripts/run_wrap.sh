#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
python3 harness/policy_switch.py
RTL="rtl/period_counter.v rtl/duty_compare.v rtl/deadtime_insert.v rtl/edge_stamp.v rtl/mid_reload.v rtl/dual_channel.v rtl/fault_sticky.v rtl/batch_pack.v rtl/pwm_shaper.v rtl/pwm_top.v"
iverilog -g2012 -I rtl -I data/rtl_gen -o "$OUT/wrap.vvp" $RTL tb/tb_pwm_wrap.v
vvp "$OUT/wrap.vvp" | tee "$OUT/wrap.log"
grep -q "TB_PASS" "$OUT/wrap.log"

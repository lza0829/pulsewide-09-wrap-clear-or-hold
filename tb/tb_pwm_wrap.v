`timescale 1ns/1ps
// 回绕待生效去留：四个落点（回绕前两拍 / 回绕当拍 / 回绕之后 / 无待生效对照）
// 同一份样本在两种口径下，回绕前两拍与回绕当拍的下一圈开场高拍必须成对互换。
`include "pwm_params.vh"
`include "wrap_policy_defs.vh"
module tb_pwm_wrap;
    localparam [7:0] DUTY_OLD = 8'd6;   // 回绕前已生效档：每圈高拍 6
    localparam [7:0] DUTY_NEW = 8'd11;  // 待生效档：每圈高拍 11
    localparam [7:0] PER     = 8'd16;

    reg clk = 0;
    reg rst_n = 0;
    reg enable = 0;
    reg load_pulse = 0;
    reg [7:0] period_cfg = PER;
    reg [7:0] duty_cfg = DUTY_OLD;

    always #5 clk = ~clk;

    wire pwm_p, pwm_n, wrap_out, sticky, a_seen, b_seen, batch_reject;
    wire [7:0] count_out, rise_count;
    wire [3:0] accepted_id;

    pwm_top dut (
        .clk(clk), .rst_n(rst_n), .enable(enable),
        .load_pulse(load_pulse), .period_cfg(period_cfg), .duty_cfg(duty_cfg), .dead_cfg(4'd0),
        .fault_pulse(1'b0), .clear_fault(1'b0),
        .pwm_p(pwm_p), .pwm_n(pwm_n), .count_out(count_out), .wrap_out(wrap_out),
        .rise_count(rise_count), .sticky(sticky), .a_seen(a_seen), .b_seen(b_seen),
        .accepted_id(accepted_id), .batch_reject(batch_reject)
    );

    integer errors = 0;
    integer i;

    // 落在回绕沿之后的新一圈 count==0
    task wait_wrap;
        begin
            while (wrap_out !== 1'b1) @(posedge clk);
            @(posedge clk);
        end
    endtask

    task reset_dut;
        begin
            rst_n = 0; enable = 0; load_pulse = 0;
            duty_cfg = DUTY_OLD; period_cfg = PER;
            repeat (3) @(posedge clk);
            rst_n = 1;
            @(posedge clk);
            enable = 1;
            wait_wrap;  // 跑完一整圈，建立“已生效旧档”基线，落在新一圈 count==0
        end
    endtask

    // 在当前圈内 count 走到 target 的那一拍写一笔改册（单拍脉冲）
    task load_at_count(input [7:0] target, input [7:0] new_duty);
        begin
            duty_cfg = new_duty;
            while (count_out !== target) @(posedge clk);
            load_pulse = 1'b1;
            @(posedge clk);
            load_pulse = 1'b0;
        end
    endtask

    // 在回沿当拍写一笔改册（与 wrap 同一个时钟沿）
    task load_at_wrap(input [7:0] new_duty);
        begin
            duty_cfg = new_duty;
            while (wrap_out !== 1'b1) @(posedge clk);
            load_pulse = 1'b1;
            @(posedge clk);  // 回绕裁决沿
            load_pulse = 1'b0;
        end
    endtask

    // 从当前所在圈的开场起整圈累计 pwm_p 高拍，并读开场生效占空档
    task measure_ring_here(output [7:0] open_d, output integer highs);
        begin
            open_d = dut.u_mid.duty_live;
            highs = 0;
            for (i = 0; i < PER; i = i + 1) begin
                @(posedge clk);
                if (pwm_p) highs = highs + 1;
            end
        end
    endtask

    // 等下一次回绕后，从新一圈开场起整圈测量
    task measure_open_ring(output [7:0] open_d, output integer highs);
        begin
            wait_wrap;
            measure_ring_here(open_d, highs);
        end
    endtask

    task check_landing(input [255:0] tag, input [7:0] got_open,
                       input integer got_highs, input [7:0] want_open);
        begin
            $display("WRAP_CASE landing=%0s open_duty=%0d ring_highs=%0d expect_open=%0d",
                     tag, got_open, got_highs, want_open);
            if (got_open !== want_open || got_highs != want_open) begin
                $display("CASE_FAIL landing=%0s", tag);
                errors = errors + 1;
            end
        end
    endtask

    reg [7:0] open_d;
    integer   ring_highs;
    reg [7:0] want_pending;
    reg [7:0] want_plain;

    initial begin
`ifdef WRAP_POLICY_HOLD
        want_pending = DUTY_NEW;  // 挂账带进下一圈
        want_plain   = DUTY_OLD;  // 无挂账常规回绕维持旧档
`else
        want_pending = DUTY_OLD;  // 挂账被清掉，沿用旧档
        want_plain   = DUTY_OLD;
`endif

        // ---- 落点一：待生效写入发生在回绕前两拍（count==PER-2）----
        reset_dut;
        load_at_count(PER - 8'd2, DUTY_NEW);
        measure_open_ring(open_d, ring_highs);
        check_landing("pre_wrap_two_tick", open_d, ring_highs, want_pending);

        // ---- 落点二：待生效写入发生在回绕当拍 ----
        reset_dut;
        load_at_wrap(DUTY_NEW);
        measure_ring_here(open_d, ring_highs);
        check_landing("at_wrap_tick", open_d, ring_highs, want_pending);

        // ---- 落点三：回绕之后才写入（本圈开场不受影响，挂到再下一圈裁决）----
        reset_dut;
        load_at_count(8'd2, DUTY_NEW);
        measure_open_ring(open_d, ring_highs);
        check_landing("post_wrap_write", open_d, ring_highs, want_pending);

        // ---- 落点四：无待生效的常规回绕对照，两种口径都维持旧档绿灯 ----
        reset_dut;
        measure_open_ring(open_d, ring_highs);
        check_landing("plain_wrap", open_d, ring_highs, want_plain);

        // ---- 冷启动交付：复位后不允许挂着待生效，开场就是默认已生效档 ----
        rst_n = 0;
        enable = 0;
        load_pulse = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;
        @(posedge clk);
        enable = 1;
        if (dut.u_mid.pending !== 1'b0) begin
            $display("CASE_FAIL cold_start pending_stuck");
            errors = errors + 1;
        end
        measure_open_ring(open_d, ring_highs);
        $display("WRAP_CASE landing=cold_start open_duty=%0d ring_highs=%0d expect_open=%0d",
                 open_d, ring_highs, 8'd6);
        if (open_d !== 8'd6 || ring_highs != 6) begin
            $display("CASE_FAIL cold_start open");
            errors = errors + 1;
        end

        // 口径标记无条件打印：即使落点失败，日志也要带着当前口径，
        // 周期刻度页才能区分“实测脱节”与“陈旧未跑”
`ifdef WRAP_POLICY_HOLD
        $display("WRAP_POLICY_TAG wrap_hold");
`else
        $display("WRAP_POLICY_TAG wrap_clear");
`endif
        if (errors == 0) begin
            $display("TB_PASS wrap pending policy all four landings");
            $finish;
        end
        $display("TB_FAIL wrap pending policy errors=%0d", errors);
        $finish;
    end

    initial begin
        #20000;
        $display("TB_FAIL wrap timeout");
        $finish;
    end
endmodule

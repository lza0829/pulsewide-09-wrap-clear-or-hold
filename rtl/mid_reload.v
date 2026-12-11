// 中途改册钩：改册先记入待生效影子档，回绕时刻按口径决定去留
//   WRAP_POLICY_CLEAR（清掉待生效）：回绕时清空影子档，下一圈继续沿用已生效档；
//                                    回绕当拍写入的改册同属挂账记录，一并清掉
//   WRAP_POLICY_HOLD （带进下一圈）：回绕时把影子档转正，下一圈开场按待生效档执行；
//                                    回绕当拍写入的改册当场按待生效档转正
// 无待生效记录的常规回绕两种口径表现一致，已生效档原样保留。
// 每个寄存器在每条分支都显式赋值，综合不得出现推断锁存。
`include "wrap_policy_defs.vh"
module mid_reload (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       load_pulse,
    input  wire [7:0] period_in,
    input  wire [7:0] duty_in,
    input  wire       wrap,
    output reg  [7:0] period_live,
    output reg  [7:0] duty_live,
    output reg        pending,
    output reg  [7:0] period_pending,
    output reg  [7:0] duty_pending
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            period_live    <= 8'd16;
            duty_live      <= 8'd6;
            pending        <= 1'b0;
            period_pending <= 8'd16;
            duty_pending   <= 8'd6;
        end else if (wrap) begin
            // 回绕当拍：账上旧挂账与同拍写入都按同一口径裁决
            if (load_pulse) begin
`ifdef WRAP_POLICY_HOLD
                // 同拍写入的待生效档当场转正
                period_live <= period_in;
                duty_live   <= duty_in;
`else
                // 清掉口径：同拍写入也不得顶替已生效档
                period_live <= period_live;
                duty_live   <= duty_live;
`endif
                pending        <= 1'b0;
                period_pending <= period_in;
                duty_pending   <= duty_in;
            end else begin
`ifdef WRAP_POLICY_HOLD
                if (pending) begin
                    // 回绕前挂着的待生效档带进下一圈
                    period_live <= period_pending;
                    duty_live   <= duty_pending;
                end else begin
                    // 无待生效的常规回绕：已生效档原样保留
                    period_live <= period_live;
                    duty_live   <= duty_live;
                end
`else
                // 清掉口径：已生效档不动，挂账一律不进下一圈
                period_live <= period_live;
                duty_live   <= duty_live;
`endif
                pending        <= 1'b0;
                period_pending <= period_pending;
                duty_pending   <= duty_pending;
            end
        end else if (load_pulse) begin
            // 回绕前两拍、回绕之后写入：先挂账，等下一次回绕裁决
            period_live    <= period_live;
            duty_live      <= duty_live;
            pending        <= 1'b1;
            period_pending <= period_in;
            duty_pending   <= duty_in;
        end else begin
            // 无事件：全部保持
            period_live    <= period_live;
            duty_live      <= duty_live;
            pending        <= pending;
            period_pending <= period_pending;
            duty_pending   <= duty_pending;
        end
    end
endmodule

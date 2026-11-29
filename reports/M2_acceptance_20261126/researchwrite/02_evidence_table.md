# 主张与证据

| 主张 | 证据 | 强度 | 用途 | 风险/状态 |
| --- | --- | --- | --- | --- |
| R1局部外审接受 | reviews/M2_independent_review_claude.md及4份附件 | evidence-backed | 验收 | 不能覆盖R2后续 |
| W3原报告300/258/42 | claude_W3_verification与independent_recompute_report | evidence-backed | 验收 | 共享底层PnP/求解；本轮另重跑 |
| 历史302来自280+22 | R1/R2 XML和test_planning_failures.py | evidence-backed | 数量纠正 | Claude解释23-1不成立 |
| 当前327 | trusted/full_final.xml及25新增测试 | evidence-backed | 当前版本 | 本轮再跑后确认，无新外审 |
| R2/R3已开发修复 | 最新源、source_change.patch、故障/损坏与测试证据 | evidence-backed | 待办登记 | 标developer-validated，不能仍写未实现 |
| raw来源审计缺口 | make_pixel_data与verify_pixels/run_audit源码 | evidence-backed | 候选A | 不是已证实数据造假 |
| heldout明细缺口 | verify_pixels成功分支、run_audit.compute_metrics | evidence-backed | 候选A | 六指标已复算，逐帧保存明细未比较 |
| B不需从零建基准 | W4/W5正式2160行和新144行 | evidence-backed | 候选B | 应扩展粗初值协议，避免复制旧网格 |
| C需不确定度建模 | Yang作者摘要与当前评分源码 | plausible-inference | 候选C | 不据摘要写复现细节 |
| A应下一步优先 | 审计缺口/后续正式研究依赖 | plausible-inference | 推荐 | 有界完成，避免无限审计；同时保留外审门槛 |

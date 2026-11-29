# 证据表

路径相对项目根目录。

| 主张 | 来源 | 强度/状态 | 可用位置 | 风险 |
| --- | --- | --- | --- | --- |
| 当前可运行已观测量驱动的顺序策略 | src/handeye/active_sampling.py；W4开发报告 | evidence-backed | 设计基础 | 不是独立审查结论 |
| 初始化失败必须保留 | docs/PROJECT_SPEC.md；W4开发报告 | evidence-backed | 分母/失败处理 | 仅成功组混淆总体效果 |
| 余量48并未普遍改善 | reports/W5_development_report_20261123.md | evidence-backed | 动机 | 单一仿真分布 |
| 初值偏差可能改变误拒与误接收 | 本协议待检验假设 | hypothesis | 研究问题 | 不预设方向或单调性 |
| 零扰动应复现现有策略 | 同输入同算法的工程预期 | plausible-inference | 验收 | 需逐事件回归证明 |
| 粗初值下余量48一定更好 | 无证据 | unsupported | 禁止 | 不写成结论 |
| scene2不改变视觉难度 | reports/W5_development_report_20261123.md | evidence-backed | 范围 | 不作为场景稳健性证据 |

# 硬事实与约束

资料根目录：D:/Research/Robot-auto-calibration。以下均为本地项目证据，无新增外部文献主张。

- reports/W4_development_report_20261123.md：共同初始化8次、失败计入总尝试、预算12/20/30；初始化失败4/30，成功条件下误差不能概括全体。
- reports/W5_development_report_20261123.md：预测余量48未普遍改善；scene2是表示不变性检查。
- src/handeye/active_sampling.py：初始PARK估计由实际观测获得，未来候选评分使用X_hat/Y_hat；新有效观测会更新估计。
- docs/PROJECT_SPEC.md：Q_hat=inverse(G X_hat)Y_hat；真值只供生成与事后评价。内部米/弧度。
- reports/W6_review_request_20261123.md：W3—W5独立代码审查尚待执行。

本草案将“粗初值”限定为成功观测初始化后，人为扰动首次规划所用X_hat；Y_hat由同一批已观测G/Q和扰动X重新估计。它不是从真值生成外部标定先验，也不是持续系统误差。

禁止主张：保守余量一定有效、实机精度保证、已经完成独立审查、30重复具有预先证明的统计功效。未决：扰动影响能否持续到后续预算、初始化失败造成的选择性限制。

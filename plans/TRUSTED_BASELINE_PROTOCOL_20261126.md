# 开发验收基线协议 v1

2026-11-26。执行plans/NEXT_LONG_TASK.md，范围不变：R3、逐试次持久化、只读独立审计、数学/信息边界、有限挑战和兼容交付。无新标定算法、GUI、硬件或新30-repeat性能研究。

现场：HEAD 636a44407216a34a967b645d9ed2e1a08ffcf77d；保留原脏状态及两处计划删除。R1局部外审接受，R2及本轮新改动待独立审查。基础源码仍缺R3和逐试次提交；实际基线测试另存reports/TRUSTED_BASELINE_20261126/baseline.*。

## 冻结契约

- completed=已完整写出并flush的评价CSV行数，含预期拒收；未提交异常试次另存failed_trial.json，误差为空，不计completed。
- 成功估计先写、再提交CSV、后更新run_status。提交后状态失败用post_commit_error，不倒退completed、不重复写行。summary无在途trial时current_trial=null。
- 正常CSV、策略、评分、停止条件保持原样；新run用record_schema.json v1记录语义，旧无标记按legacy读取，未知版本拒绝。
- 完整审计与失败记录审计区分，后者eligible_for_performance_analysis=false。磁盘/断电跨文件事务及自动恢复不在范围内；残行显式拒绝，不修补原文件。
- 几何门槛max|GXQ-Y|<1e-12、有效非退化无噪声eR<1e-6rad、et<1e-6m保持；指标审计绝对容差1e-9（报告单位），rtol=1e-10；原重放器精度不放宽。

## 挑战集（运行前冻结）

故障26例：planning/acquisition/update/evaluate/estimate_write/csv_write × 首repeat首次适用调用/第二repeat首次适用调用 × RuntimeError/KeyboardInterrupt，另加summary入口两种异常。summary只有一个入口。控制数据保证相应位置存在；触发无效记invalid，不算通过。提交后状态更新及残行/未完成错误另作边界用例。

语义损坏至少16类：planned、success、trajectories、计数协同伪造、缺行、重复ID、错误method/budget、attempts_used、accepted、诊断计采集、缺估计、失败误差零、伪造失败、改估计、summary均值、summary SD、partial伪装complete；每副本单独刷新自身哈希，旧数据不改。另有不刷新哈希的字节损坏对照和完整legacy/含拒收/早停/新run合法对照。

## 正常小网格

2repeat × sigma0.1/0.3/0.5 × 四策略 × 三预算12/20/30 × PARK/TSAI=144行、24路径。三配置完整展开并保存；候选/噪声/选择/留出1510000+i/1520000+i/1530000+i/1540000+i。120候选、8初始化、20留出、63点0.025m网格、1280×960、fx=fy900、cx640/cy480、零畸变；实际/预测余量16，PnP及反馈阈值沿用当前配置。不同sigma同repeat的原始数组一致，共享噪声按ID缩放；不换种子。无噪声和退化另用性质测试。新小网格n=2只验链路，不推断显著性。跨进程重复单列，不增加repeat。

历史兼容：W4及四W5共2160行/360路径全部重放与审计；不更新旧哈希。独立审计不导入evaluate_path/active_summary/summarize/trial_metrics，另算计数、前缀、六指标统计、留出点RMSE。共享底层数值库，不宣称完全独立数学实现。

## 阶段与完成线

按长任务8阶段，阶段状态在reports/TRUSTED_BASELINE_20261126/stages.json；命令、退出码、红绿、挑战、raw和审计落盘。P0失败停止依赖结论；同一问题3次有依据修复仍受阻则保存并停止分支。完整302基线不作为未来固定测试数量要求。

标准完成要求全部阶段、有效挑战无未解释漏检/误拒、144行/24路径、跨进程、历史兼容、保护及学习/外审包齐全。只完成最小范围必须明确标准未完成。无外审时只交开发验收基线并保持pending。

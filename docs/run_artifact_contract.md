# 顺序标定运行记录与只读审计契约 v1

2026-11-26。`record_schema.json`为新运行的显式标记：name=active_trial_records，version=1。无标记的旧运行按legacy读取；未知版本拒绝。配置、正常CSV、候选选择与停止规则保持兼容，不迁移旧产物。

## 三种数量

- 实际尝试：调用observer的次数，含初始化、不可见和PnP拒收。
- 规划诊断：planning_failed/v1没有observation与attempt，不算一次采集。
- 评价行：一组repeat/strategy/budget/method对应一个trial_id。同一采集前缀可产生多方法/多预算评价行，不是独立重复。

planned由配置相乘；completed是已提交的完整CSV行数，含预期拒收；success/failed由完整评价行状态推导；trajectories是repeat×strategy。不能以CSV当前长度反推planned，不能只验证success+failed=completed。

## 提交边界

`evaluate_path`支持可选on_trial_start/on_stage/on_trial_result，默认调用仍返回原来的rows/estimates。runner在开始计算前记录准确trial_id/预算/方法，收到结果即按顺序：

1. 成功估计写入新pending文件，再替换为正式估计路径。
2. CSV完整行写出并flush，这一刻试次已提交。
3. 更新run_status，再清除在途试次。

未提交时出错：`failed_trial.json`记录异常类别、stage、准确键、committed=false及空误差；不计completed。已提交后出错：`post_commit_error.json`指向已在CSV的trial，committed=true，completed不回退，不再生成未提交记录。summary时无在途试次，current_trial/failed_trial为null。

run_status始终以failed记录意外异常，并保留traceback、已有CSV/估计和原异常传播。正常预期拒收仍为评价行status=error、误差为空。若CSV只写出残行，读者拒绝；runner保留损坏原件及persistence_errors，不截断或擅自恢复。

这些是受控异常边界，不是跨文件数据库事务。没有断电/磁盘满/进程硬杀的一般持久化保证，不自动续跑partial；孤立估计保留并由审计列出。

## 两种验证结论

`verify_active`只接受complete，重放全部采样/观测/更新/停止和评价，再检查配置推导的所有计数。

`audit_active`从停止后的配置/JSONL/CSV/NPZ/估计直接计算计数、前缀、成功与失败分母、六指标的均值/样本SD/线性分位数。另用齐次点和atan2旋转角交叉计算留出指标，不调用evaluate_path、active_summary、summarize或trial_metrics。它共享底层手眼求解器和NumPy，未独立复现PnP分支或候选排序；所以仍须完整轨迹重放。

- 完整且一致：result=PASS，eligible_for_performance_analysis=true。
- 未完成但保存记录一致：INCOMPLETE_RECORD_CONSISTENT，eligible_for_performance_analysis=false。
- 损坏、语义矛盾、未知schema：抛出异常，CLI非零退出，不生成PASS报告。

未完成记录一致不等于实验完成。运行中读文件可能遇到瞬时不一致，不提供实时一致快照。审计只读，报告必须写在输入实验目录之外的新路径。

## 容差、单位和使用

原重放容差与几何门槛不变；独立审计数值比较使用atol=1e-9、rtol=1e-10，分别作用于各指标的报告单位（mm、°或pixel）。审计中的max_metric_delta只是不同报告字段的最大数值差，不能作为物理精度指标；差异图按各自绝对容差归一化，仅作数值诊断。

```powershell
.\.venv\Scripts\python.exe scripts/verify_active.py --run experiments/已有运行 --report reports/全新重放.json
.\.venv\Scripts\python.exe scripts/audit_active.py --run experiments/已有运行 --report reports/全新审计.json
```

完整协议与实际证据分别见plans/TRUSTED_BASELINE_PROTOCOL_20261126.md和reports/TRUSTED_BASELINE_20261126/。

# 本科生学习笔记：从“算出了结果”到“结果可以相信”

本轮主题：可信顺序手眼标定仿真基线。先读[实际开发报告](../reports/TRUSTED_BASELINE_20261126/README.md)，再按本文理解代码；精确测试数量、失败日志、挑战和图表都在报告目录，不用重复生成旧实验。

## 1. 我们实际在解决什么

机器人末端装着相机，拍摄固定标定板。程序不断选择下一拍，获取观测，更新手眼关系，最后按预算评价。程序能给出一个数值，还需要回答：它属于哪个试次、用了多少次采集、失败有没有隐藏、出错前结果有没有保存，以及另一种计算能否核对它。

本轮修复了运行计数核验和评价中途持久化，新增只读审计、确定性故障/损坏挑战，并用小网格和旧正式数据检查兼容。没有替换手眼求解器、采样评分或反馈停止阈值。

## 2. 手眼坐标链

T_A_B把B坐标变到A，内部米/弧度。G_i=T_B_G,i是末端到基座，X=T_G_C是相机到末端，Q_i=T_C_T,i是板到相机，Y=T_B_T是固定板到基座。

```text
G_i X Q_i = Y
Q_i = inverse(G_i X) Y
A_ij = inverse(G_j) G_i
B_ij = Q_j inverse(Q_i)
A_ij X = X B_ij
```

从板上一点出发，按Q、X、G走到基座，应与直接经过Y相同。OpenCV接口接收绝对G和Q，输出X；真实X不能作为求解输入。验证器可在事后用仿真真值检查误差，选择器不能偷看它。

有效非退化无噪声关卡要求旋转误差<1e-6rad、平移<1e-6m；后者为0.001mm。理想闭环矩阵最大元素残差<1e-12。退化姿态预计会拒收，不能强迫所有输入都求解成功。

## 3. 为什么几个计数不能互相凑和

假设2个repeat、4策略、3预算、2方法，planned=48评价行，trajectories=8。一次路径实际可能早停在11次；这不改变计划评价行数，大预算会评价早停时实际已有的数据。

原验证器检查了completed和failed，却漏查planned/success/trajectories。即使虚构数字内部加法成立，也不能据此相信它。新实现从配置和重放数据分别推导，逐项比较。

## 4. 为什么第二项评价出错会影响第一项

旧evaluate_path算完一整批才返回，runner随后统一保存。第二个方法出错时，第一方法的结果仍在函数局部内存中，从未进入CSV。重跑不能证明当时它已经落盘。

现在通过回调按试次通知：开始时记录键，成功估计先写文件，然后提交CSV行，最后更新状态。关键代码位于active_experiments.py的commit_trial：

```python
if estimate is not None:
    stage = 'estimate_write'
    run_records.write_estimate(output, row['trial_id'], estimate)
stage = 'csv_write'
run_records.append_trial(output, row)
rows = run_records.read_trials(output)
stage = 'status_update'
run_records.write_running_status(output, status)
```

CSV完整行flush后已提交。如果状态写出失败，不能把它说成“未完成计算”，更不能重复写一行。异常处理会重新读取已落盘的行，用post_commit_error关联该试次。尚未提交的评价错误另记failed_trial。summary本来没有在途trial，只记录运行级错误。

这类似实验记录本：结果先记入正式页，再更新目录索引。索引更新失败，不代表已经写好的实验页消失。文件系统并没有因此获得数据库级事务，半行写出、硬杀或磁盘损坏仍需拒绝并保留证据。

## 5. 哈希、重放和独立审计各负责什么

- 哈希：文件是否与当前清单一致；清单一并改动后，不能证明记录仍符合计算。
- 重放：根据保存数据重走PnP、采样与求解链，验证路径与结果。
- 独立审计：不用原来的评价/汇总函数，另算前缀、分母和关键误差，减少两边共享同一Bug的机会。

独立留出点误差不是PnP残差。对每帧和每点，另算G_h X_hat Q_h p与Yp的三维距离，所有平方距离平均后开方，再转mm。旋转误差另报°，不能混加。audit中的数值差异用于交叉计算诊断，不表示实际机器人准确度。

## 6. 怎样读本轮结果

26故障案例涵盖六种多次调用阶段的首次/后续位置与两类异常，另加summary两例。最终每例在独立子进程触发，保存真实退出码、异常记录、已提交行数及审计。19个损坏案例用副本，刷新副本清单后仍应被语义检查拒绝；字节哈希案例单独保留。合法控制必须通过，不能只看“能拒绝”。

小网格为2repeat×3sigma×4策略×3预算×2方法=144评价行、24路径。三个sigma共用同repeat原始数组/噪声表，避免比较不同题目。n=2只说明开发链可以运行，不能凭均值宣布某策略显著获胜。故障案例、帧、角点、前缀及重放也不增加独立科研repeat。

第一次单进程挑战留作调试记录，其中退出通道由捕获异常归一化表示；最终交付的challenges_final才逐例保存操作系统子进程returncode。真实拒收行的空误差挑战也单独隔离，避免和伪造失败状态混成一个错误。

## 7. 文件地图与复现

| 文件 | 学习重点 |
| --- | --- |
| src/handeye/active_verification.py | 配置、重放与计数的独立来源 |
| src/handeye/active_experiments.py | 评价回调、开始上下文、异常和提交顺序 |
| src/handeye/run_records.py | CSV完整行、估计先写及重复提交保护 |
| src/handeye/run_audit.py | 独立齐次点运算、统计与不完整记录分类 |
| scripts/run_validation_suite.py | 故障子进程、合法控制与副本损坏 |
| docs/run_artifact_contract.md | legacy/v1与审计范围 |

项目根目录PowerShell，使用新名称：

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe -W error -m pytest tests/test_active_persistence.py tests/test_run_audit.py -q -p no:cacheprovider --basetemp=.venv/my_trusted_tests
.\.venv\Scripts\python.exe scripts/run_active.py --config configs/trusted_baseline_sigma0.3.json --output experiments/my_trusted_smoke
.\.venv\Scripts\python.exe scripts/verify_active.py --run experiments/my_trusted_smoke --report reports/my_trusted_replay.json
.\.venv\Scripts\python.exe scripts/audit_active.py --run experiments/my_trusted_smoke --report reports/my_trusted_audit.json
```

所有输出目录和报告须不存在。不要删除旧结果以复用路径。失败运行审计即使记录一致也eligible_for_performance_analysis=false，不能并入完整性能统计。

## 8. 八道自测题

1. 为什么success+failed=completed成立仍可能有错误？
2. 8次采集后规划异常，9行日志是否表示9次采集？
3. CSV行已flush，run_status更新失败，completed应该计它吗？
4. summary异常的failed_trial为什么应为null？
5. 为什么成功估计要先写，再提交引用它的CSV行？
6. 什么是“成功条件下误差”，为什么还要同时报告失败率？
7. 单轴姿态彼此旋转距离很大，能保证手眼可辨识吗？
8. 26个故障都通过，能否断言所有未知错误都可检出？

答案：加法可由一起伪造的数字满足，须对照计划；不能，失败决策未调用observer；应计且记录提交后错误；没有在途试次，不能借最后一个trial；避免悬空成功引用；误差只对成功者定义，会选择性排除困难样本；不能，仍可能只有一条轴；不能，只支持已覆盖的具名错误模型。

## 9. 10分钟演示

0—2分钟画G/X/Q/Y坐标链；2—4分钟打开一次故障run_status、CSV及failed_trial；4—6分钟对照提交后状态错误的post_commit_error；6—8分钟展示故障/损坏矩阵与合法控制；8—10分钟运行新名称的小示例，解释审计PASS与真实精度、n=2和独立repeat的区别。

GUI、真实图像、轴线覆盖新算法、原因关联补采、粗初值正式实验和实机控制仍未交付；本轮开发验收不替代Claude后续独立代码审查。

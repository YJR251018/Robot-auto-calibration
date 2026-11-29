# R2 学习指南：日志多一行，采集为什么没有多一次

2026-11-26。主题是规划异常的可诊断性与预算正确性。实际验收结果见[开发报告](M2_DEVELOPMENT_REPORT_R2_20261126.md)。

## 实际完成与必要性

修复了候选评分抛出异常时缺少当前失败决策日志的问题。以前已有8次初始化和外层traceback会保留，但不知道失败时的剩余候选与已有估计。现在记录 planning_failed/v1，再抛出原异常；run_status准确标为 planning 阶段失败。

这项工作位于“初始标定 → 选下一拍 → 实际采集”的中间环节。规划错误没有提供新观测，不能把它当成一次拍摄；已有不可见或PnP拒收则确实发生了尝试，必须算成本。

## 关键文件与函数

| 文件/函数 | 本轮作用 |
| --- | --- |
| active_sampling.py::run_active_path | 在choose_next周围捕获异常，记录独立失败事件，随后抛出 |
| active_experiments.py::run_active/persist | 立即写JSONL，并补充run级planning失败上下文 |
| active_experiments.py::evaluate_path | 拒绝把包含失败决策的路径当完整结果评价 |
| tests/test_planning_failures.py | 四策略、首次/后续规划失败、异常/中断、真实成本和已有行保留，共22项 |
| reports/R2_logic_20261126/check_fault_and_requirements.py | 独立按事件字段计数，不调用预算评价函数 |

## 公式与物理含义

手眼关系仍为 G_i X Q_i=Y。只有实际获得合格观测时，才有新的 Q_i 可用于更新 X。评分阶段计算候选的价值，没有测得新的 Q_i。

```text
实际尝试数 = 接收次数 + 已执行但拒收的采集次数
日志总行数 = 采集事件数 + 诊断事件数
下一次尝试序号 = 已用尝试数 + 1
```

独立故障运行的第二repeat保存9行：8行实际采集、1行失败诊断，attempts_used=8，next_attempt=9。规划时失败不等于第9次采集失败。

预算 B=12/20/30 的正常评价用同一采集序列的前缀。异常诊断不属于这个序列；当前实现终止该路径，未提供自动重试/恢复。较小预算也不能借切片隐藏整条路径已经发生的规划异常。

## 读懂最重要的代码

下面是关键逻辑的教学简写，完整字段见[事件协议](../docs/planning_failure_events.md)：

```python
try:
    candidate, scores, decision = choose_next(...)
except (Exception, KeyboardInterrupt) as exc:
    failed = dict(event_type='planning_failed',
                  acquisition_attempted=False,
                  attempts_used=step, next_attempt=step + 1,
                  candidate_id=None,
                  error=dict(type=type(exc).__name__, message=str(exc)))
    if on_event is not None:
        on_event(failed)
    raise
```

第一步只保护规划调用。第二步记录当时状态：step就是已经执行的次数。第三步先调用持久化回调；最后裸 `raise` 保留原异常与调用栈，不能改成正常返回或继续选另一个候选。这里不创建observation，也不增加一次虚构attempt。

run_active捕获到异常后保存failed和traceback，程序仍以失败退出。`completed`是已写入的评价行数，不是采集次数；故障运行保留前一repeat的2行，因此planned=4、completed=2，与当前路径8次采集并不矛盾。

## 怎样运行和验证

使用项目现有虚拟环境，复跑换全新的临时/输出路径，不覆盖已保存证据：

```powershell
Set-Location -LiteralPath 'D:\Research\Robot-auto-calibration'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe -W error -m pytest tests/test_planning_failures.py -q -p no:cacheprovider --basetemp=.venv/my_R2_tests
.\.venv\Scripts\python.exe scripts/run_active.py --config configs/w4_active_smoke.json --output experiments/my_R2_smoke
.\.venv\Scripts\python.exe scripts/verify_active.py --run experiments/my_R2_smoke --report reports/my_R2_replay.json
```

故障复现脚本使用固定输出 `experiments/R2_planning_fault_20261126`，本次已运行且故意退出1。学习时直接看其JSONL、run_status和traceback；若要重跑，先复制脚本并改成新的输出目录，不删除旧数据。

## 结果代表什么与不能说明什么

红灯证明旧实现缺少预期日志及评价保护；绿灯证明本轮覆盖场景下失败被记录且没有虚增成本。正式重放比较正常采集轨迹与评价，检验旧数据兼容性。它们不增加独立科研样本，也不证明采样策略精度提升。

需求复核还表明：当前旋转最远策略衡量姿态距离，单轴旋转也能获得大分数，不能当成两条独立轴；feedback当前没有实现按模糊/遮挡原因补采。详细范围见[需求对照](../plans/REQUIREMENTS_AND_ACCEPTANCE_20261126.md)。

尚未验收自动恢复、磁盘写入失败、真实图像或硬件。R3和评价中途落盘风险保留下一阶段；开发自测不是外部独立审查。

## 五道理解题

1. 初始化8次后评分报错，日志9行，实际尝试数应是多少？
2. 前8次中2次不可见，规划随后失败，已用预算和有效样本数分别是多少？
3. 为什么失败决策的candidate_id是null，且没有observation？
4. 为什么不能捕获规划异常后悄悄换一个候选并继续，然后宣称同一协议完成？
5. 一组绕z轴转动的姿态彼此差很大，是否足以证明运动轴覆盖充分？

要点：8；8与6；没有完成下一采集；改变异常语义/选择路径并掩盖错误；不能，所有运动仍可能共线。

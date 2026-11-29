# R2 规划失败事件：独立审查请求

2026-11-26。开发者提交的交接请求，外部独立审查待执行。没有启动Claude Code，没有修改既有审查报告；本轮开发自测和交叉计算不能视为外审认可。

## 选定问题与修改

原R2/P1：共同初始化后，choose_next异常只留下外层traceback与已有事件，缺少失败决策当时的候选与估计状态。修复不能把未执行的采集计入预算。

- `src/handeye/active_sampling.py::run_active_path`：规划异常/KeyboardInterrupt先通过on_event记录planning_failed/v1诊断，再抛出；正常返回事件不变。
- `src/handeye/active_experiments.py::run_active`：失败日志立即落盘，run_status记录planning及准确位置。
- 同文件 `evaluate_path`：包含planning_failed的路径不能当完整路径评价。
- `tests/test_planning_failures.py`：22项回归，四策略、首次/后续规划异常、中断、拒收成本、前序评价行保留、正常事件兼容。

数学求解、候选评分、停止阈值和统计定义均未改。源码改前副本及本轮差异在 `reports/R2_logic_20261126/*.before`、`source_change.patch`。原本工作区已有大量未提交成果，不能将全部git差异归于本轮；两处既有计划删除保持原样。

## 实际测试与重放

- 红灯：20 failed、2 passed，6.44s；绿灯：36 passed，9.41s。
- 完整：302 passed，33.72s，0 failed/error/skipped。
- 新smoke：48评价试次/8路径/211实际尝试，全部成功且重放PASS。
- 旧W4：720行/120路径/2830尝试；四W5合计1440行/240路径，全部重放PASS。
- 独立JSONL/CSV预算和统计交叉核对PASS，不导入evaluate_path/active_summary。
- 有意故障运行：第二repeat在第9次采集前规划失败，进程退出1；当前日志9行=8次采集+1诊断，前一repeat的2行评价保留。

证据与命令清单见 `reports/R2_logic_20261126/`，开发说明见 `reports/M2_DEVELOPMENT_REPORT_R2_20261126.md`。

## 复现入口

项目根目录PowerShell，使用现有.venv，复跑换新目录/报告文件名：

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe -W error -m pytest tests/test_planning_failures.py tests/test_active_sampling.py tests/test_active_experiments.py -q -p no:cacheprovider --basetemp=.venv/claude_R2_tests
.\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=.venv/claude_R2_full
.\.venv\Scripts\python.exe scripts/verify_active.py --run experiments/W4_active_20261123 --report reports/claude_R2_W4.json
```

故障脚本固定输出目录已存在，不能原地重跑；如需重新注入，复制脚本并更换output，不能清理旧故障证据。

## 请独立检查的重点

1. 无observer调用的规划错误是否只产生诊断事件；初始与已执行拒收是否仍计成本；剩余候选是否排除了全部已尝试ID。
2. next_attempt与attempts_used有无off-by-one；正常路径events及所有预算前缀是否维持旧契约。
3. JSONL是否先写并flush；原异常与KeyboardInterrupt是否继续传播，failed/current/traceback能否定位准确repeat/strategy/路径。
4. 失败路径直接进入evaluate_path或verify_active时是否被拒绝，不能借小预算切片隐藏规划失败。
5. 日志只用已有估计与ID，未读取未来Q、像素、实际可见性或评价真值；对日志版本的新增是否清晰且保留旧成功产物。
6. 在完全独立构造的正常/失败数据上检查预算和统计分母，避免生成器/验证器共享逻辑错误。

数学边界仍是T_A_B把B变到A、G_iXQ_i=Y、绝对G/Q送OpenCV输出X；本轮不修改这些实现。通用motion_diagnostics(Q)的轴组关系仍待研究，不因本轮测试通过而消除争议。

## 未解决与范围差距

R3/P2：W4验证器遗漏planned/success/trajectories核验；本轮独立审计了现有正确数据，但没有修复验证器对错误状态的拒绝能力。评价批次中途异常的持久化风险仍待故障注入；没有失败运行自动恢复、事务或磁盘错误恢复。

当前rotation_farthest是姿态旋转距离分散，尚非申报中的轴线覆盖；feedback尚无模糊/遮挡等原因关联补采。反例和需求对照见 `plans/REQUIREMENTS_AND_ACCEPTANCE_20261126.md`。这些是范围/主张差距，不应未经分析就当作现有算法定义错误或已经实现。

请另存独立审查结果，区分已证实Bug、需求差距和研究争议，不覆盖原报告。

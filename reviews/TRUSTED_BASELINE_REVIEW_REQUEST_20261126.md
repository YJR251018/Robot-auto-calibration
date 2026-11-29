# Claude独立审查任务：可信顺序标定开发基线

日期2026-11-26。状态：待独立审查。用户授权的本地开发已执行，未自动启动Claude，也不假设其认可。本轮旧R1/W3接受意见不能覆盖新增代码。

## 入口、范围与差异

先读reports/TRUSTED_BASELINE_20261126/README.md、docs/run_artifact_contract.md、plans/TRUSTED_BASELINE_PROTOCOL_20261126.md、AGENTS与PROJECT_SPEC。

既有源码修改：active_experiments.py、active_verification.py、active_sampling.py（仅异常事件stage）；新增run_records.py和run_audit.py、两CLI/runner及4测试模块。冻结包source/、source_change.patch、protected_before.json和final_validation.json可辨别本轮与原有大量未提交成果，不能只看git diff。无算法评分/求解器/阈值变化，无提交上传。

核心已证实问题：R3三个计数漏验；evaluate_path批量返回前异常导致第一项结果未提交、当前试次不准确。请先独立复现原源码，再评估修复，不以本开发者测试全部绿灯代替你的判断。

## 独立检查清单

1. planned由配置展开、completed/success/failed由实际重放行、trajectories由路径推导；单字段及联合造假均拒绝，bool/float等计数类型拒绝，初始化失败与早停不混淆。
2. 估计先写、CSV完整行flush才提交、状态更新随后。当前试次在计算前定位，预期拒收与意外评价ValueError分离，旧接口正常返回及CSV顺序/数值兼容。
3. 未提交异常failed_trial不计completed；flush后错误post_commit_error计已提交且不重复；summary无在途trial不得冒用最后试次。实际IO残行只拒绝并保留，不擅自修复。审查断电/硬杀限制是否表述准确，不能推成数据库事务保证。
4. planning_failed诊断不算实际尝试；所有初始/不可见/PnP拒收尝试算成本。额外update阶段字段只在异常事件出现，不改变正常采样。
5. run_audit关键计数、分母、统计、留出齐次点误差是否实质独立，不导入原评价/汇总。共享calibration边界是否妨碍其主张；对独立构造样例测试，不只复用现有“好数据”。
6. T_A_B方向、G_iXQ_i=Y、A/B构造和OpenCV绝对输入；真值/未来/留出只供生成及离线审计，不能经回调流回选择器。原几何与无噪声门槛未放宽，近轴/纯单轴拒收与良好激励对照正确。
7. legacy/v1和未知schema、完整/未完成审计分类、错误引用与路径约束、NPZ allow_pickle=False、非有限值/空组/样本SD/分位数有无遗漏；审计PASS不能把failed run纳入完整性能分析。
8. 最终26案例是否真的触发、是否记录真实子进程退出码；19损坏中真实失败填零是否已隔离；合法旧/新/含拒收/早停控制是否存在；误拒/漏检是否被隐去；确定性案例不能泛化为独立科研重复。
9. 旧W4/W5、用户删除、他人审查和原哈希是否保留；冻结源码是否包含未跟踪新增文件；不能用当前HEAD假定覆盖全部交付。

## 复现建议

在项目根目录，使用现有.venv；新输出名须不存在：

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe -W error -m pytest tests/test_active_verification.py tests/test_active_persistence.py tests/test_run_audit.py tests/test_trusted_math.py -q -p no:cacheprovider --basetemp=.venv/claude_trusted_cases
.\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=.venv/claude_trusted_full
.\.venv\Scripts\python.exe scripts/run_validation_suite.py --output experiments/claude_trusted_challenges
.\.venv\Scripts\python.exe scripts/verify_active.py --run experiments/W4_active_20261123 --report reports/claude_trusted_W4_replay.json
.\.venv\Scripts\python.exe scripts/audit_active.py --run experiments/W4_active_20261123 --report reports/claude_trusted_W4_audit.json
```

已保存最终327测试通过、26子进程故障+19损坏+1控制通过、144新评价/24路径、旧2160评价/360路径和跨进程/配对检查，详见本轮证据。首次red5失败为预期暴露缺口；初版单进程挑战/中间损坏迭代保留，最终以challenges_final为准。

## 不在本轮范围与报告要求

motion_diagnostics两侧轴组争议、GUI、真实图像/硬件、原因关联补采、新轴覆盖算法、粗初值正式实验均未实现。本轮没有声称新算法优势或实机准确度。审计不独立重算PnP分支/候选排序/全部raw随机生成；运行中快照、文件系统硬故障与自动恢复未保证。

请另存新审查报告，列明确认Bug/待查/建议、严重度、源码版本和复现命令；不要修改原实验或其他Agent报告。特别指出哪些结论有独立依据，哪些仍依赖共享实现。

# 开发者代码逻辑初审：2026-11-24

类型：开发自审与定向故障注入，不是Claude或外部独立代码审查。范围：active_sampling、active_experiments、active_verification、pnp、pixel_verification及相关测试。未对全仓库给出通过结论。本轮先定位问题并据此制定计划，未修改生产源码。

## 已复现的问题

### R1 / P1：W3验证器未验证失败试次的失败真实性

位置：src/handeye/pixel_verification.py:39—46。成功行重跑手眼求解；非成功行仅验证误差为空，没有验证当前保存观测是否确实导致PnP/求解拒收、失败阶段是否一致。状态字符串的允许集合也缺少显式检查。

复现：复制W3开发小实验到pytest专用临时目录，把一个原成功行改为求解失败，清空误差，更新汇总及计数，并重新计算该副本哈希。观测及PnP结果保持原样。verify_pixels仍返回PASS，期待拒绝的断言失败。

意义：哈希保证文件与清单一致，不能证明内部语义自洽；本测试更新哈希是为隔离语义核验，不是要求工具具备防恶意篡改的数字签名能力。必须从保存观测重建每行预期成功/拒收，核对失败阶段及无噪声关卡，不能依赖结果行决定是否求解。

### R2 / P1：候选规划异常没有记录当前失败决策

位置：src/handeye/active_sampling.py:58。choose_next位于observer异常记录保护之外。外层run_active会保存traceback和failed状态，已有事件不会消失，但规划阶段的具体失败事件未写入路径。

复现：正常完成8次无噪声共同初始化，在第一次choose_next注入RuntimeError。异常正确抛出，但on_event仅收到8个成功尝试事件，缺少当前规划失败记录。

修复要求：记录独立planning_failed事件，包含下一尝试位置、已接收ID、候选集合、异常类型；此时candidate_id可以为空。尚未调用observer，不能把它计为第9次实际采集。需同步区分决策日志与实际尝试计数，避免简单追加事件导致预算错误。探针中的“9条”指8条完成事件加1条失败决策事件，不指9次采集。

### R3 / P2：W4重放遗漏运行状态计数的一致性校验

位置：src/handeye/active_verification.py:40。仅核对completed与failed，未核对planned、success、trajectories。

复现：在W4开发实验副本中将planned、success、trajectories改为999999并刷新哈希，验证器仍PASS。应由配置、完整路径和评价行推导这些计数并逐项检查。

## 执行证据

命令（项目根目录，复跑换新的basetemp和日志目录）：

```powershell
.\.venv\Scripts\python.exe -W error -m pytest reports/logic_review_20261124/test_review_probes.py -q -p no:cacheprovider --basetemp=.venv/logic_review_20261124 --junitxml=reports/logic_review_20261124/probes.xml
```

实际结果：3 failed，8.78秒，退出码1；均为预期契约断言暴露缺口，不是环境导入失败。脚本、文本日志和XML位于logic_review_20261124/。探针单独保存于reports，默认pytest的testpaths=tests不自动收集这些故意保留的红灯测试；修复阶段应迁移为正式回归测试并转绿。

原始实验未改写，故障注入仅修改.venv/logic_review_20261124中的副本。上轮257测试通过及正式重放证据保留，但不能据此宣称上述缺口已经不存在。

## 尚未证实、需要继续检查

- evaluate_path整批返回后才由run_active写CSV，若中途意外异常，当前批次已计算行可能未持久化；需要注入第二个方法/预算的异常确认影响范围及准确trial_id。
- 验证器复用生成器的评价/汇总函数，可能共享逻辑错误；需独立解析前缀与统计分母作为交叉核验。
- 通用motion_diagnostics与AX=XB相对运动的轴集合关系仍未证明。保留双诊断，先推导和构造反例，不能直接删其中之一。
- 本轮阅读未发现PnP直接读取真值选分支，也未发现evaluate_path读取预算外观测；这只是有限检查，不是完整信息隔离证明。

## 下一步

按R1、R2、R3顺序最小修复，保留本次红日志。每项要求对应绿灯、完整测试、原正式数据兼容重放或明确版本差异说明。不得修改旧哈希清单掩盖源码变化。路线详见plans/NEXT_PHASE_PLAN_20261124.md。

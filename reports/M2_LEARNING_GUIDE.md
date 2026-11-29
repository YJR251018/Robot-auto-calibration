# M2 今晚学习指南：为什么失败也需要重放

日期：2026-11-24（Asia/Shanghai）。本轮主题是 W3 实验验证器的 R1/P1 修复。先看本指南，再看[开发报告](M2_DEVELOPMENT_REPORT.md)中的实际验收结果。

## 1. 今天实际完成了什么

修复 `src/handeye/pixel_verification.py`：以前 CSV 写着成功才重新求解；现在每个试次都从保存像素和噪声重新判断应当成功还是拒收，再核对 CSV。另加入配置—计划—结果字段的一致性核对，重新检查无噪声关卡。

新增 `tests/test_pixel_verification.py`，覆盖伪造失败、真实 PnP 拒收、求解拒收、非法状态、错配字段、截短计划、关卡绕过及意外错误传播。实验生成、PnP 分支选择、手眼算法和统计定义沿用原实现。本轮没有开发新标定算法。

## 2. 为什么需要这个功能

假设原本成功的一行被误记成“求解失败”，误差随之清空。旧验证器只检查空值，因此可能仍报告 PASS。即使文件哈希全部一致，这个结论也不可靠：哈希说明文件与清单相符，不能说明记录的成功/失败与计算过程相符。

失败率也是实验结果。如果只核对成功的误差、不核对失败的真实性，算法比较的分母就可能错误。因此，验证器需要重建结果，而不能让待验证的结果决定要验证哪些计算。

## 3. 它在手眼标定项目中的位置

数据链为：仿真候选位姿 → 合成像素与像素噪声 → PnP 得到相机看板位姿 → 手眼求解 → 独立留出评价 → CSV/统计。重放器处于验收端，读取保存的数据，再走测量和求解链核对产物。

W3 固定使用规定的 N 帧。只要一帧 PnP 被拒收，整个手眼试次拒收；不能悄悄丢帧、补帧后仍称作同一次实验。不同手眼方法共享同一组 PnP 观测，因此 20 个评价试次不等于 20 次独立实验。

## 4. 代码地图

| 文件或函数 | 用途 | 本轮变化 |
| --- | --- | --- |
| `src/handeye/pixel_verification.py::verify_pixels` | 校验清单、计划、帧、试次、关卡和统计 | 唯一修改的生产源码 |
| `tests/test_pixel_verification.py` | 有效运行与故障副本的回归测试 | 新增 23 项用例（含参数组合） |
| `pixel_experiments.py::pnp_observations` | 用像素调用 PnP，保留每帧拒收记录 | 调用既有函数 |
| `calibration.py::calibrate_hand_eye` | 绝对 G/Q → 手眼 X | 调用既有函数 |
| `pixel_experiments.py::trial_metrics` | 真值误差与独立留出评价 | 调用既有函数 |
| `scripts/verify_pixels.py` | 验证命令行入口 | 使用既有入口 |

## 5. 数学公式及物理意义

约定 `T_A_B` 把 B 系坐标变到 A 系。末端位姿为 G_i=T_B_G,i，手眼关系为 X=T_G_C，相机看固定板为 Q_i=T_C_T,i，板在基座中为 Y=T_B_T。

```text
G_i X Q_i = Y
Q_i = inverse(G_i X) Y
```

从板点出发，依次经过板→相机→末端→基座，最终应到达固定的板在基座中的位置。OpenCV 手眼接口接收绝对 G 和 Q，返回 X；不需要给它仿真真值。

零畸变投影为 u=fx·X_C/Z_C+cx、v=fy·Y_C/Z_C+cy。保存的带噪像素为 p_noisy=p_saved+sigma·epsilon_saved。sigma 单位 pixel，epsilon 是固定的标准正态表。重放使用同一张表，避免重新抽样改变题目。

旋转误差是 R_hat R_true^T 的主旋转角，平移误差是 ||t_hat-t_true||。无噪声时，两者分别必须严格小于 1e-6 rad、1e-6 m；换成报告单位是 rad2deg(1e-6)° 和 0.001 mm。验证器重新检查 PnP 位姿和手眼结果，不能只相信 `baseline_passed=true`。

真值只在重放端作事后误差核对，不传入 PnP 分支选择或手眼求解。完整数学约定见 [PROJECT_SPEC](../docs/PROJECT_SPEC.md)。

## 6. 最重要的代码怎样工作

以下是 `verify_pixels` 核心控制流的教学简写，完整实现还包含帧日志、关卡、估计和统计核对：

```python
if any(frame['status'] != 'ok' for frame in frames):
    failure_stage = 'pnp'
else:
    try:
        estimate = calibrate_hand_eye(g, q, method=method)
    except (CalibrationError, ValueError):
        failure_stage = 'solve'
    else:
        metrics, held = trial_metrics(estimate, raw)

expected_status = 'error' if failure_stage else 'ok'
if row['status'] != expected_status:
    raise ValueError('重放状态不同')
```

第一步看重放帧是否完整合格；PnP 拒收时不把 NaN 观测塞进手眼求解器。第二步在帧全部有效时实际求解，即使 CSV 原来写着失败也一样。第三步只把求解阶段的 `CalibrationError/ValueError` 视作预期求解拒收。

`trial_metrics` 放在 `else` 中非常关键：评价代码抛出的 `ValueError` 会继续传播，不能被错误地归为“求解器正常拒收”。`RuntimeError` 等意外求解错误也不被吞掉。验证过程发生异常时 CLI 失败，不会生成 PASS 报告；它读取旧实验，不改写旧实验状态。

最后才比较 CSV。成功行还要核对估计与误差；失败行必须匹配阶段/原因且误差、估计引用为空。失败值留空表示“没有有效估计”，填 0 会错误表示“完美标定”。

## 7. 如何运行和验证

在项目根目录 PowerShell 执行，使用现有 `.venv`。下面路径带 `my_`，如已存在请换名，不能覆盖今晚证据或旧实验。

```powershell
Set-Location -LiteralPath 'D:\Research\Robot-auto-calibration'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe -W error -m pytest tests/test_pixel_verification.py -q -p no:cacheprovider --basetemp=.venv/my_pixel_verify_tests
.\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=.venv/my_full_tests
.\.venv\Scripts\python.exe scripts/run_pixels.py --config configs/w3_pixels_smoke.json --output experiments/my_pixel_smoke
.\.venv\Scripts\python.exe scripts/verify_pixels.py --run experiments/my_pixel_smoke --report reports/my_pixel_smoke_verification.json
```

只想学习时，先打开 `reports/M2_night_20261124/` 的日志与 XML、`experiments/M2_night_pixels_smoke_20261124/` 的配置/CSV/帧记录。历史红灯日志故意保留；普通 pytest 只收集 `tests/`，不会把报告区旧故障探针当作当前验收。

## 8. 实验结果代表什么

本轮新 smoke 固定 2 个 repeat，像素 sigma 为 0/0.1/0.3/0.5/1.0，每种条件 PARK/TSAI，20 个评价试次，200 次唯一帧 PnP。它验证新版本从生成到重放的本地链路；本轮旧正式数据重放验证历史成功/失败是否仍与保存观测相符。精确测试计数和最终退出码见开发报告。

另有测试专用 sigma=10 pixel 条件，用于稳定触发真实 PnP 拒收。它属于回归验证配置，不并入旧正式实验，也不是性能比较。所有测试和重放都不增加独立科研重复数。

## 9. 暂时不能得出的结论

- 不能据此声称新算法更准或主动采样更优。
- 同一实现参与重放，仍可能共享数学错误；本轮开发自测不能替代 Claude 独立审查。
- 没有验证畸变、遮挡、真实角点检测、硬件精度或跨平台兼容性。
- 精确拒收消息及浮点比较依赖当前版本/环境；升级后差异应记录并分析，不能改旧哈希掩盖。
- R2 规划失败事件、R3 W4 状态计数和旧运动诊断争议仍在后续计划中。

## 10. 五道自测题

1. 为什么更新所有文件哈希后，错误的失败标签仍然可能通过旧验证器？
2. 固定 N=20 的试次中只有一帧 PnP 拒收，可否直接用剩余 19 帧完成同一次试次？为什么？
3. `T_G_C` 的方向是什么？写出从板点变换到基座坐标的矩阵乘法顺序。
4. 评价阶段抛出 `ValueError`，为什么不能一律按求解拒收继续运行？
5. 2 repeat×5 噪声×2 方法共 20 行，为什么不能称作 20 个独立重复？

答题要点：哈希不证明计算语义；固定样本协议不能改分母；C→G、G_i X Q_i；程序错误需要暴露；repeat 才是独立单位，共享观测和条件造成相关性。

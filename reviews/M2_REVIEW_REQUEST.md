# M2 今晚修复的独立审查交接

日期：2026-11-24。交接对象：后续 Claude Code。状态：**待独立审查**。本文件是开发者提出的审查请求，没有启动 Claude，也不表示 Claude 已认可结果。既有 `M1_independent_review.md`、`second_review.md` 未改写。

## 范围与问题

本轮只修复开发自审 R1/P1：W3 验证器未重新判定失败试次，导致成功观测可被误标为求解失败而通过重放。没有新增标定算法、GUI 或新科研假设实验。

| 文件 | 修改原因 |
| --- | --- |
| `src/handeye/pixel_verification.py` | 从配置展开完整计划；逐行重建成功/拒收；核对失败阶段/原因、成功/失败引用及无噪声关卡 |
| `tests/test_pixel_verification.py` | 新增 23 个回归用例（含参数化） |
| `reports/M2_night_20261124/` | 源码修改前副本、红/绿日志、正式重放与保存性证据 |
| `reports/M2_LEARNING_GUIDE.md`、`reports/M2_DEVELOPMENT_REPORT.md` | 学习及结果说明 |
| `plans/CONTINUE_WORK_NEXT.md`、`plans/progress.json` | 准确续做位置；保留 W1—W7 状态 |
| `experiments/M2_night_pixels_smoke_20261124/` | 新版本独立输出目录的小实验，不覆盖历史数据 |

当前仓库原有大量未跟踪 W3—W7 成果；不能把整个 `git diff` 当作本轮差异。改前源码在 `reports/M2_night_20261124/pixel_verification.py.before`，针对性差异见同目录 `source_change.patch`；完整产物清单见 `validation.json`。

## 如何复现

使用项目现有 `.venv`，不要安装系统依赖；每次换全新的报告/输出路径：

```powershell
Set-Location -LiteralPath 'D:\Research\Robot-auto-calibration'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe -W error -m pytest tests/test_pixel_verification.py tests/test_pixel_experiments.py -q -p no:cacheprovider --basetemp=.venv/claude_pixel_verification
.\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=.venv/claude_full_verification
.\.venv\Scripts\python.exe scripts/verify_pixels.py --run experiments/W3_pixels_20261123 --report reports/claude_W3_verification.json
```

保存的 `red_final.xml` 是最终测试对修复前验证器的实际结果（17 failed、6 passed）；`green_final.xml` 是修复后定向测试。旧实现由 `run_original_verifier_tests.py` 仅在当前 Python 进程内加载，不替换工作区源码。第一次 `green.xml` 有 1 个测试准备错误，日志保留；修正后再完成最终验收，不能把第一次失败隐去。

## 请重点独立检查

1. 结果是否由重放观测推导，而非由 CSV 标签决定；PnP 拒收时是否停止该手眼试次且不补帧；成功观测误标失败是否必被发现。
2. 完整试次计划是否由配置重建，sigma/repeat/method/N/条件/帧引用是否绑定；错误状态、失败阶段、原因和估计引用是否拒绝。
3. 无噪声 PnP 和手眼关卡是否真的重算，角度阈值 rad→°、长度 m→mm 是否正确，零噪声拒收能否被伪装成完整运行。
4. 求解器仍只接收绝对 G/Q、方法，不访问真值；真值仅用于帧事后误差与评价。确认 G_i X Q_i=Y，X=T_G_C。
5. `except (CalibrationError,ValueError)` 是否仅包围求解；评价异常和意外求解错误是否传播，而非写成预期失败 PASS。
6. 对一组独立构造的失败数据重新计算状态和失败率，检查开发测试是否与实现共享错误。当前 summary 仍复用既有 `summarize`，未声称实现独立统计证明。

## 数值与工程限制

帧日志仍要求精确相等；估计绝对容差 1e-12、评价绝对容差 1e-10 沿用原规则。错误消息精确匹配也可能受 OpenCV/依赖版本影响。本轮只验收当前 Windows/Python 3.12 锁定依赖环境；旧实验保存的源码指纹不被更新，新验证器重放通过不代表历史源码等同当前源码。

本轮没有补全从种子重新生成所有 raw 数据的独立审计，也没有全面校验成功估计内保存的 heldout 明细/summary.csv/图像语义；现有哈希负责检测与清单的字节差异，不能提供外部真实性认证。请勿据此扩大 PASS 的含义。

R2/P1 规划异常缺少当前失败决策事件、R3/P2 W4 状态计数遗漏仍未修复；评价批次中途异常持久化问题尚待故障注入确认。通用 motion_diagnostics(Q) 与 AX=XB 相对运动轴组关系仍有争议，不在本轮改动范围。详细后续入口见 `plans/CONTINUE_WORK_NEXT.md`。

建议另存新的审查报告，区分已证实问题、待查问题和建议，不覆盖原审查文件。

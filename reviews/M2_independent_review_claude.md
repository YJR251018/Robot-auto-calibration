# M2 修复独立审查报告（Claude Code）

日期：2026-11-26｜审查对象：`reviews/M2_REVIEW_REQUEST.md` 所述 W3 验证器修复（R1/P1）
审查人：Claude Code（独立审查方）｜本报告为新增文件，未改写 `M1_independent_review.md`、`second_review.md` 或交接文件。

## 总体结论

**修复正确，R1/P1 已解决，建议接受。** 六项交接检查点全部通过；在真实 W3 数据（300 试次）上的独立重算与四类标签篡改测试均符合预期。未发现修复引入的新缺陷。PASS 的含义严格限于交接声明的边界（见 §5）。

---

## 1. 缺陷机理与修复评价

**修复前缺陷**（`reports/M2_night_20261124/pixel_verification.py.before` 第 39 行）：
验证器以 `if row['status']=='ok'` 决定是否重算求解——**CSV 标签控制重放路径**。若一次实际可成功的观测被误标为 `error`，验证器跳过求解重算，仅检查误差列为空即放行，标签错误无法被发现。且 sigma/method 取自 CSV 行本身，标签与重放输入同源，可互相背书。

**修复后逻辑**（`src/handeye/pixel_verification.py`）：
1. 试次计划由 `config.json` **独立展开**（第 24–26 行），与保存的 `trial_plan.json` 比对而非信任；
2. sigma/repeat/method/condition/n_samples/frame_file 取自计划并与 CSV 字段逐项绑定（第 33–39 行）；
3. **每个试次无条件重放 PnP**；任一帧失败即判定 `pnp` 拒收且不求解（第 53–54 行）；否则真实调用 `calibrate_hand_eye`（第 62 行）；
4. 期望状态由**重放结果推导**，再与 CSV 的 status/failure_stage/message 三方比对（第 71–73 行）——标签降级为被校验对象，不再控制流程。

该结构正确消除了"成功观测被误标失败而通过"的路径，且对"失败被误标成功""阶段误标""参数标签篡改"同样封闭。

## 2. 独立验证执行记录

| 验证 | 命令/方法 | 结果 |
|---|---|---|
| 定向测试 | 交接命令 1（test_pixel_verification + test_pixel_experiments） | **30/30 通过**（21.7s） |
| 全量测试 | 交接命令 2 | **302/302 通过**（77.6s）。较开发记录 full=280 多 22，恰为新增 23 用例替换旧版 1 用例的净增量，数字闭环 |
| W3 正式重放 | 交接命令 3（experiments/W3_pixels_20261123） | **PASS**：300 试次、258 求解重放、3000 帧、42 失败，与 `validation.json` 的 W3_formal_replay 完全一致 |
| 红绿日志核验 | 解析 `red_final.xml` / `green_final.xml` | red_final 23 测 17 失败（暴露缺陷）；green_final 30 测 0 失败。首次 green 的 1 个准备错误日志保留未隐去，与交接声明一致 |
| 产物清单 | `validation.json` | changed 仅 `src\handeye\pixel_verification.py`；16827 个既有产物未变；全部 checks=true |

**独立重算（检查点 6，`reports/M2_independent_claude/independent_recompute.py`）**：
不复用 `verify_pixels` 判定逻辑，自行展开计划、重放 PnP/求解、独立分类状态并统计失败率。结果：258 ok / 42 error（全部 pnp 阶段），失败率 14%，与 CSV 逐行一致、与 run_status 计数一致、无意外错误——**开发实现与测试未发现共享错误**（`independent_recompute_report.json`）。

**篡改测试（`tamper_tests.py`，在 W3 副本上同步刷新 summary/run_status/哈希后）**：

| 案例 | 场景 | 结果 |
|---|---|---|
| A | 成功试次误标 `error`/`solve`（R1/P1 核心场景） | 拒绝：`重放状态/失败阶段/原因不同` ✓ |
| B | pnp 失败误标 `ok` | 拒绝：同上 ✓ |
| C | 失败阶段 `pnp` 误标 `solve` | 拒绝：同上 ✓ |
| D | sigma 标签 0.5→0.3 | 拒绝：`试次字段与计划不同` ✓ |

四案均为预期 `ValueError` 拒绝，无意外异常（`tamper_test_report.json`）。

## 3. 六项检查点逐项结论

1. **重放推导而非标签决定** ✅ 期望状态由重放 `failure_stage` 推导后比对；PnP 任一帧失败即整次拒收、不求解、不补帧（`pnp_observations` 保留全部固定 N 帧记录，失败帧标 error）；成功误标失败必被状态比对发现（案例 A 实测）。
2. **计划由配置重建与绑定** ✅ plan 由 `pixel_sigmas × repeats × methods` 独立展开；`trial_plan.json` 被比对而非信任（计划与 CSV 同时截断仍被拒，开发测试已覆盖）；sigma/repeat/method/condition/strategy/n_samples/frame_file 逐字段绑定；非法状态、失败阶段/原因不符、失败行非空估计引用均拒绝。
3. **无噪声关卡真实重算与单位** ✅ PnP 关卡逐帧比较 `rotation_rad≥1e-6`、`translation_m≥1e-6`（内部弧度/米）；手眼关卡 `rotation_error_deg≥rad2deg(1e-6)`、`translation_error_mm≥0.001`（即 1e-6 m），**rad→° 与 m→mm 换算正确**，与 `metrics.py` 单位约定一致。零噪声下任何拒收（pnp 或 solve）直接报错，不能伪装成完整运行（`failure_stage` 非空即触发）；`baseline_gate.json` 记录亦被独立核对。
4. **求解器真值隔离与坐标约定** ✅ `calibrate_hand_eye` 仅接收绝对 G（T_B_G）、Q（T_C_T）与 method，不接收真值（源码 docstring 与签名确认）；`q_true` 仅用于帧事后误差、无噪声关卡与 `trial_metrics` 评价。坐标链 G_i·X·Q_i = Y、X = T_G_C 与交接声明一致（cam2gripper 输出）。
5. **异常边界** ✅ `except (CalibrationError, ValueError)` 仅包围求解调用；`trial_metrics` 在 `else` 分支，评价异常传播（开发测试以 ValueError 注入验证）；RuntimeError 等意外求解错误传播（开发测试已验证）；我在独立重算中对意外异常单列 `UNEXPECTED` 通道，实测未出现。
6. **独立失败数据重算与共享错误检查** ✅ 见 §2 独立重算：失败率 14%（42/300，sigma=1.0 计 34、sigma=0.5 计 8），三方一致。summary 仍复用既有 `summarize`（交接已声明未做独立统计证明）——但其输入 rows 已被逐行重放验证，不构成未闭合的信任链。

## 4. 待查问题与建议（非阻断）

| 级别 | 事项 |
|---|---|
| 建议 | 验证端第 68 行依赖 `failure_stage` 非空短路避免访问未定义的 `metrics`（solve 拒收时）。逻辑正确但结构脆弱：后续修改若破坏短路顺序将引入 NameError。建议把无噪声手眼关卡改为显式 `if sigma==0 and not failure_stage: ... elif sigma==0: raise`，消除隐式依赖。 |
| 建议 | `except (CalibrationError, ValueError)` 中 ValueError 含输入校验类错误（method 非法、形状错误），语义上属"调用方 bug"而非"标定失败"。当前因重放参数绑定 config 而不会触发，风险低；建议长期拆分为 `CalibrationError` 单类捕获，输入校验错误直接传播。 |
| 备注 | 验证端 `len(raw['ids'])!=config.sample_count` 在逐试次循环内重复检查（与试次无关），无害冗余。 |
| 备注 | solve 失败消息为 `类型名: 异常文本` 精确匹配，对 OpenCV/依赖版本敏感——交接已声明本轮仅验收当前锁定环境，PASS 不外推。 |

交接声明的未修项（R2/P1 规划异常事件、R3/P2 W4 计数、评价批次中途异常持久化、motion_diagnostics 轴组争议）经 diff 确认均不在本轮改动范围，未越界。

## 5. PASS 含义边界（沿用交接限制，审查确认）

- 仅验收当前 Windows / Python 3.12 锁定依赖环境；
- 未从种子重新生成全部 raw 数据做独立审计；heldout 明细、summary.csv、图像语义未全面校验；
- 哈希仅检测字节差异，不提供外部真实性认证；
- 旧实验保存的源码指纹不更新，重放通过不代表历史源码等同当前源码。

## 附：审查产物

- `reports/M2_independent_claude/independent_recompute.py` + `independent_recompute_report.json`
- `reports/M2_independent_claude/tamper_tests.py` + `tamper_test_report.json`
- `reports/claude_W3_verification.json`（交接命令 3 的重放报告）

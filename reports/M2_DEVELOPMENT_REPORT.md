# M2 今晚开发报告：W3 失败试次语义重放

日期：2026-11-24（Asia/Shanghai）。类型：开发者实现与本地测试，**不是外部独立审查**。本轮按自主任务书只完成一项主要修复及直接相关测试/文档交付。

## 开发前的实际状态

| 项目 | 已实现且有测试证据 | 尚未验证/未实现或待研究 |
| --- | --- | --- |
| M1/M2 基础 | 坐标变换、Eye-in-Hand 仿真、OpenCV 手眼、噪声、离线采样和独立留出 | 旧两侧运动诊断关系争议未解决 |
| W2/W3 | 投影与视野、合成像素→PnP→手眼、保存产物和重放 | 真实图像角点检测、畸变/遮挡等未实现 |
| W4/W5 | 四种顺序采样、实际预算前缀、反馈早停、基础消融 | 粗初值、真正不同视觉难度、误停率研究未开展 |
| W6/W7 | 基础再现性证据、学习材料、审查任务书 | 外部独立审查未完成 |
| 新阶段 | GUI 和粗初值内部草案已规划 | GUI 未实现，研究草案未冻结/运行 |

上一轮保存的 257 项测试及 W3/W4 重放证据在 `reports/resume_20261124/`。今晚实际重新运行完整测试，结果另见下表；历史试次数不作为今晚新增试次。

Claude 现有报告为 2026-11-19 的 M1 独立审查和第二轮复核：已修复异常分类、前缀闭环、绘图及测试缺口；空 reshape 当时核验为误报；target 诊断保留，理论关系仍待研究。第二轮潜在维护风险没有新的已证实反例。今晚没有发现新的 M2/W2/W3—W5 外审文件，没有改写原报告。

Git 开始时在 `feat/m2-sampling-20261123`，HEAD 为 `636a44407216a34a967b645d9ed2e1a08ffcf77d`，10 个已跟踪文件已有修改，且大量 W3—W7 文件未跟踪。保留当前交接分支开展最小修复，没有为了新建分支移动/丢弃原有工作，没有暂存、提交或上传。完整改前状态另存证据目录。

## 选定任务及原因

选择开发自审 R1/P1。原验证器先看 CSV 的 status；只有 ok 行才重跑手眼求解，其他行只核对误差为空。将一个成功行改为失败并同步汇总/哈希后，旧验证器仍可能 PASS。失败率属于研究结论，这个缺口优先于扩展 GUI 或新研究。

验收标准：伪造失败必被拒绝；真实 PnP/求解拒收可重放；无噪声关卡无法仅靠标志绕过；意外错误不当作预期失败；完整测试通过；旧 W3 正式数据兼容重放；原始实验保留。

## 已完成工作与逻辑边界

`verify_pixels` 从配置独立展开 sigma×repeat×method 计划，与保存计划和 CSV 顺序比较。逐行核对 repeat/sigma/method/condition/strategy/N/帧路径，防止通过改标签绕过零噪声验收。

每组保存像素按原标准噪声重放 PnP 并复用帧缓存；出现 PnP 拒收即推导该试次失败，否则实际调用手眼求解。仅捕获求解范围内的 `CalibrationError/ValueError`；评价和意外程序错误继续传播。再核对状态/失败阶段/原因、估计引用/误差空值及成功数值。

验证器还核验保存的 baseline_gate、重新计算零噪声 PnP 和手眼阈值，以及 planned/完成/成功/失败计数。没有修改生成/求解算法、阈值、单位、随机流或统计定义。真值仍只在生成和事后评价端使用。

## 修改与新增文件

- 修改生产源码：`src/handeye/pixel_verification.py`，唯一生产代码修改。
- 新增测试：`tests/test_pixel_verification.py`，23 项（含参数组合）。
- 新增证据：`reports/M2_night_20261124/`，含改前源码、状态/哈希快照、红绿日志、命令、最终源码差异与保存性核对。
- 新增小实验：`experiments/M2_night_pixels_smoke_20261124/`。
- 新增学习/交接：`reports/M2_LEARNING_GUIDE.md`、`reviews/M2_REVIEW_REQUEST.md`、本报告。
- 新增续做入口：`plans/CONTINUE_WORK_NEXT.md`；更新 `plans/progress.json` 的扩展任务和下一步，保留原 W1—W7 和历史验收数字。

原 `CONTINUE_WORK_20261124.md`、既有自审/外审、旧正式数据及旧哈希清单均未编辑。新增的审查请求由本开发者撰写。

## 实际执行与测试结果

| 阶段 | 实际结果 | 退出码 | 证据 |
| --- | --- | --- | --- |
| 首版新测试对旧实现 | 17 failed、5 passed；其中一例在测试准备中错误 | 1 | red.txt/xml |
| 首次定向绿灯运行 | 28 passed、1 failed（同一测试准备错误） | 1 | green.txt/xml |
| 修正测试后，对改前实现重跑最终用例 | 17 failed、6 passed，17.59s | 1，预期红灯 | red_final.txt/xml |
| 修复后定向测试 | 30 passed，20.34s | 0 | green_final.txt/xml |
| 完整 pytest | **280 passed，84.71s**；0 failed/error/skipped | 0 | full.txt/xml |
| 新 smoke 执行 | complete；20 评价试次成功、0 拒收；200 帧 | 0 | smoke.txt、运行目录 |
| 新 smoke 重放 | PASS；20 次成功求解、200 帧 | 0 | smoke_replay.json |
| 旧 W3 正式数据重放 | **PASS；300 试次，258 成功、42 拒收，3000 帧** | 0 | W3_formal_replay.json |

最初测试准备错误的原因：将失败行改成成功后仍保留空误差，辅助 `summarize` 在调用验证器前即无法转成 float。修正为带虚构数值的成功行，使测试真正进入待测验证器。生产代码没有为迁就此问题放宽规则，全部中间日志保留。

本轮新增 23 项测试，使完整测试由 257 增至 280；首版22项，后增加评价异常传播用例，最终23项。重放和测试不是额外独立科研样本。本轮没有重跑旧 W4/W5：唯一生产改动位于 W3 专用验证器，W4/W5 不调用它；完整测试覆盖其既有测试，之前的正式重放证据仍在旧报告，不能记成今晚新执行。

## 关键命令

均在项目根目录，设置 `PYTHONDONTWRITEBYTECODE=1`、`PYTHONIOENCODING=utf8`、`MPLCONFIGDIR=$PWD\.venv\matplotlib-cache`，使用已有依赖，没有安装或升级。

```powershell
.\.venv\Scripts\python.exe -W error reports/M2_night_20261124/run_original_verifier_tests.py tests/test_pixel_verification.py -q -p no:cacheprovider --basetemp=.venv/M2_night_red_final_20261124 --junitxml=reports/M2_night_20261124/red_final.xml
.\.venv\Scripts\python.exe -W error -m pytest tests/test_pixel_verification.py tests/test_pixel_experiments.py -q -p no:cacheprovider --basetemp=.venv/M2_night_green_final_20261124 --junitxml=reports/M2_night_20261124/green_final.xml
.\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=.venv/M2_night_full_20261124 --junitxml=reports/M2_night_20261124/full.xml
.\.venv\Scripts\python.exe -W error scripts/run_pixels.py --config configs/w3_pixels_smoke.json --output experiments/M2_night_pixels_smoke_20261124
.\.venv\Scripts\python.exe -W error scripts/verify_pixels.py --run experiments/M2_night_pixels_smoke_20261124 --report reports/M2_night_20261124/smoke_replay.json
.\.venv\Scripts\python.exe -W error scripts/verify_pixels.py --run experiments/W3_pixels_20261123 --report reports/M2_night_20261124/W3_formal_replay.json
```

命令和日志对应关系另存 `commands.json`。上述是真实运行记录，原路径已存在，读者复跑必须更换输出目录/报告/XML 文件名。`run_original_verifier_tests.py` 仅在进程内载入改前源码，不改工作区源码。

## 实验条件、结果与保存

新 smoke 使用原 `configs/w3_pixels_smoke.json`：2 repeat、候选120、固定20帧、独立留出20帧；候选/像素噪声/选择/留出种子依次为710000+i/720000+i/730000+i/740000+i（i=0,1）；sigma 为0/0.1/0.3/0.5/1 pixel，每坐标分量；PARK/TSAI。数据源是合成投影点，已知内参、零畸变；原场景和 PnP 阈值沿用配置。

该小实验用于兼容性验收，不能推出采样收益。回归测试另用8帧、候选60、留出5、sigma=0/0.3/10，保持分离种子，真实高噪声 PnP 拒收可正确重放；求解拒收用可重复故障注入验证异常分类，不能称为真实数值退化实验。

生产源/测试/脚本/配置/旧实验/既有 reviews 改前共有16828个保护文件；最终检查 PASS：16827个逐字节不变，仅生产验证器1个文件按计划变化，无缺失。HEAD/index 不变、文档链接有效、新运行产物哈希一致。明细见 `reports/M2_night_20261124/validation.json`。旧实验的 code_hashes 保留其生成时版本，没有改成当前版本。

## 遗留问题与下一阶段建议

R1 完成了本轮验收，但独立审查待进行；重放仍复用 PnP/求解/评价/汇总实现，可能共享错误。未独立重生成所有原始数据、未全面语义核对 summary.csv/图/估计内 heldout 明细，哈希一致也不是外部真实性认证。消息精确匹配和浮点容差在版本升级时可能产生兼容差异，应另存报告分析。

下一项只选 R2/P1：规划异常记录当前失败决策，同时保持实际尝试成本不被日志行数改变；之后再修 R3/P2 W4 状态计数。评价批次中途异常持久化风险尚待证实。旧 motion_diagnostics 数学争议保持原状。

原继续计划基础功能已全部完成；独立审查、GUI、粗初值和高级视觉/硬件扩展仍未完成。详细下一动作与验收标准见 [CONTINUE_WORK_NEXT](../plans/CONTINUE_WORK_NEXT.md)。本轮在本地交付后结束，没有后台长期任务、没有提交或上传。

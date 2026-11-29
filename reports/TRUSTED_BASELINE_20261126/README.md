# 可信顺序标定仿真基线：开发报告与验收入口

2026-11-26，Asia/Shanghai。执行plans/NEXT_LONG_TASK.md的8阶段，交付范围是开发验收基线，不是新采样算法、GUI或实机系统。独立审查尚待进行。

## 直接看什么

- [本科生学习笔记](../../docs/TRUSTED_BASELINE_LEARNING_20261126.md)：坐标链、提交边界、计数、哈希/重放/审计的区别、8道题及10分钟演示。
- [记录与审计契约](../../docs/run_artifact_contract.md)：legacy/v1、completed、failed_trial和post_commit_error。
- [冻结的本轮协议](../../plans/TRUSTED_BASELINE_PROTOCOL_20261126.md)；[阶段账本](stages.json)；[最终核验](final_validation.json)；[命令和退出码](commands.json)。
- [结果汇总](delivery_results.json)、[跨进程对照](cross_process_comparison.json)、[原始数组配对](paired_raw_check.json)、[作图CSV](plot_data.csv)。
- [Claude独立审查任务书](../../reviews/TRUSTED_BASELINE_REVIEW_REQUEST_20261126.md)；[准确续做位置](../../plans/TRUSTED_BASELINE_CONTINUE_20261126.md)。

## 开发前现场与实际选择

当前分支feat/m2-sampling-20261123，HEAD 636a44407216a34a967b645d9ed2e1a08ffcf77d，与长任务制定时一致；R1/R2源码和保存证据存在，R3未被他人修复，评价仍整批返回后写盘。已有大量未提交/未跟踪成果，两处计划删除保留，未新建/切换分支以免扰动交接状态。已有R1/W3局部Claude接受意见，未将它扩大为R2/W4/W5或本轮改动的认可。

新跑基线302 passed，65.67s；没有沿用旧302日志冒充本轮结果。保护快照含17025个既有文件，位于protected_before.json。未改其他Agent的文献/审查，也未恢复已删除的计划。

## 按阶段完成的工作

| 阶段 | 实际结果及证据 |
| --- | --- |
| 1 现场/冻结 | 基线302通过；快照、协议、种子和状态/挑战定义保存 |
| 2 R3 | 原红灯3个字段遗漏；配置和重放推导planned/completed/success/failed/trajectories，整数类型也检查；5项定向通过 |
| 3 持久化 | 注入确认第二个评价出错会丢失第一项尚未保存结果；新增开始/阶段/结果回调，逐行提交、当前试次/提交后错误分类；33项相关定向通过，后续边界测试并入40项 |
| 4 独立审计 | 新增run_audit.py及CLI；独立预算/分母/统计/齐次点计算；40项综合定向通过；8个旧/新运行全部审计PASS |
| 5 数学/隔离 | 130项数学与信息边界定向通过；另加固定epsilon=1e-7与0.1的近轴/良好激励对照，由最终全量验收 |
| 6 挑战/小网格 | 最终26个真实子进程故障、19个损坏和1个合法控制全部通过；144行/24路径小网格全部完成并重放/审计 |
| 7 回归/兼容 | 最终327 passed；旧2160行/360路径全部重放/审计；独立进程运行与三sigma原始数据配对一致 |
| 8 冻结交付 | 图/CSV、操作/学习、源码快照/差异、清单、进度和外审包保存；最终保护/链接核验见final_validation.json |

仅在最终核验PASS后把阶段7/8标done；阶段账本保留本轮真实证据，不修改原W1—W7完成状态。

## 两处已证实问题及修复

R3：旧verify_active只检查completed/failed，单独改planned、success或trajectories并刷新副本哈希仍会通过。现在数量由配置展开与实际重放分别推导，不依赖计数互相相加自洽。

评价中途落盘：原evaluate_path计算整批结果，第二方法抛出ValueError时第一方法尚未写入CSV；首项异常也缺准确failed_trial。初始红灯5 failed、2 passed（含R3三失败与持久化两失败），日志red.xml/txt完整保留。

新evaluate_path保留旧默认返回，支持on_trial_start/on_stage/on_trial_result。runner先记录准确trial，再保存成功估计，CSV完整行flush后才计提交。意外评价错误不被求解拒收捕获。未提交异常写failed_trial；CSV已提交后状态出错写post_commit_error，completed不倒退且不重复CSV行；summary无在途trial则为null。更新异常事件增加明确failure_stage供runner定位，正常策略事件/评分/数值不变。

run_records对残行/重复ID拒绝，不擅自修复。部分失败保留孤立估计并显式列出。不提供自动恢复或跨文件断电事务保证。

## 测试与程序结果

| 运行 | 实际结果 | 退出码/证据 |
| --- | --- | --- |
| 基线 | 302 passed，65.67s | 0，baseline.xml/txt |
| 修复前反例 | 5 failed、2 passed，31.87s | 1，red.xml/txt；预期暴露缺口 |
| R3绿灯 | 5 passed，32.05s | 0，r3_green.xml |
| 持久化核心 | 33 passed，7.64s | 0，persistence_green.xml |
| 提交边界/审计综合 | 40 passed，69.20s | 0，audit_green.xml |
| 数学与隔离 | 130 passed，12.12s | 0，math.xml |
| 首次全量 | 325 passed，67.98s | 0，full.xml |
| 补齐近轴fixture后最终全量 | **327 passed，152.85s；0失败/错误/跳过** | 0，full_final.xml |

耗时受并发重放、文件读取等影响，不用于Python性能比较。最终新增25项用例，保留原302项，没有删除测试或放宽数学阈值。对CLI挑战runner的变更用实际运行验证，不以pytest数量代替挑战覆盖。

首次打包自检只有一个自引用链接时序误报：CONTINUE指向的final_validation.json当时尚未生成。已修正打包器按解析后的目标识别将生成的两份自引用文件，并检查实际生成；初始FAIL JSON、文本与退出码保存在final_validation_initial.json、finalize_initial.*，没有隐藏或改动实验结果。

### 最终挑战

[最终挑战记录](../../experiments/TRUSTED_BASELINE_20261126_challenges_final/challenges.json)包含26个fault、19个mutation、1个control，全部PASS。故障逐例有真实subprocess.returncode=1、stdout/stderr、触发记录和run级traceback；测试子进程在确认run_active已传播异常后统一以1退出。不是把捕获异常后设置的整数冒充操作系统退出码。

初版单进程挑战与中间mutations_final目录保留为调试证据，不并入最终样本。初版故障的退出通道由捕获异常归一化表示，最终版已替换为实际子进程测量；“失败误差填零”最终只改真实拒收行的误差，避免与伪造失败标签混为一例。两个改进是验收工具细化，没有改研究模型或算法。

最终19类损坏含计数、缺/重行、标签、预算/接收、诊断计采集、缺估计、失败填零、伪造失败、改估计、汇总、partial冒充complete、未知schema及未刷新哈希的字节损坏。除字节控制外都刷新该副本清单；两种检查器均拒绝。原始正式目录不改。

合法控制包括新4行故障fixture、完整legacy小运行、旧正式含拒收/早停及新小网格。没有在这些预定案例中出现漏检或误拒；这不是对所有未知错误的泛化保证，案例不算独立性能repeat。

### 新正常小网格

三配置configs/trusted_baseline_sigma0.1/0.3/0.5.json；2repeat、4策略、预算12/20/30、PARK/TSAI，共144评价行/24路径/621实际尝试，全部144成功，0拒收。每sigma48行/8路径，实际尝试分别204、208、209。

种子为1510000+i/1520000+i/1530000+i/1540000+i（候选/像素噪声/选择/留出，i=0,1）；120候选、8初始化、20留出、63点0.025m板；1280×960、fx=fy900、cx640/cy480、零畸变、实际/预测余量16；其他参数完整落盘。三个sigma的同repeat原始数组逐项一致，观测噪声按ID共享缩放。

这里只做n=2工程链验证；结果中random误差低于其他策略，照实保留，不能据此推翻旧30repeat结果或宣布新胜者。反馈减少尝试也有误差代价，不把成本单列当全面优势。另一次sigma0.3独立进程重复48行，与原运行的配置、路径、估计、CSV、统计、raw数组一致；它不加入144行，也不增加独立repeat。

### 历史兼容与独立核验

W4：720行/120路径/2830尝试，624成功96拒收；四W5每组360行/60路径，312成功48拒收，尝试分别1213/1209/1206/1284。合计2160行/360路径/7742尝试、1872成功288拒收，全部原始路径重放与独立审计PASS。旧code_hashes/artifact_hashes保留，不替换为新源码。

审计不调用evaluate_path、active_summary、summarize、trial_metrics；另算完整计划、前缀、accepted/拒收/评分成本、六指标统计和全部成功估计的齐次留出指标。最大各字段数值差约5.82e-14，分别小于自身单位下1e-9绝对容差；该最大值不是物理精度指标。仍共享底层手眼求解器，不独立复现PnP分支/候选排序，因此与轨迹重放联合使用。

W3正式数据本轮未重放：生产改动限定active执行/记录/验证和新审计，原PnP/像素评价入口未改；完整回归包含R1测试。原R1/W3外审意见只适用于其范围，不替代本轮外审。

## 图表与数据

- [26故障矩阵](fault_matrix.png)：逐例触发、真实退出、已提交行、当前试次、审计结果；对应最终challenges.json。
- [19损坏矩阵](mutation_matrix.png)：重放与独立审计各自拒绝结果。
- [数值审计差异](audit_numeric_differences.png)：按各报告字段绝对容差归一化的诊断，不是精度排名。
- [小网格概览](smoke_overview.png)：失败率、成功组留出RMSE与全体尝试并列，PARK预算30、n=2、无推断CI。

每图同时保存PDF和作图CSV/JSON。已检查主要PNG的标签、单位、分母与版面；零失败不画负失败率。图不代表实机2mm精度，也不代表研究创新。

## 修改文件与可复现入口

修改3个既有生产文件：active_verification.py（R3/schema），active_experiments.py（评价回调/持久化/异常），active_sampling.py（仅异常事件补stage）。新增run_records.py、run_audit.py、audit_active.py、run_validation_suite.py；新增4个测试模块、3个完整config。文档、阶段状态、进度与必要入口更新另存；精确差异/文件清单在最终冻结包。

项目.venv与既有五依赖；没有安装/升级、联网调用、设备连接、系统变更或发布。可复现命令见commands.json；已有输出路径不能复用，示例如下（改my名称）：

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=.venv/my_trusted_full
.\.venv\Scripts\python.exe scripts/run_active.py --config configs/trusted_baseline_sigma0.3.json --output experiments/my_trusted
.\.venv\Scripts\python.exe scripts/verify_active.py --run experiments/my_trusted --report reports/my_trusted_replay.json
.\.venv\Scripts\python.exe scripts/audit_active.py --run experiments/my_trusted --report reports/my_trusted_audit.json
.\.venv\Scripts\python.exe scripts/run_validation_suite.py --output experiments/my_trusted_challenges
```

## 局限、完成线与下一步

完成线以最终核验和阶段账本为准，达到标准开发交付后停止扩展。R3和已证实评价持久化缺陷已开发修复，未决的motion_diagnostics轴组关系未擅改；不声明不存在未知Bug。没有断电/硬杀恢复、跨平台兼容、全面raw种子再生成审计或PnP独立重实现；没有新30repeat性能实验。

下一步交给Claude独立审查本轮的提交边界、schema/失败语义和审计独立性。之后再按单独协议推进粗初值研究，保留其正式研究前审查关卡；本轮没有自动启动GUI、轴覆盖新算法、原因关联补采、真实数据或硬件。所有成果本地保存，无git add/commit/push。

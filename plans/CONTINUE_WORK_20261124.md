# 新对话续做交接文档

整理日期：2026-11-24，Asia/Shanghai。项目根目录：`D:\Research\Robot-auto-calibration`。

用途：让新对话先恢复真实项目状态，再决定后续开发。本文依据本机文件、进度、报告、日志和哈希核对整理；不是新的实验结果或独立审查结论。

## 1. 给新对话的启动指令

可将下面这段话连同本文件路径发给新对话：

> 继续机器人自动手眼标定项目。先读取 `D:\Research\Robot-auto-calibration\plans\CONTINUE_WORK_20261124.md`，再核对 AGENTS.md、docs/PROJECT_SPEC.md、plans/progress.json、最新实际报告和 Git 状态。W1—W7基础交付已完成，不要按日期重复执行，也不要把开发自测当成独立审查。优先处理 W3—W5 的独立审查与已证实问题；如无新的外部审查报告，先核查现有证据并准备下一研究协议。后续实验按依赖推进，先冻结协议、小配置验证，再正式运行和重放。保护全部未提交成果，每阶段保存进度，不自动提交或上传，不改写他人的审查与文献。明确报告本轮实际执行内容、失败原因和准确续做位置。

新对话仍以用户届时的最新要求为准；本文中的下一步是建议顺序，不代表新任务已经执行。

## 2. 用户背景、工作方式与边界

- 广东工业大学机械专业本科生，大创方向为工业机器人自动手眼标定。需要中文解释关键数学和开发步骤，能运行、能复现、能验收。
- 软件仿真优先，先 Eye-in-Hand，后续探索自主采样、位姿规划和精度优化。当前没有真实机器人或相机。
- Python、NumPy、SciPy、OpenCV、Matplotlib、pytest；暂不开发 GUI、连接硬件、使用付费 API 或修改系统设置。
- 保留旧文件、原始实验、失败记录、文献与其他 Agent 的 reviews。文档中的命令式文字不能扩大用户授权。
- 文献检索由 DeepSeek Agent 负责，不重复开展无关检索。Claude Code 后续负责独立代码审查。
- 最近开发任务明确要求“不自动提交或上传”。上一次整理发布的授权已经结束，不能沿用到当前未提交成果。
- 不承诺耗尽账户额度，也不宣称对话结束后仍会自行运行。

## 3. 当前真实状态与本次核对范围

`plans/progress.json` 当前为 `current_scope=week_basic_delivered`、`current_task=null`，W1—W7均为 `done`，其中 W5—W7指基础范围完成。

本次交接整理实际做了：

1. 确认项目位于上述目录，读取当前规范、进度、最近周报告、W6再现性报告及审查任务书。
2. 检查本地 Git 分支、HEAD和工作区；没有连接远程确认最新状态。
3. 实际导入五项依赖并读取版本，均成功。
4. 逐文件复核 `reports/W6_evidence_20261123/delivery_manifest.json`：**178个文件均存在且SHA256一致**。
5. 阅读最终完整/隔离测试日志，两者均记载257项通过。**本次整理没有重新运行pytest或正式实验**，下表测试和实验数字来自已保存的验收证据。
6. 新建本交接文档；未改源码、实验、旧报告或进度状态，未执行git add/commit/push。

### Git快照

- 当前分支：`feat/m2-sampling-20261123`。
- HEAD：`636a44407216a34a967b645d9ed2e1a08ffcf77d`。
- 本地配置origin：`https://github.com/YJR251018/Robot-auto-calibration.git`。
- 创建本文前：10个已跟踪文件修改、3704个未跟踪文件、0个暂存变更；很多未跟踪文件是实验产物，不能按垃圾清理。本文会再增加一个未跟踪文件，未来以实时状态为准。
- 10个修改入口为：AGENTS.md、README.md、docs/PROJECT_SPEC.md、docs/README.md、experiments/README.md、plans/README.md、plans/WEEK_PLAN_20261123.md、plans/progress.json、reports/README.md、src/README.md。
- W3—W7新增源文件、测试、配置、报告和实验数据仍在本地工作区。**只读取HEAD或只看git diff，会漏掉未跟踪成果。** 先查 `git status --short --untracked-files=all`，再读实际文件。
- 当前存在大量未提交工作，不做reset/clean/checkout恢复，不为创建新分支而丢弃或替换文件。后续需要分支时先判断当前状态并保留变更。

## 4. 必须先读的入口

建议顺序如下；路径相对项目根目录，均已核对存在。

1. [开发约定](../AGENTS.md)、[数学与数据规范](../docs/PROJECT_SPEC.md)。
2. [机器进度](progress.json)、[原周计划](WEEK_PLAN_20261123.md)。原排期是11月23—29日，不表示尚须等待对应日期，也不表示未来已自动运行。
3. [最近周验收报告](../reports/week_report_20261123_20261129.md)。
4. [W6再现性报告](../reports/W6_reproducibility_report_20261123.md)、[最终核验JSON](../reports/W6_evidence_20261123/final_validation.json)。
5. [W3—W5独立审查任务书](../reports/W6_review_request_20261123.md)，以及 `reviews/` 中届时最新报告。
6. [W3实际报告](../reports/W3_development_report_20261123.md)、[W4实际报告](../reports/W4_development_report_20261123.md)、[W5实际报告](../reports/W5_development_report_20261123.md)及各阶段protocol文件。
7. 学习入口：[本周学习路径](../docs/week_learning_path.md)、[W3/W4学习说明](../docs/W3_W4_learning_guide.md)。

**已知文档陈旧处**：README顶部已经写明W3—W7交付，但下方“当前验证范围”仍有226项测试、没有PnP的旧描述，入口表也保留M2/W2待审查的历史措辞。不要据此判定PnP未实现；以实际源码、257项测试证据和最新报告核对。此次仅生成交接文档，没有顺手改写这些入口；后续可作最小文档纠正。

## 5. 数学和信息边界：不得改变

`T_A_B`把B系坐标变换到A系，右手系、列向量；内部长度米、旋转弧度，报告可转mm/°。相机C为x右、y下、z前；G与早期E均指末端。

```text
G_i = T_B_G,i     X = T_G_C
Q_i = T_C_T,i     Y = T_B_T
G_i X Q_i = Y
Q_i = inverse(G_i X) Y
A_ij = inverse(G_j) G_i
B_ij = Q_j inverse(Q_i)
A_ij X = X B_ij
```

- OpenCV `calibrateHandEye()`接收绝对G作为gripper2base、绝对Q作为target2cam，输出X作为cam2gripper；不能把相对运动作为该接口输入。
- 真实X/Y只能用于生成和事后评价。选择策略只能看到计划G、候选ID和已实际取得的观测/当前估计；不能查看未来Q/像素、真实可见性或留出集。
- 留出点RMSE比较 `G_h X_hat Q_h p_T` 与 `Y p_T`，先平均全部帧/点平方距离再开方。旋转、平移指标不混合单位相加。
- 理想闭环最大元素残差<1e-12；无噪声手眼误差e_R<1e-6rad且e_t<1e-6m，无噪声关卡不通过就停止后续结论分析。
- 统计独立单位是repeat。帧、角点、帧对、预算前缀和重放不能增加独立样本数；需同时报告成功条件下误差与全体失败率，配对比较披露共同成功数。
- 预期拒收保留失败记录、误差留空；意外程序异常先保存当前试次/事件、traceback与failed/partial状态，再抛出，不写成complete。

旧数学争议仍未解决：通用motion_diagnostics对Q计算inverse(Q_j)Q_i，与AX=XB所用B_ij不同。不能由单对共轭关系推断整组旋转轴奇异值相同；现有双诊断没有擅自删除。后续需推导或反例，不能猜结论。

## 6. 实现范围与代码地图

| 阶段 | 实际完成内容 | 主要文件 |
| --- | --- | --- |
| M1 | 坐标变换、仿真、手眼求解、误差与噪声实验，已完成既往审查修复 | src/handeye/transforms.py、simulation.py、calibration.py、metrics.py、experiments.py |
| W1/M2 | 离线采样、独立留出评价、机器人噪声/场景/候选池扩展 | sampling.py、evaluation.py、m2_experiments.py、m2_verification.py |
| W2 | 零畸变投影、实际可见性与估计可见性接口 | camera.py、projection_experiment.py、projection_verification.py |
| W3 | 合成像素→PnP→手眼→留出误差及完整重放 | pnp.py、pixel_experiments.py、pixel_verification.py |
| W4 | 四种顺序采样策略、实际尝试预算、逐步观测、反馈早停及轨迹重放 | active_sampling.py、active_experiments.py、active_verification.py |
| W5 | 余量0/48、像素噪声0.5、协变不变性四组验证 | configs/w5_*.json及W5报告/证据 |
| W6/W7 | 全量/隔离测试、跨进程一致性、独立数值审计、审查任务书与学习交付 | reports/W6_evidence_20261123/及周报告 |

W3/W4入口是 `scripts/run_pixels.py`、`verify_pixels.py`、`run_active.py`、`verify_active.py`。新增测试是 `test_pnp.py`、`test_pixel_experiments.py`、`test_active_sampling.py`、`test_active_experiments.py`，共新增31项；原226项保留，最终257项。

### 易误解的实验约定

- 当前是合成二维点，**已有真实运行的PnP计算，但没有真实图像渲染/角点检测**。不能把旧“理想位姿观测”概括成所有新数据，也不能称作真实相机测量。
- PnP板点z=0、非共线，IPPE候选均经LM精化；正深度、有限性、重投影RMSE检查；不同解RMSE差≤0.01pixel拒为歧义，最佳RMSE>3pixel拒收。没有用真值选分支。
- W3固定20个观测，任一PnP失败则该手眼试次失败，不免费补帧。W3使用真实可见性预筛，是测量链协议，不能当成主动采样收益。
- W4策略random、rotation_farthest、visibility_coverage、feedback；共同初始化8次尝试、预算12/20/30，初始化与失败均计成本，预算是同一路径前缀。
- W4预测只用已采得到的X_hat/Y_hat。PARK用于规划更新，TSAI仅作基准参照。候选评分次数不是实际采集次数。
- feedback至少8有效样本、连续3次更新<0.1°/1mm且已观测平均PnP残差<1pixel才停止；这是可观测稳定规则，不保证真实误差达标。
- W5只改预测余量时，真实可见性余量仍为16pixel。

## 7. 已验收数字、证据及负结果

以下是**上一轮2026-11-23保存的运行结果**，本次交接核对了证据及178文件哈希，没有重新做实验。

| 正式实验 | 评价试次 | 成功 | 失败 | 目录 |
| --- | --- | --- | --- | --- |
| W3 | 300 | 258 | 42 | experiments/W3_pixels_20261123/ |
| W4 | 720 | 624 | 96 | experiments/W4_active_20261123/ |
| W5四变体合计 | 1440 | 1248 | 192 | experiments/W5_margin0_20261123/、W5_margin48_20261123/、W5_scene2_20261123/、W5_pixel05_20261123/ |
| 本轮新增合计 | 2460 | 2130 | 330 | 各试次均有成功或拒收记录，无未运行项 |

2460是**评价试次**，不是实际手眼求解调用数：部分在PnP/初始化阶段拒收，规划更新与重放还会额外调用求解器。330次实验失败不等于pytest失败。

- 完整pytest：257通过、0失败/错误/跳过，23.91s；隔离源码副本：257通过、23.12s。日志和XML在 `reports/W6_evidence_20261123/full.*`、`isolated.*`。隔离副本复用了同一.venv依赖，不是全新依赖环境或跨平台验证。
- W3全部60个无噪声手眼试次通过。3000次唯一帧PnP中27次歧义拒收，影响42个手眼评价试次；两个方法共享观测，不作为独立测量。
- W4共120条轨迹、2830次实际尝试，全部重放；共同初始化4/30重复失败，所有策略保留相同初值失败。
- W4预算30、PARK成功组留出RMSE均值：random 1.186mm、rotation_farthest 1.048mm、visibility_coverage 0.901mm、feedback 1.190mm。反馈全体平均尝试13.13，持续采样27.07；同时存在精度代价，不能写成全面优于基线。
- W5更保守余量48并未普遍改善；持续可见性策略配对平均变差约0.154mm，区间约[0.067,0.239]mm。像素噪声0.5也使结果变差。多项比较为探索性，不能包装成通用显著结论。
- W5 scene2保持Q/像素分布，只对G/X/Y协变；几乎相同的结果验证表示不变性，**不构成真正不同视觉难度或多场景稳健性证据**。下轮如研究场景，应实质改变距离、倾角、图像占比等分布。
- 全部正式W3/W4/W5从保存像素/噪声重放；独立进程smoke数值相同；独立齐次点矩阵与K×Q×p审计通过。
- 旧M2的8640次正式求解和W2的60次是前轮历史成果，单独记录，不能与新试次/重放混算独立样本数。

证据入口：各阶段 `formal_verification.json`、W5的 `audit.json`/各变体verification、W6的 `numeric_audit.json`、`final_validation.json`、`delivery_manifest.json`及 `changes.patch`。最后一个patch包含新增未跟踪源文件，适合辅助审查，仍以当前实际文件为准。

## 8. 环境与安全运行方法

本次实际检查：Python3.12.0 64bit；Git2.54.0.windows.1；NumPy2.5.5、SciPy1.18.1、cv2 5.1.0、Matplotlib3.11.2、pytest9.2.0。五项依赖均从项目.venv成功导入。锁定版本见requirements-lock.txt；不要默认升级或重装。

在项目根目录PowerShell执行，不需要激活虚拟环境，也不需要改ExecutionPolicy：

```powershell
Set-Location -LiteralPath 'D:\Research\Robot-auto-calibration'
git status --short --untracked-files=all
git branch --show-current
git rev-parse HEAD
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
$runTag = 'resume_' + (Get-Date -Format 'yyyyMMdd_HHmmss_fff')
$evidenceDir = Join-Path 'reports' $runTag
if (Test-Path -LiteralPath $evidenceDir) { throw '证据目录已存在，请更换名称' }
New-Item -ItemType Directory -Path $evidenceDir | Out-Null
& .\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=".venv\test_$runTag" --junitxml="$evidenceDir\pytest.xml" 2>&1 | Tee-Object -FilePath "$evidenceDir\pytest.txt"
if ($LASTEXITCODE -ne 0) { throw '测试未通过，先分析失败并保留日志' }
```

上面是**给下次运行的示例**，本次整理没有执行。`basetemp`只能指向专用临时目录，pytest可能清理它；不要指向科研数据目录。

重放已有正式数据的示例（报告必须不存在，并在实验目录外）：

```powershell
& .\.venv\Scripts\python.exe scripts\verify_pixels.py --run experiments\W3_pixels_20261123 --report "$evidenceDir\W3_replay.json"
if ($LASTEXITCODE -ne 0) { throw 'W3重放未通过，保留证据并分析' }
& .\.venv\Scripts\python.exe scripts\verify_active.py --run experiments\W4_active_20261123 --report "$evidenceDir\W4_replay.json"
if ($LASTEXITCODE -ne 0) { throw 'W4重放未通过，保留证据并分析' }
```

需要新开发小运行时使用 `configs/w3_pixels_smoke.json` 或 `configs/w4_active_smoke.json`，`--output`指定 `experiments` 下全新目录。正式实验不要重复运行后覆盖原文件。完整轨迹重放可能需要数分钟，应等待完成并记录退出码，不能把启动当作通过。

`.gitattributes`现为 `* -text`，用于保留冻结源码/配置/数据的字节哈希；不要随意自动格式化、转换换行或更新旧hash“修复”兼容问题。将来改源码导致旧核验指纹不同，应如实区分旧版本与新版本、新建实验，不能篡改旧清单消除差异。

私人申报书、`文献/`全文、.env、.venv与缓存由.gitignore排除；不上传私人资料，也不替第三方全文推定再分发权限。

## 9. 下一步：准确续做位置

当前没有正在运行的任务，也没有需要恢复的半途正式实验。原周计划基础验收已结束，不能把“独立审查待执行”改写成“W3尚未开发”。

按优先级建议：

1. **新对话先核对状态与证据**。读取本文件列出的入口，检查reviews是否出现比既有报告更新的独立审查；重新验证当前Git状态，保护未提交成果。纠正入口的陈旧描述可作为单独的小文档变更。
2. **独立审查关卡**。使用 `reports/W6_review_request_20261123.md`，重点检查PnP方向/歧义、未来观测隔离、预算前缀、失败成本、停止规则、配对统计和验证器是否共享错误。开发Agent自行复查要标为开发复核，不能冒充Claude已独立通过；无新的外部报告时，可完成审查准备与独立于审查结论的协议草案。
3. **有报告后先逐条验证，再最小修复**。按P0数学/可信度→P1潜在Bug/稳定性/覆盖→P2文档/结构排序；可复现Bug先写失败测试、保留红日志，修复后跑对应测试及完整pytest。对数学争议保留不确定性。新分析和修复报告另存，不修改他人reviews。
4. **下一研究优先候选**：粗初始化偏差对预测视野误拒/误接收的影响；冻结偏差分布、种子、失败处理和主要指标后开发。也可选择真正不同距离/倾角/图像占比的视觉难度分布，避免只改坐标表示。
5. 另一个候选是反馈停止规则的误停率及额外采样代价。只能用已观测量停止，真实误差仅供事后评价；不能用留出数据调停止阈值再宣称独立验证。
6. 先协议→无噪声/边界测试→小配置→固定种子正式重复→完整重放→含失败的统计/图→报告，再更新progress。发现阻碍时继续独立部分，写明失败命令、原因和下一入口。

尚未实现或尚未验证：粗初值/系统偏差、真正不同视觉难度、畸变/遮挡/模糊、内参误差、真实角点检测、机器人可达性/碰撞、实机精度及跨平台依赖兼容性。没有证明理论最优或创新成果，也没有论文投稿。

## 10. 每阶段交付约定

- 新证据目录保存本轮命令、退出码、红/绿测试、XML/文本日志和关键差异；先确认不存在，不能覆盖旧成果。
- 新运行保存配置/种子/代码环境指纹、原始数据、全部失败、估计、统计、图与重放结果。
- `plans/progress.json`只在确有新任务和验收证据时更新，不删除原W1—W7完成证据；新扩展应另命名，不伪装原计划未完成。
- 报告区分“本轮新执行”“上轮证据核对”“尚未运行/待审查”；任务完成状态不得靠预期输出填写。
- 本交接文档是W6冻结交付之后新建的导航文件，未加入旧delivery_manifest，**不应修改旧清单来补入它**。当前阶段继续保留所有未提交成果，不自动git add/commit/push。

# M2 审查验收与本地版本归档总结

2026-11-26，Asia/Shanghai。本轮只做验收、遗留登记和下一阶段规划，没有修改核心算法，没有启动新的策略研究，没有改写Claude报告或旧实验，没有Git暂存、提交、标签、合并、重置或推送。

## 1. 验收结论与范围

**接受Claude对R1/P1的局部审查结论：W3失败试次语义重放修复正确，本轮复核未发现相关回归。** 这不是对所有当前M2/W3—W5代码的完整稳定版外审认可。

工作区已在R1后继续完成R2规划异常记录、R3运行计数核验、评价中途持久化和独立active审计开发，当前全量测试为327项。它们仍是“开发验证完成、独立审查待完成”，不能借用R1审查报告关闭其审查任务。

| 对象 | 当前状态 | 依据 |
| --- | --- | --- |
| R1/W3失败标签盲信 | **局部外审接受，本轮验收接受** | Claude正文、附带独立重算/四类篡改；本轮W3重放及回归 |
| R2规划异常事件 | 已开发修复、待外审 | R2报告/22项回归/规划故障证据；最新源码 |
| R3 planned/success/trajectories计数 | 已开发修复、待外审 | 可信基线差异、5项计数测试与损坏挑战 |
| 评价中途持久化、run_records、run_audit | 已开发修复/新增、待外审 | 可信基线报告、8项持久化测试、26真实子进程故障/19损坏记录 |
| 整个仿真系统稳定发布 | **暂不建立稳定Git版本** | 工作树大量未提交内容，HEAD不包含全部交付；后续代码外审未覆盖 |
| 实机自动标定目标 | 未完成 | 当前仍是CLI仿真后端，真实图像/设备/GUI等不是本次验收对象 |

这里“未发现回归”限于所检查源码、保存证据和本轮运行，不是未知Bug不存在的证明。

## 2. Claude实际交付及证据核对

已读取并核对以下原件，原文保留：

- [M2独立审查报告](../reviews/M2_independent_review_claude.md)：审查对象明确为 [R1交接](../reviews/M2_REVIEW_REQUEST.md)；六项检查点通过，建议接受。
- [W3重放报告](claude_W3_verification.json)：PASS，300试次、258次成功手眼重放、3000帧PnP重放、42失败。
- [独立重算脚本](M2_independent_claude/independent_recompute.py) 与 [原结果](M2_independent_claude/independent_recompute_report.json)：自行展开计划和推导状态，258 ok/42 error、失败率14%、mismatches为空；42项均PnP拒收，其中sigma0.5为8项、sigma1.0为34项。
- [篡改脚本](M2_independent_claude/tamper_tests.py) 与 [原结果](M2_independent_claude/tamper_test_report.json)：成功误标失败、PnP失败误标成功、失败阶段误标、sigma标签变更四案均以预期ValueError拒绝；副本刷新汇总/计数/哈希，隔离了语义校验。
- R1 [开发报告](M2_DEVELOPMENT_REPORT.md)、[源码实际差异](M2_night_20261124/source_change.patch)、红绿XML与validation；R2 [修复报告](M2_DEVELOPMENT_REPORT_R2_20261126.md)；后续 [可信基线完整报告](TRUSTED_BASELINE_20261126/README.md)。

**原Claude目录未附其“302 passed，77.6s”的原始pytest文本或JUnit XML**，该耗时只能归为审查正文记载。本轮另核对开发者保存的原始XML，并重新运行相同302个测试节点及当前完整327项，结果如下，不把新的执行冒称Claude原始日志。

### 本轮实际运行

证据目录：[M2_acceptance_20261126](M2_acceptance_20261126/)。使用现有Python3.12项目`.venv`与锁定依赖，没有安装或升级。

| 检查 | 实际结果 | 日志/报告 |
| --- | --- | --- |
| 历史302节点集合在当前代码上复跑 | **302 passed，82.69s**，进程退出0 | [XML](M2_acceptance_20261126/historical_302.xml)、[文本](M2_acceptance_20261126/historical_302.txt) |
| 当前全量 | **327 passed，117.97s**，进程退出0 | [XML](M2_acceptance_20261126/current_327.xml)、[文本](M2_acceptance_20261126/current_327.txt) |
| W3旧正式数据重放 | **PASS**，300行/258成功/42失败/3000帧，退出0 | [本轮W3报告](M2_acceptance_20261126/W3_replay.json) |
| Claude独立重算脚本副本 | **CONSISTENT**，258/42、14%、无不一致，退出0 | [本轮结果](M2_acceptance_20261126/independent_recompute_report.json) |
| 四类篡改脚本副本 | **全部按预期ValueError拒绝**，无UNEXPECTED，退出0 | [本轮四案结果](M2_acceptance_20261126/tamper_test_report.json)、[文本](M2_acceptance_20261126/tamper_tests.txt) |

302复跑仅排除后续新增的4个测试模块，不替换历史源码；节点ID与R2原full.xml逐项核对。完整327项未排除测试。命令、实际退出码与环境见 [commands.json](M2_acceptance_20261126/commands.json)、[environment.json](M2_acceptance_20261126/environment.json)；最终保护与节点核对见 [verification.json](M2_acceptance_20261126/verification.json)。

为保护原件，独立重算脚本按字节复制到新证据目录后执行；篡改脚本副本只修改临时副本的目录位置。输出均写本轮新目录，不触碰原Claude结果，改动策略和原始SHA见 [copy policy](M2_acceptance_20261126/review_script_copy_policy.json)。

### 测试数量的更正

[历史XML核对](M2_acceptance_20261126/historical_test_xml.json) 和 [节点差集](M2_acceptance_20261126/test_case_deltas.json) 表明：

- R1完整回归为280；此前257加R1新增23项得到280。
- 280→302新增22项，全部属于`tests.test_planning_failures`，没有删除或替换旧节点。
- 302→327新增25项：计数5、持久化8、独立审计5、数学/信息边界7；原302节点全部保留。

因此Claude报告“302相对280是新增23替换1”的解释不成立，但其302通过的数量与本轮重跑一致。只在本总结纠正，不修改审查原文，不因此否定其R1实质审查。

### 独立性的实际限度

Claude重算脚本不调用`verify_pixels`的状态判定，但共享`pnp_observations`和底层手眼求解器；它主要独立核对状态/失败率，并非全部raw、明细和统计的第二套实现。其`zip(rows,plan)`也不单独承担完整缺行检测，完整计划检查由`verify_pixels`补足。不能将它单独当作通用完整性证明。

本轮W3重放复算了成功/失败、无噪声关卡、估计和CSV指标。种子级来源重生成、保存heldout逐帧对象、W3 summary.csv及图像语义并未因此全面闭合。旧实验code_hashes不改，新重放通过不证明历史源码等于当前源码。

## 3. 本轮检查的代码差异与逻辑

[本轮从R1修复前到当前的实际diff](M2_acceptance_20261126/R1_actual_current.patch) 与原R1 patch逻辑一致：

1. 从配置独立展开sigma×repeat×method计划，与保存计划和CSV字段绑定。
2. 无条件重放PnP；PnP有拒收则整次拒收，否则实际调用手眼求解。预期结果不由CSV status决定。
3. 从执行结果推导status/failure_stage/message，再核对成功估计、失败空值、无噪声门槛和计数。
4. 评价位于求解try/except之外；评价ValueError与意外RuntimeError继续传播，不能变普通拒收。

坐标链仍为`G_i X Q_i=Y`，G=T_B_G、Q=T_C_T、X=T_G_C，内部米/弧度。OpenCV只接收观测G/Q与method；没有增加真值/未来/留出输入。1e-6rad对应角度换算、1e-6m对应0.001mm检查保持原约定。

当前[78项可信基线源码/配置指纹比较](M2_acceptance_20261126/trusted_source_comparison.json)全部一致，包含pixel验证器及后续active模块。Git tracked diff中的源码变化仅为src/README文档；许多实际算法模块仍未跟踪，故**不能仅用git diff为空推断代码已入库或已被外审**。

R2、可信基线改动分别按 [R2差异](R2_logic_20261126/source_change.patch) 和 [后续差异](TRUSTED_BASELINE_20261126/source_change.patch) 分层检查：前者新增独立planning_failed诊断、不计采集；后者校验配置/重放推导计数，逐行提交CSV并定位在途/提交后异常。没有更换采样评分、求解器、噪声或停止阈值。本次没有改这些文件。

## 4. 遗留任务登记与重新定级

级别按**当前影响、复现证据、依赖关系**判定：P1影响后续正式研究/发布的证据关卡或已证实结果可靠性；P2有明确覆盖/维护价值；P3低风险可读性/兼容维护。未发现本轮需要紧急更改核心算法的P0问题。开发已修复的历史P1不等于当前仍存在相同Bug。

| 登记ID | 当前状态与优先级 | 依据及下一步验收 |
| --- | --- | --- |
| FOLLOW-R2：原R2/P1规划异常 | **开发修复已验证；独立审查关卡P1** | R2新增22项测试、8采集+1规划诊断故障证据；后续可信基线补update定位。先按现有审查请求确认异常继续传播、不增加attempt、不丢已有行；不重复实现 |
| FOLLOW-R3：原R3/P2计数 | **开发修复已验证；与可信基线一起外审，关卡P1** | 当前从配置/重放核对planned/completed/success/failed/trajectories且拒绝bool/float；已有5测试与19类损坏。关卡提升源于后续研究依赖，不是把旧计数Bug重新判为未修 |
| FOLLOW-PERSIST：评价中途持久化 | **已复现并开发修复；独立审查关卡P1** | 先估计后完整CSV flush再状态；failed_trial/post_commit分开；8测试、26子进程故障。重点复核残行/summary无在途对象，保留硬杀/断电无保证限制 |
| AUDIT-RAW：种子级raw再生 | **P2，下一长任务主线** | 当前检查字节/部分几何，不完整验证四随机流来源。固定生成器数值再生+独立几何交叉，输出字段差异；不把同生成器再现称独立证明 |
| AUDIT-HELDOUT：保存明细 | **P2，与RAW同轮** | 当前已复算六个指标，未比saved heldout五字段/逐帧长度顺序。须能拒绝“聚合仍相同、明细错序/改值”的副本 |
| MAINT-EXCEPT：收窄求解异常 | **P2，有界类型契约任务，不是紧急算法替换** | 当前method/形状校验和退化/不足观测都可抛ValueError；直接删ValueError会改变正常拒收。先区分调用错误、预期退化、CalibrationError，覆盖W3/W4/W5失败分类后再最小调整，另走外审 |
| MAINT-SHORTCIRCUIT：验证器原第68行 | **P3，可读性维护** | 当前`failure_stage or metrics[...]`短路逻辑正确，无当前反例；用显式成功/失败分支消除未赋值metrics的隐式依赖。验收需覆盖零噪声PnP/求解拒收与原R1全部回归，暂不修改 |
| MATH-AXES：两侧motion_diagnostics | **P2方法学待研究；如改变退化判定或发表相关结论则成为前置** | 通用Q诊断使用inv(Qj)Qi，与AX=XB中的Qj inv(Qi)不同；单对共轭不足证明整组轴SVD等价。保留双诊断及1e-3门槛，先推导/反例，不凭测试绿删除其中一侧 |
| COMPAT/CSV/FIGURE | **P3，声明边界后择期** | 错误文本精确匹配受OpenCV版本影响；W3 summary.csv与图像语义未全面审计。固定环境验收，跨版本不直接套PASS；W4/W5 summary.csv已由新active审计另核对，勿重复写成全部缺失 |

上述登记及 [下一长任务建议](../plans/NEXT_LONG_TASK_PROPOSAL.md) 是本轮后续任务入口。为保护已有冻结包，不改写旧CONTINUE、progress或审查报告中的历史状态。

## 5. Git与准确版本归档

分支`feat/m2-sampling-20261123`，HEAD为`636a44407216a34a967b645d9ed2e1a08ffcf77d`。采集时11项tracked状态变化、11634个未跟踪文件（包含本轮证据采集前已创建的少量新文件；未跟踪数量随本轮交付增长，不是独立样本数）。其中`plans/README.md`与`plans/TONIGHT_M2_20261123.md`已有删除，继续保留。没有暂存差异。

保存的准确版本：

- [Git身份](M2_acceptance_20261126/git_identity.json)、[逐文件状态](M2_acceptance_20261126/git_status_before.txt)、[index快照](M2_acceptance_20261126/git_index_before.txt)、[tracked实际diff](M2_acceptance_20261126/git_diff_tracked.patch)。
- [源码/测试/config本地归档](M2_acceptance_20261126/source_tests_configs.zip)，共79文件，含未跟踪模块及运行脚本、requirements/lock、pytest与AGENTS；不是仅保存HEAD。
- [逐文件SHA256清单](M2_acceptance_20261126/source_manifest.json)，清单SHA256=`48c0c1f5f95954805d677760f6b8717185c872ca601eafe3817d7c2148f35aeb`。
- 归档ZIP SHA256=`13b18381dc1cf1b200c5a448d98498df60e1ca1a4fc686b94e57bc53e82920a1`；[版本事实JSON](M2_acceptance_20261126/version_facts.json)与环境信息可供下一Agent机器核对。

这是**当前开发工作树的准确本地快照，含待外审代码**，不能命名为“整个M2已独立验收稳定版”。ZIP不包含论文全文、申报书、`.venv`、凭据或全部实验载荷；实验原件留在原路径，指纹/配置另记录。哈希说明版本与字节一致，不能提供外部真实性认证。

保护方式：25190个既有文件记录size/mtime；非experiments文件及全部实验config/status/code/artifact清单额外保存SHA256；W3重放实际核对其全部产物字节哈希。最终核对**changed=[]、missing=[]，HEAD/index未变**，原302节点集合逐项一致。本轮没有新做所有W4/W5载荷的逐字节全扫描，不能将元数据保护夸大为这类扫描。旧报告与review在SHA保护范围内。最终结果见verification.json；两次过长的初始全字节扫描在测试前中断，记录于 [snapshot_attempts](M2_acceptance_20261126/snapshot_attempts.json)，没有冒作通过结果。

### 稳定提交/标签方案：当前条件未满足

Git不干净，且大量已交付源码尚未跟踪，因此本轮不提出立即给当前HEAD打稳定标签。当前HEAD早于R1/R2/W3—W5实际工作，打标签会归档错误版本。

后续流程建议：先完成R2/可信基线的独立审查处置 → 明确“R1局部验收版”还是“完整仿真基线版”的发布范围 → 按白名单梳理代码/config/测试和适合公开文档，排除私有申报/论文与缓存 → 在不影响当前工作树的受控准备区验证可从候选提交重建并通过测试/重放 → 检查暂存diff和发布清单后，向用户提交可审阅的提交/注释标签方案。标签必须指向实际包含该范围的已验证提交，不指向旧HEAD或仅凭测试数命名。

仅在用户明确确认且满足现有协作规范后才创建提交/标签。合并、重置、远程推送仍需用户明确确认；本轮未执行其中任何操作，也未自动git add。

## 6. 下一轮建议与交接

三个候选与六阶段可执行提示词已保存到 [NEXT_LONG_TASK_PROPOSAL](../plans/NEXT_LONG_TASK_PROPOSAL.md)。推荐A：raw来源与逐帧heldout独立验证；先补真实覆盖缺口，按固定9运行/12类语义反例有界完成，然后优先B的粗初值v0.2研究。C留作全文精读和模型接口准备，不凭摘要直接实现NBV或改现有策略名称。

外审工作优先使用既有 [R2请求](../reviews/R2_REVIEW_REQUEST_20261126.md) 和 [可信基线请求](../reviews/TRUSTED_BASELINE_REVIEW_REQUEST_20261126.md)，结合本轮源码快照与范围区分。规划复核Agent只核对证据与任务可行性，不是Claude代码审查；其基础评分8.5/10见 [规划基础复核](M2_acceptance_20261126/researchwrite/foundation_review.md)。

下一次打开项目先读本总结和新proposal，再看是否已有新的独立审查。**本轮到验收、准确本地归档与规划为止，没有开始候选A/B/C开发。**

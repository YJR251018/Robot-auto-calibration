# M2 开发报告：R2规划异常与需求核对

日期：2026-11-26（Asia/Shanghai）。开发自审与本地执行，外部独立审查仍待进行。按之前约定只选R2一项主要修复，配套测试、需求核对和学习/交接文档。

## 开发前实际状态

M1/M2、W2投影、W3像素/PnP、W4有限预算采样、W5基础消融、W6/W7交付已完成。11月24日R1修复后保存完整280测试通过、新W3 smoke及旧W3正式重放证据；这是本轮开始时读取的历史证据，未重复记成今晚执行。

R2规划失败缺少当前决策事件、R3状态计数核验遗漏仍未修复；评价中途持久化风险尚未确认；旧运动诊断关系争议保留。粗初值只有内部草案，GUI、真实图像入口和硬件尚未实现。reviews仍只有既有M1外审以及开发者交接请求，没有新的M2/W2/W3—W5独立审查结果。

分支 `feat/m2-sampling-20261123`，HEAD `636a44407216a34a967b645d9ed2e1a08ffcf77d`。原有11个已跟踪状态变化，包括 `plans/README.md`、`plans/TONIGHT_M2_20261123.md` 删除，以及大量未跟踪成果。保留这些状态，在当前交接分支实施最小修改；没有新建/切换分支、恢复删除、暂存/提交/上传。

## 选定任务与验收

R2/P1直接关系到实验可解释性：候选规划失败发生在observer之前，需要记录失败位置和已有状态，同时保持实际预算不变。

验收：四种策略在首次及后续规划故障/中断时可记录；已有采集和前一批评价行保留；8次采集后失败不算第9次；异常原样传播，run标failed/planning；正常路径兼容；完整pytest、旧W4/W5重放及独立计数通过。

## 修复内容与逻辑自查

`run_active_path`仅在choose_next周围新增异常边界，构造planning_failed/v1：attempts_used、next_attempt、null候选、剩余/已接收ID、最后估计和异常类型/消息。它没有observation或attempt，不追加到正常返回序列；on_event写出后继续抛出，不换种子或补拍。

`run_active`回调立即持久化并flush，更新failed的planning位置上下文；外层沿用原traceback与异常传播。`evaluate_path`拒绝包含失败决策的路径，避免某个较小预算切片隐藏整条路径已异常。`verify_active`原有入口已拒绝非complete，本轮不改其正常重放代码。

预算取采集序列前缀；初始化、不可见及PnP拒收照旧计成本。当前路径规划失败后不产生完整评价；之前写入的CSV/估计保留。没有实现失败恢复或把partial计为完整运行。

数学方向、米/弧度、PnP规则、选点评分、求解器、反馈停止阈值和统计定义均未改变。策略仍只接收计划G与既有估计，故障日志不增加真值或未来观测输入。磁盘/回调自身失败仍可能妨碍落盘，本轮没有提供事务保证。

## 需求核对的结果

已逐项对照申报摘录、当前用户目标、规范与src/scripts，形成 [需求和验收对照](../plans/REQUIREMENTS_AND_ACCEPTANCE_20261126.md)。主要差距：

1. 当前rotation_farthest实现SO(3)姿态最大最小距离，申报描述的是共同坐标系的旋转轴线覆盖。实际构造纯绕z轴的0/0.1/0.5/1rad位姿，候选分数0.4/0.9rad却仍单轴退化，不能将姿态分数大当作轴覆盖充分。现有算法符合自己的启发式定义，本轮未将其改成另一算法。
2. 当前feedback含新观测更新和稳定性停止，没有真实模糊/遮挡检测，也没有按失效原因执行专门复拍/替代候选策略。
3. 当前产物为CLI仿真后端。真实图像/位姿配对入口、内参与畸变处理、GUI运行流程、可达性和硬件均未实现。随机仿真不能标作人工实采；仿真/重投影误差不能证明实机2mm准确度。

建议分为仿真软件版、半自动真实数据版、自动硬件扩展三层。原申报含实采承诺，第一层完成不自动等同正式全部结题；这是开发范围建议，未擅自修改正式要求。

## 实际测试和程序运行

| 项目 | 结果 | 退出码 | 证据（R2_logic_20261126下） |
| --- | --- | --- | --- |
| 新22项对原实现 | 20 failed、2 passed，6.44s | 1，预期红灯 | red.txt/xml |
| 修复后定向 | 36 passed，9.41s | 0 | green.txt/xml |
| 完整回归 | **302 passed，33.72s；0 failed/error/skipped** | 0 | full.txt/xml |
| 独立故障运行 | 第二repeat第9次采集前失败，前2行评价保留 | 1，有意注入 | fault_run.txt，experiments/R2_planning_fault_20261126 |
| 故障字段/需求反例审计 | PASS；9日志行=8采集+1诊断 | 0 | fault_and_requirements.json |
| 新W4 smoke | complete；48行成功、8路径、211次尝试；重放PASS | 0/0 | smoke.txt、smoke_replay.json |
| 旧W4正式重放 | PASS；720行、624成功/96拒收、120路径、2830尝试 | 0 | W4_formal_replay.json |
| 旧W5 margin0重放 | PASS；360行、60路径、1213尝试 | 0 | W5_margin0_replay.json |
| 旧W5 margin48重放 | PASS；360行、60路径、1209尝试 | 0 | W5_margin48_replay.json |
| 旧W5 scene2重放 | PASS；360行、60路径、1206尝试 | 0 | W5_scene2_replay.json |
| 旧W5 pixel05重放 | PASS；360行、60路径、1284尝试 | 0 | W5_pixel05_replay.json |
| 正常预算/统计独立解析 | 6运行/2208行/368路径全部PASS | 0 | budget_audit.json |

四W5每组312成功、48拒收。旧W4/W5合计2160评价行、1872成功、288拒收、360路径、7742次实际尝试。新smoke另列，重放和候选评分不增加独立科研重复数。W3生产路径不依赖本轮改动，未重新跑其正式重放；完整测试包含R1回归。

独立计数脚本只用标准库解析JSONL/CSV，核对尝试/接收/拒收、评分次数、各组repeat分母，以及六指标成功组均值与样本SD，不导入evaluate_path/active_summary。它是开发交叉核验，未全面复算分位数、配对bootstrap或证明全部数学独立。

## 运行条件与关键命令

所有运行使用项目.venv（Windows/Python3.12及现有锁定依赖），设置PYTHONDONTWRITEBYTECODE=1、PYTHONIOENCODING=utf8、MPLCONFIGDIR为项目内缓存。没有安装/升级软件、调用付费API或连接设备。

```powershell
.\.venv\Scripts\python.exe -W error -m pytest tests/test_planning_failures.py -q -p no:cacheprovider --basetemp=.venv/R2_red_20261126 --junitxml=reports/R2_logic_20261126/red.xml
.\.venv\Scripts\python.exe -W error -m pytest tests/test_planning_failures.py tests/test_active_sampling.py tests/test_active_experiments.py -q -p no:cacheprovider --basetemp=.venv/R2_green_20261126 --junitxml=reports/R2_logic_20261126/green.xml
.\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=.venv/R2_full_20261126 --junitxml=reports/R2_logic_20261126/full.xml
.\.venv\Scripts\python.exe -W error reports/R2_logic_20261126/run_fault_probe.py
.\.venv\Scripts\python.exe -W error reports/R2_logic_20261126/check_fault_and_requirements.py
.\.venv\Scripts\python.exe -W error scripts/run_active.py --config configs/w4_active_smoke.json --output experiments/R2_active_smoke_20261126
.\.venv\Scripts\python.exe -W error scripts/verify_active.py --run experiments/R2_active_smoke_20261126 --report reports/R2_logic_20261126/smoke_replay.json
.\.venv\Scripts\python.exe -W error scripts/verify_active.py --run experiments/W4_active_20261123 --report reports/R2_logic_20261126/W4_formal_replay.json
.\.venv\Scripts\python.exe -W error reports/R2_logic_20261126/audit_budgets.py
```

四W5分别用同一verify_active入口、对应旧目录及全新报告名。完整参数与实际退出码在commands.json；上述路径已存在，复跑需换新目录/报告，不能覆盖证据。

新smoke沿用configs/w4_active_smoke.json：2repeat、120候选、共同初始化8次、预算12/20/30、四策略、PARK/TSAI、像素sigma0.3pixel、预测/实际余量16pixel；候选/噪声/选择/留出种子为910000+i/920000+i/930000+i/940000+i，i=0,1。沿用63点、1280×960、fx=fy=900pixel、零畸变。内部m/rad，评价mm/°。

有意故障配置仅将预算改为12、策略改为random；计划4行，repeat0完成2行后，repeat1在规划调用计数5时失败。配置及原始数据实际落盘，未编造或替换失败结果。这是工程验收，不是新的性能研究或正式研究重复。

## 文件清单和保护

生产源码只改active_sampling.py与active_experiments.py；新增tests/test_planning_failures.py。新增事件说明docs/planning_failure_events.md、需求矩阵、学习指南、本报告及R2审查请求。更新progress与CONTINUE_WORK_NEXT，改前副本保存在证据目录。

新实验目录为R2_active_smoke_20261126、R2_planning_fault_20261126；其余证据均在reports/R2_logic_20261126。16917个既有保护文件的哈希/差异、原有删除、HEAD/index、链接与新运行清单检查见validation.json。旧W4/W5内容及其代码指纹/产物哈希不更新；代码变化由新版本证据说明。

最终保护核对PASS：16913个既有文件逐字节不变，仅预定的2个生产源码和2个计划/进度文件变化，无既有文件丢失；原有两处删除、HEAD和index均保持。新文档链接与新smoke清单也全部通过。

## 遗留与下一步

R2完成开发验收；R3仍待修复。下一项按单任务方式补齐verify_active的planned/success/trajectories语义核验，红绿后回归与重放。随后有界验证评价中途持久化问题，再进行基础版本冻结与独立审查处置。

未开展GUI、真实图像导入、轴覆盖算法、原因关联补采、粗初值正式实验或硬件。已知数学争议和外部独立审查状态不因302测试通过而变为完成。续做入口：[CONTINUE_WORK_NEXT](../plans/CONTINUE_WORK_NEXT.md)；学习入口：[R2指南](M2_LEARNING_GUIDE_R2_20261126.md)；审查交接：[R2请求](../reviews/R2_REVIEW_REQUEST_20261126.md)。

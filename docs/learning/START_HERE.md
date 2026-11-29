# 机器人自动手眼标定：学习入口

> 适用对象：第一次系统接触本项目的机械专业本科生。  
> 当前证据日期：2026-11-28。当前工作区完整测试为 **327 passed**；这是软件测试数，不是真实机器人实验次数。

## 先判断项目做到哪一步

本项目已经完成一条可复现的**软件仿真链**：

```text
机器人计划位姿 G
       │
       ├─ 位姿级仿真 ──> 理想/带噪 Q ──> 手眼求解 X
       │
       └─ 板点投影 ──> 合成像素 ──> PnP估计 Q ──> 手眼求解 X
                                      │
                                      └─ 有限预算顺序采样与停止

事后评价：真值误差 + 独立留出板点误差 + 失败率
可信性：哈希 + 重放验证 + 独立审计 + 故障/损坏挑战
```

已经有 M1/M2、W2—W5 的代码和合成实验，也完成了 W6/W7 的基础复现与学习交付。尚未实现真实图像角点检测、机器人可达性/碰撞、硬件运动、时间同步和实机精度验证；因此目前不能说“自动手眼标定系统已经实机完成”。

## 推荐阅读顺序

1. 先读本文件，知道入口和边界。
2. 读 [系统学习手册](ROBOT_CALIBRATION_LEARNING_MANUAL.md) 第 1—3 章，掌握坐标方向、齐次变换和 AX=XB。
3. 按 [七天学习计划](SEVEN_DAY_STUDY_PLAN.md) 每天完成一个小任务。
4. 读 [老师提问训练](ADVISOR_QA.md)，先口头回答，再查看推荐答案。
5. 准备本周汇报时只读 [本期周报](../../reports/WEEKLY_RESEARCH_REPORT.md) 和 [5分钟讲稿](../../reports/WEEKLY_PRESENTATION_SCRIPT.md)。
6. 后续周次主题见 [分期汇报索引](../../reports/weekly/README.md)，不要把所有成果一次讲完。

## 四个必须先记住的矩阵

| 记号 | 方向 | 含义 |
| --- | --- | --- |
| \(G_i=T_{B\_G,i}\) | G→B | 第 i 次机器人末端在基座中的位姿 |
| \(X=T_{G\_C}\) | C→G | 待求的相机到末端固定变换 |
| \(Q_i=T_{C\_T,i}\) | T→C | 第 i 帧标定板相对相机位姿，通常来自 PnP |
| \(Y=T_{B\_T}\) | T→B | 固定标定板在基座中的位姿 |

本项目统一规定 `T_A_B` 把 B 系坐标变到 A 系。固定板约束是：

\[
G_iXQ_i=Y.
\]

从右往左读：板点先由 T 到 C，再到 G，最后到 B。

## 第一次运行什么

在项目根目录 PowerShell 执行：

```powershell
Set-Location D:\Research\Robot-auto-calibration
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"

# 先跑两个教学相关测试文件
.\.venv\Scripts\python.exe -W error -m pytest tests/test_transforms.py tests/test_pnp.py -q -p no:cacheprovider --basetemp=.venv/learning-first-test

# 再核验已经保存的 W3 正式实验；报告名必须使用新的
.\.venv\Scripts\python.exe scripts/verify_pixels.py --run experiments/W3_pixels_20261123 --report reports/my_W3_learning_replay.json
```

这些命令只运行软件和合成数据，不会控制机器人。不要把 `--basetemp` 指向 `experiments/`，不要覆盖已有实验目录或核验报告。

## 怎样看一个实验目录

以 `experiments/W3_pixels_20261123/` 为例：

1. `config.json`：实验前固定的参数。
2. `trial_plan.json`：计划执行的全部试次。
3. `raw/`：生成的候选、理想像素、基础噪声和真值，只供生成或事后评价。
4. `frames/`：逐帧 PnP 候选、状态和残差。
5. `estimates/`：成功试次的手眼估计。
6. `trials.csv`：逐试次状态、误差、失败阶段。
7. `summary.json/csv`：成功条件下统计和失败计数。
8. `run_status.json`：运行是否完整、计划/完成/成功/失败数。
9. `artifact_hashes.json`：文件字节是否变化；它不能单独证明数据语义正确。

读结果时必须同时看误差和失败率。`repeat` 才是独立重复单位；角点、帧、帧对、预算前缀和重放次数都不能冒充独立样本。

## 文件夹整理后的导航

本轮采用“**增加入口，不移动证据**”的整理方式：

| 目录 | 现在应放什么 | 说明 |
| --- | --- | --- |
| `docs/learning/` | 系统手册、问答、学习计划、学习入口 | 本科生从这里开始 |
| `reports/weekly/` | 分期汇报索引与后续周次规划 | 当前周报仍按任务要求放在 `reports/` 根目录 |
| `src/handeye/` | 数学、仿真、PnP、采样、评价代码 | 不在整理中移动 |
| `tests/` | 自动测试 | 测试数不等于实验数 |
| `experiments/` | 原始运行产物 | 原路径参与哈希和重放，保持不动 |
| `reports/` | 开发、修复、验收、当前周报 | 历史报告保留原名以维持引用 |
| `reviews/` | Claude 等独立审查 | 不改写他人审查 |
| `plans/` | 计划、协议、进度与续做位置 | 计划不等于已完成证据 |
| `文献/`、`research_output/` | 原始文献与整理结果 | 与代码证据分开 |

根目录的任务说明、申报书和科研数据均保留。大范围移动旧实验或报告会破坏现有链接、哈希清单和复现命令，因此这次不做破坏性重排。

## 每次向老师汇报前的三项自检

- 能否画出 `T → C → G → B`，并解释每个下标？
- 能否区分“测试通过”“合成实验完成”“本人已经复现”“实机验证完成”？
- 能否指出当前结论不能外推到哪里？

如果其中任何一项答不上来，就在汇报中说“代码已由 AI 辅助实现并通过测试，我正在按学习计划复现”，不要声称已经独立掌握。

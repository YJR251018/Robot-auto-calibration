# 机器人自动手眼标定

广东工业大学机械专业本科生大创项目。先用 Python/OpenCV 研究 Eye-in-Hand 仿真，再研究采样、视野和标定精度。

**最新本地交付（2026-11-26）**：[可信开发基线报告](reports/TRUSTED_BASELINE_20261126/README.md)与[本科生笔记](docs/TRUSTED_BASELINE_LEARNING_20261126.md)。R3及评价持久化已修复，327项测试通过，故障/损坏挑战和新旧数据核验见报告；本轮新增代码待独立审查。[最新续做位置](plans/TRUSTED_BASELINE_CONTINUE_20261126.md)。

2026-11-29整理发布入口：[清理与发布检查](reports/RELEASE_20261129.md)、[M2局部验收总结](reports/M2_ACCEPTANCE_SUMMARY.md)、[下一长任务建议](plans/NEXT_LONG_TASK_PROPOSAL.md)、[本科生学习入口](docs/learning/START_HERE.md)。本次保存开发成果，不表示R2及可信基线已经通过独立审查。

当前已完成 **M1/M2、W2投影、W3合成像素与PnP、W4有限预算采样、W5基础消融及W6/W7再现性与学习交付**。先读 [周验收报告](reports/week_report_20261123_20261129.md) 和 [学习路径](docs/week_learning_path.md)。独立审查与高级扩展待继续；当前没有GUI或机器人硬件控制。

## 从这里开始

| 入口 | 用途 |
| --- | --- |
| [本轮交付报告](reports/week_report_20261123_20261129.md) | W1—W7基础交付、测试与结果限制 |
| [文档导航](docs/README.md) | 坐标规范与本科生学习材料 |
| [实验索引](experiments/README.md) | 正式实验、复现与开发小实验的位置 |
| [报告索引](reports/README.md) | 开发、修复、核验和历史证据 |
| [周计划](plans/WEEK_PLAN_20261123.md) / [实际进度](plans/progress.json) | 后续任务与可续做位置 |
| [既有独立审查](reviews/second_review.md) / [W3—W5审查任务书](reports/W6_review_request_20261123.md) | Claude 对 M1 修复的第二轮审查；M2/W2及W3—W5独立审查尚待完成 |

## 安装与运行

以下命令在项目根目录 PowerShell 执行。已有 `.venv` 时直接使用，无需重新创建或激活。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe -W error -m pytest -q -p no:cacheprovider --basetemp=_drafts/my_check/pytest -o tmp_path_retention_policy=all -o tmp_path_retention_count=100000
.\.venv\Scripts\python.exe scripts\run_m2.py --config configs\m2_smoke.json --output experiments\M2_my_smoke
.\.venv\Scripts\python.exe scripts\verify_m2.py --run experiments\M2_my_smoke --report reports\M2_my_verification.json
```

实验输出目录和核验报告必须不存在，重复运行请换名字；核验报告放在实验目录外。`basetemp` 会用于测试临时文件，只能指定专用临时目录。五项直接依赖是 NumPy、SciPy、opencv-python、Matplotlib、pytest；锁定版本见 requirements-lock.txt。本机验证环境为 Windows/Python 3.12，其他环境尚未作兼容性保证。

## 当前验证范围

- W6保存的完整及隔离源码测试均为257项通过；证据见[再现性报告](reports/W6_reproducibility_report_20261123.md)。这是2026-11-23保存的结果，最新续做核验另存新报告。
- M2 主实验与三个扩展合计 8640 次正式求解，W2 另有 60 次；全部成功并完成原始观测重放。各设置共享配对种子，重放不增加独立重复数。
- W2 有 3600 个几何候选，1941 个满足当前可见性规则。预测无错判的验证使用理想训练，不能外推到像素噪声或粗初值。
- W3—W5共2460个正式评价试次，2130成功、330拒收；全部从保存观测重放，详见周验收报告。评价试次、内部求解调用和独立重复数不可混算。
- 当前数据为理想位姿/合成二维投影点，已实现并运行PnP；没有真实图像角点检测、可达性、碰撞或实机精度验证。启发式收益和研究假设不等于创新性成果。

## 目录

```text
src/handeye/      数学、仿真、求解、采样、评价、投影、PnP、顺序采样
tests/           自动测试
scripts/         实验运行与核验 CLI
configs/         冻结实验配置
examples/        基础教学例子
docs/            当前规范、学习材料及 history 历史记录
plans/           任务书、周计划、进度；archive 为旧任务书
experiments/     原始数据、估计、统计、图和完整性清单
reports/         开发报告、修复记录及证据
reviews/         他人的独立审查产物
research_output/ 文献整理成果
```

坐标统一采用 `T_A_B`：B→A，右手系、列向量、内部米/弧度，详见 [PROJECT_SPEC](docs/PROJECT_SPEC.md)。旧初始化说明和旧任务书已归档至 docs/history 与 plans/archive；科研数据保持原路径以保留复现关系。

公开 Git 仓库包含代码、配置、报告与合成实验数据。私人申报书、提取的申报文本、下载论文全文、虚拟环境和缓存只保留本机，由 .gitignore 排除。项目尚未声明开源许可证，不为第三方材料推定再分发权限。

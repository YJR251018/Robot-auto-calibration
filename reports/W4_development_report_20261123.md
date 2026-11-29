# W4有限预算顺序采样验收报告

日期2026-11-23。正式协议先冻结，未调整W3阈值；本轮未提交/上传。

## 实际完成

active_sampling.py实现只见计划G与已采观测的策略；active_experiments.py封装测量端、逐次路径和分预算评价；active_verification.py完整重放全部评分/观测/估计与停止。CLI为run_active.py、verify_active.py。

策略/集成新增11项，完整254项通过(22.31秒)。新增意外observer异常测试先失败，随后最小修复为落盘当前事件再抛出；红灯/绿灯证据在W4_evidence_20261123。

## 正式结果

计划720个评价试次，624成功、96失败、未运行0；120条轨迹、2830次实际尝试全部重放核验。每策略共同初始化失败4/30重复，所有失败保留，不换种子。内部PARK更新与PnP重放不是新增独立试次。

| 策略 | 预算 | 成功/30(PARK) | 成功留出RMSE均值mm | 全体尝试均值 | 成功组尝试均值 |
| --- | --- | --- | --- | --- | --- |
| random | 12 | 26/30 | 2.259414 | 11.467 | 12.000 |
| random | 20 | 26/30 | 1.705514 | 18.400 | 20.000 |
| random | 30 | 26/30 | 1.186352 | 27.067 | 30.000 |
| rotation_farthest | 12 | 26/30 | 1.747315 | 11.467 | 12.000 |
| rotation_farthest | 20 | 26/30 | 1.210885 | 18.400 | 20.000 |
| rotation_farthest | 30 | 26/30 | 1.047752 | 27.067 | 30.000 |
| visibility_coverage | 12 | 26/30 | 1.425150 | 11.467 | 12.000 |
| visibility_coverage | 20 | 26/30 | 1.101722 | 18.400 | 20.000 |
| visibility_coverage | 30 | 26/30 | 0.901045 | 27.067 | 30.000 |
| feedback | 12 | 26/30 | 1.428435 | 11.400 | 11.923 |
| feedback | 20 | 26/30 | 1.190169 | 13.133 | 13.923 |
| feedback | 30 | 26/30 | 1.190169 | 13.133 | 13.923 |

全体平均尝试包含提前初始化失败，因此同时列出成功组尝试数，避免把早失败当作采样节省。

预算30下visibility_coverage成功组均值约0.901mm，feedback约1.190mm。反馈通过已观测参数稳定性减少实际尝试，但误差更高，保留这个明确的精度/成本取舍；不宣称补采/早停必然更好。

## 信息边界与公平性

初始化ID0…7、候选/像素噪声/留出/预算共用；PnP拒收和不可见计入尝试。策略评分只用G、已采Q和估计，未来测量经observer调用才揭示。预测检查四角，实际检查63点；预测余量与真实测量余量分开。各预算为同一路径前缀，非独立重复。

## 实际运行与复现

```powershell
.\.venv\Scripts\python.exe -W error scripts/run_active.py --config configs/w4_active_smoke.json --output experiments/W4_active_smoke_20261123
.\.venv\Scripts\python.exe -W error scripts/verify_active.py --run experiments/W4_active_smoke_20261123 --report reports/W4_evidence_20261123/smoke_verification.json
.\.venv\Scripts\python.exe -W error scripts/run_active.py --config configs/w4_active_v0_1.json --output experiments/W4_active_20261123
.\.venv\Scripts\python.exe -W error scripts/verify_active.py --run experiments/W4_active_20261123 --report reports/W4_evidence_20261123/formal_verification.json
```

上述为本轮实际新目录命令，再次复现应换新名字。开发48评价/8路径与正式分开；正式720评价/120路径全部核验。输出raw、paths/*.jsonl、估计、CSV/JSON、三类PNG/PDF、哈希和运行状态。

## 局限与待研究

停止稳定性是启发式，不使用或保证真实误差；初始化失败造成条件性样本限制。没有机器人可达性、碰撞、真实角点检测和硬件耗时；实际尝试数是仿真成本代理。

下一步W5对预测余量/像素噪声作预设单因素消融；scene2仅作协变性验证而非独立视觉难度证明。W6需要再现性审计和新的Claude任务；尚未执行Claude独立审查。

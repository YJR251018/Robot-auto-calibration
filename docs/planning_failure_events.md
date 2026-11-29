# 顺序采样中的规划失败事件

版本：planning_failed/v1；2026-11-26。只新增异常诊断事件，不迁移旧实验、不改正常采集事件的字段。

## 事件与采集的区别

`run_active_path` 正常返回的 `events` 仍是一条实际采集序列。初始化、不可见和 PnP 拒收都属于已经调用 observer 的采集尝试，计入预算。候选评分抛出异常时，observer 尚未被调用，因此只有失败决策，没有新采集。

规划异常通过 `on_event` 记录一条带类型/版本的事件，随后原样抛出；函数不会返回完整路径。默认 `on_event=None` 的纯函数调用只传播异常，持久化由调用者负责。

```json
{
  "event_type": "planning_failed",
  "event_schema_version": 1,
  "acquisition_attempted": false,
  "attempts_used": 8,
  "next_attempt": 9,
  "candidate_id": null,
  "strategy": "random",
  "selection_seed": 930001,
  "accepted_ids": [0, 1, 2, 3, 4, 5, 6, 7],
  "remaining_ids": [8, 9],
  "stable_updates": 0,
  "x_est": null,
  "y_est": null,
  "error": {"type": "RuntimeError", "message": "example"}
}
```

上面仅为结构示意：实际候选集合必须完整保存，x_est/y_est 是最后一次成功更新的4×4矩阵，不能照抄示例中的缩短集合或 null。日志不包含未来观测、真实 X/Y 或实际可见性标签。

| 字段 | 含义 |
| --- | --- |
| attempts_used | 当前路径中已经实际尝试的次数，包括失败采集 |
| next_attempt | 规划原本要服务的下一次采集序号，尚未发生 |
| candidate_id | null：没有成功完成候选决策并进入采集 |
| accepted_ids | 实际接收的样本，不包含不可见/PnP拒收样本 |
| remaining_ids | 未尝试过的候选，已经失败采集的ID也不能放回 |
| x_est/y_est/stable_updates | 来自已有观测的规划状态快照 |
| error | 原异常的类名与消息；完整调用栈保存在run级traceback.txt |

诊断事件没有 `attempt`、`observation`，避免被误认为一次采集。`event_schema_version` 只定义该诊断事件版本；不是把旧 W4 产物统一升级成新schema。无 `event_type` 的旧采集事件继续按原契约读取。

## 持久化与失败状态

`run_active` 的 persist 回调把事件写入当前 `paths/*.jsonl` 并 flush；规划失败时将阶段设为 planning，在 current 中记录 repeat/strategy、attempts_used、next_attempt、candidate_id 和路径文件。外层保存 failed 状态与 traceback 后继续抛出。

不产生当前路径的成功状态，不生成完整汇总或产物清单。之前已经写入的路径、估计与 CSV 行保留。没有自动续跑、免费重试或更换种子。

```mermaid
flowchart LR
    A[已有观测和估计] --> B[规划下一候选]
    B -->|成功| C[调用 observer]
    C --> D[尝试成本加一]
    B -->|异常或中断| E[写 planning_failed]
    E --> F[保存 failed 和 traceback 后抛出]
```

## 预算与验证器

正常路径的每预算前缀仍由采集序列取前 budget 项。异常决策不追加到正常返回的 events；`evaluate_path` 也显式拒绝任何包含 planning_failed 的路径，即使失败事件处于某个小预算切片之外。

`verify_active` 已在入口拒绝 status!=complete，因此失败运行不会被当作完整科研结果重放；本轮未改其正常路径重放实现。失败日志由独立字段计数检查器验收，不宣称提供了完整的失败运行重放/恢复功能。

未来 GUI 必须先读 run_status，再区分采集与诊断事件。日志行数不能直接当尝试数，null候选不能绘制为有效位姿。若磁盘或回调本身写入失败，持久化可能不完整；本轮没有增加事务或磁盘恢复机制。

## 实际验收入口

- 测试：`tests/test_planning_failures.py`，22项。
- 故障运行：`experiments/R2_planning_fault_20261126/`。
- 独立计数及姿态/轴覆盖反例：`reports/R2_logic_20261126/fault_and_requirements.json`。
- 开发结果：[R2报告](../reports/M2_DEVELOPMENT_REPORT_R2_20261126.md)。

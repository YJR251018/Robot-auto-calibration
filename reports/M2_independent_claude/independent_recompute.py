"""M2 独立审查：不复用 verify_pixels 判定逻辑，独立重算 W3 每行状态与失败率。

仅共享底层原语（PnP 求解、手眼求解、配置结构）；状态判定、失败阶段分类、
失败率统计均由本脚本独立实现，用于检查开发实现与开发测试是否共享同一错误。
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

import numpy as np
from handeye.calibration import CalibrationError, calibrate_hand_eye
from handeye.pixel_experiments import PixelConfig, pnp_observations


def independent_verdicts(folder):
    """独立推导每个试次应有的状态；返回 {trial_id: (status, stage)} 与计数。"""
    folder = Path(folder)
    config = PixelConfig.from_dict(json.loads((folder / 'config.json').read_text(encoding='utf-8')))
    plan = [dict(trial_id=f'sigma{sigma:g}_{r:03d}_{method}', sigma=float(sigma), repeat=r, method=method)
            for sigma in config.pixel_sigmas for r in range(config.repeats) for method in config.methods]
    raw_sets = {}
    for r in range(config.repeats):
        with np.load(folder / f'raw/repeat_{r:03d}.npz', allow_pickle=False) as a:
            raw_sets[r] = {k: a[k] for k in a.files}
    verdicts = {}
    pnp_cache = {}
    for trial in plan:
        sigma, r, method = trial['sigma'], trial['repeat'], trial['method']
        raw = raw_sets[r]
        key = (sigma, r)
        if key not in pnp_cache:
            # 独立重放 PnP：失败帧存在即整次拒收（自己的判定，不读 CSV/帧 JSON 标签）
            q, frames = pnp_observations(raw, raw['ids'], sigma, config.camera, config.policy)
            pnp_cache[key] = (q, any(f['status'] != 'ok' for f in frames))
        q, any_pnp_fail = pnp_cache[key]
        if any_pnp_fail:
            verdicts[trial['trial_id']] = ('error', 'pnp')
            continue
        try:
            calibrate_hand_eye(raw['g'][raw['ids']], q, method=method)
        except (CalibrationError, ValueError):
            verdicts[trial['trial_id']] = ('error', 'solve')
        except Exception as exc:  # 意外错误必须暴露，不得归类为预期拒收
            verdicts[trial['trial_id']] = ('UNEXPECTED', f'{type(exc).__name__}: {exc}')
        else:
            verdicts[trial['trial_id']] = ('ok', '')
    return plan, verdicts


def main():
    folder = Path(sys.argv[1]).resolve()
    plan, verdicts = independent_verdicts(folder)
    with (folder / 'trials.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    status = json.loads((folder / 'run_status.json').read_text(encoding='utf-8'))

    mismatches = []
    for row, trial in zip(rows, plan):
        v_status, v_stage = verdicts[trial['trial_id']]
        if v_status == 'UNEXPECTED':
            mismatches.append((trial['trial_id'], 'UNEXPECTED', v_stage))
        elif row['status'] != v_status or (v_status == 'error' and row['failure_stage'] != v_stage):
            mismatches.append((trial['trial_id'], f"csv={row['status']}/{row['failure_stage']}", f"independent={v_status}/{v_stage}"))

    mine = Counter(v[0] for v in verdicts.values())
    csv_counts = Counter(r['status'] for r in rows)
    report = {
        'trials': len(rows),
        'independent_counts': dict(mine),
        'csv_counts': dict(csv_counts),
        'run_status_claims': {'success': status.get('success'), 'failed': status.get('failed'),
                              'completed': status.get('completed'), 'planned': status.get('planned')},
        'independent_failure_rate': mine.get('error', 0) / len(rows),
        'csv_failure_rate': csv_counts.get('error', 0) / len(rows),
        'mismatches': mismatches,
        'verdict': 'CONSISTENT' if not mismatches and mine.get('ok', 0) == status.get('success')
                   and mine.get('error', 0) == status.get('failed') else 'MISMATCH',
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    out = Path(__file__).parent / 'independent_recompute_report.json'
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    sys.exit(0 if report['verdict'] == 'CONSISTENT' else 1)


if __name__ == '__main__':
    main()

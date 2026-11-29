"""M2 独立审查：在真实 W3 数据副本上做标签篡改，验证修复后的验证器必须拒绝。

每个案例：篡改 trials.csv → 同步刷新 summary/run_status/artifact_hashes
（模拟"完整性检查被合法更新"的最强绕过情形）→ 运行 verify_pixels，预期 ValueError。
"""
import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from handeye.m2_experiments import METRICS, digest, summarize, write_json
from handeye.pixel_verification import verify_pixels

SRC = ROOT / 'experiments/W3_pixels_20261123'


def read(folder, name):
    return json.loads((folder / name).read_text(encoding='utf-8'))


def rows_of(folder):
    with (folder / 'trials.csv').open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def save_and_refresh(folder, rows):
    with (folder / 'trials.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = summarize(rows)
    for s in summary:
        s['pixel_sigma'] = float(s['condition'][5:])
    write_json(folder / 'summary.json', summary)
    status = read(folder, 'run_status.json')
    status.update(success=sum(r['status'] == 'ok' for r in rows),
                  failed=sum(r['status'] != 'ok' for r in rows))
    write_json(folder / 'run_status.json', status)
    write_json(folder / 'artifact_hashes.json', {
        p.relative_to(folder).as_posix(): digest(p)
        for p in folder.rglob('*') if p.is_file() and p.name != 'artifact_hashes.json'})


CASES = {}


def case(name):
    def deco(fn):
        CASES[name] = fn
        return fn
    return deco


@case('A_success_mislabelled_as_solve_error')
def case_a(rows):
    row = next(r for r in rows if r['status'] == 'ok' and r['sigma'] == '1.0')
    row.update(status='error', failure_stage='solve',
               message='CalibrationError: fabricated', estimate_file='')
    row.update({m: '' for m in METRICS})
    return row['trial_id']


@case('B_pnp_failure_mislabelled_as_ok')
def case_b(rows):
    row = next(r for r in rows if r['status'] == 'error')
    row.update(status='ok', failure_stage='', message='',
               estimate_file=f"estimates/{row['trial_id']}.json")
    row.update({m: '0.1' for m in METRICS})
    return row['trial_id']


@case('C_pnp_stage_mislabelled_as_solve')
def case_c(rows):
    row = next(r for r in rows if r['status'] == 'error')
    row.update(failure_stage='solve', message='CalibrationError: fabricated')
    return row['trial_id']


@case('D_sigma_label_swapped')
def case_d(rows):
    row = next(r for r in rows if r['sigma'] == '0.5')
    row['sigma'] = '0.3'
    row['condition'] = 'sigma0.3'
    return row['trial_id']


def main():
    results = {}
    for name, mutate in CASES.items():
        with tempfile.TemporaryDirectory(dir=ROOT / 'reports/M2_acceptance_20261126/tamper_workspace') as tmp:
            folder = Path(shutil.copytree(SRC, Path(tmp) / 'run'))
            rows = rows_of(folder)
            tampered = mutate(rows)
            save_and_refresh(folder, rows)
            try:
                out = verify_pixels(folder)
            except ValueError as exc:
                results[name] = {'tampered_trial': tampered, 'rejected': True, 'reason': str(exc)[:120]}
            except Exception as exc:
                results[name] = {'tampered_trial': tampered, 'rejected': True,
                                 'reason': f'UNEXPECTED {type(exc).__name__}: {exc}'[:120]}
            else:
                results[name] = {'tampered_trial': tampered, 'rejected': False, 'result': out}
    print(json.dumps(results, ensure_ascii=False, indent=2))
    out_path = Path(__file__).parent / 'tamper_test_report.json'
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    ok = all(v['rejected'] and 'UNEXPECTED' not in v['reason'] for v in results.values())
    print('ALL_REJECTED_AS_VALUEERROR:', ok)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()

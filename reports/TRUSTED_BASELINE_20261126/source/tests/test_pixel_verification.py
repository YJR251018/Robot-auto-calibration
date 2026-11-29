"""W3重放契约：结果标签不能决定是否重新求解。"""
import csv
import json
from pathlib import Path
import shutil

import pytest

import handeye.pixel_experiments as pixel
import handeye.pixel_verification as verification
from handeye.calibration import CalibrationError
from handeye.m2_experiments import METRICS, digest, summarize, write_json


def config():
    return pixel.PixelConfig(
        repeats=2, candidate_count=60, sample_count=8, holdout_count=5,
        seed_start=710000, noise_seed=720000, selection_seed=730000,
        holdout_seed=740000, pixel_sigmas=(0., .3, 10.), methods=('PARK',))


@pytest.fixture(scope='module')
def saved_run(tmp_path_factory):
    folder = tmp_path_factory.mktemp('pixel_verification') / 'run'
    status = pixel.run_pixels(config(), folder)
    assert status['success'] == 4 and status['failed'] == 2
    return folder


@pytest.fixture
def run_copy(saved_run, tmp_path):
    return Path(shutil.copytree(saved_run, tmp_path / 'run'))


def read(folder, name):
    return json.loads((folder / name).read_text(encoding='utf-8'))


def rows_of(folder):
    with (folder / 'trials.csv').open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def refresh(folder):
    # 更新副本清单以单独检验语义一致性，不是数字签名测试。
    write_json(folder / 'artifact_hashes.json', {
        path.relative_to(folder).as_posix(): digest(path)
        for path in folder.rglob('*')
        if path.is_file() and path.name != 'artifact_hashes.json'})


def save_rows(folder, rows):
    with (folder / 'trials.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = summarize(rows)
    for item in summary:
        item['pixel_sigma'] = float(item['condition'][5:])
    write_json(folder / 'summary.json', summary)
    status = read(folder, 'run_status.json')
    status.update(success=sum(row['status'] == 'ok' for row in rows),
                  failed=sum(row['status'] != 'ok' for row in rows))
    write_json(folder / 'run_status.json', status)
    refresh(folder)


def test_real_pnp_rejections_replay(saved_run):
    result = verification.verify_pixels(saved_run)
    assert result['trials'] == 6 and result['failed_trials'] == 2
    assert result['replayed_solves'] == 4
    assert result['replayed_pnp_frames'] == 48


@pytest.mark.parametrize('sigma', ['0.0', '0.3'])
def test_fabricated_solver_rejection_is_rejected(run_copy, sigma):
    rows = rows_of(run_copy)
    row = next(row for row in rows if row['sigma'] == sigma)
    row.update(status='error', failure_stage='solve',
               message='CalibrationError: fabricated rejection', estimate_file='')
    row.update({metric: '' for metric in METRICS})
    save_rows(run_copy, rows)
    with pytest.raises(ValueError, match='状态|无噪声'):
        verification.verify_pixels(run_copy)


@pytest.mark.parametrize('field,value', [
    ('status', 'unknown'), ('failure_stage', 'solve'),
    ('estimate_file', 'estimates/nonexistent.json'), ('message', 'fake reason')])
def test_failed_trial_contract_is_checked(run_copy, field, value):
    rows = rows_of(run_copy)
    row = next(row for row in rows if row['status'] == 'error')
    row[field] = value
    save_rows(run_copy, rows)
    with pytest.raises(ValueError):
        verification.verify_pixels(run_copy)


def test_failed_trial_cannot_be_relabelled_success(run_copy):
    rows = rows_of(run_copy)
    row = next(row for row in rows if row['status'] == 'error')
    row.update(status='ok', failure_stage='', message='',
               estimate_file='estimates/nonexistent.json')
    row.update({metric: '0.1' for metric in METRICS})
    save_rows(run_copy, rows)
    with pytest.raises(ValueError, match='状态'):
        verification.verify_pixels(run_copy)


@pytest.mark.parametrize('field,value', [
    ('sigma', '0.3'), ('method', 'TSAI'), ('repeat', '1'),
    ('condition', 'sigma0.3'), ('strategy', 'other'), ('n_samples', '7'),
    ('frame_file', 'frames/sigma0.3_000.json')])
def test_trial_is_bound_to_config_plan(run_copy, field, value):
    rows = rows_of(run_copy)
    rows[0][field] = value
    save_rows(run_copy, rows)
    with pytest.raises(ValueError):
        verification.verify_pixels(run_copy)


def test_jointly_truncated_plan_and_csv_are_rejected(run_copy):
    rows = rows_of(run_copy)[:-1]
    write_json(run_copy / 'trial_plan.json', read(run_copy, 'trial_plan.json')[:-1])
    status = read(run_copy, 'run_status.json')
    status.update(completed=len(rows), planned=len(rows))
    write_json(run_copy / 'run_status.json', status)
    save_rows(run_copy, rows)
    with pytest.raises(ValueError, match='计划'):
        verification.verify_pixels(run_copy)


def test_baseline_claim_does_not_bypass_geometric_gate(saved_run, monkeypatch):
    original = verification.pose_error
    def wrong_pose(*args):
        error = original(*args)
        # 帧日志仍使用原误差；只有关卡所用弧度/米被故障注入。
        from types import SimpleNamespace
        return SimpleNamespace(rotation_deg=error.rotation_deg,
                               translation_mm=error.translation_mm,
                               rotation_rad=2e-6, translation_m=0.)
    monkeypatch.setattr(verification, 'pose_error', wrong_pose)
    with pytest.raises(ValueError, match='无噪声PnP'):
        verification.verify_pixels(saved_run)


def test_baseline_handeye_gate_is_recomputed(saved_run, monkeypatch):
    original = verification.trial_metrics
    def wrong_metrics(*args):
        metrics, held = original(*args)
        metrics['translation_error_mm'] = .002
        return metrics, held
    monkeypatch.setattr(verification, 'trial_metrics', wrong_metrics)
    with pytest.raises(ValueError, match='无噪声手眼'):
        verification.verify_pixels(saved_run)


def test_baseline_gate_artifact_is_checked(run_copy):
    write_json(run_copy / 'baseline_gate.json', {'passed': False, 'trials': 2})
    refresh(run_copy)
    with pytest.raises(ValueError, match='关卡'):
        verification.verify_pixels(run_copy)


@pytest.mark.parametrize('exception', [CalibrationError, ValueError])
def test_expected_solver_rejection_is_replayed(tmp_path, monkeypatch, exception):
    original = pixel.calibrate_hand_eye
    calls = []
    def reject_third(*args, **kwargs):
        calls.append(1)
        if len(calls) == 3:
            raise exception('deterministic rejection')
        return original(*args, **kwargs)
    monkeypatch.setattr(pixel, 'calibrate_hand_eye', reject_third)
    monkeypatch.setattr(verification, 'calibrate_hand_eye', reject_third)
    folder = tmp_path / 'solver_failure'
    status = pixel.run_pixels(config(), folder)
    assert status['failed'] == 3
    calls.clear()
    result = verification.verify_pixels(folder)
    assert result['failed_trials'] == 3 and len(calls) == 4


def test_unexpected_solver_error_is_not_treated_as_rejection(saved_run, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError('unexpected replay failure')
    monkeypatch.setattr(verification, 'calibrate_hand_eye', fail)
    with pytest.raises(RuntimeError, match='unexpected replay failure'):
        verification.verify_pixels(saved_run)


def test_evaluation_valueerror_is_not_a_solver_rejection(saved_run, monkeypatch):
    def fail(*args, **kwargs):
        raise ValueError('unexpected evaluation failure')
    monkeypatch.setattr(verification, 'trial_metrics', fail)
    with pytest.raises(ValueError, match='unexpected evaluation failure'):
        verification.verify_pixels(saved_run)

"""Contract probes for developer review; expected to expose current gaps.

Only disposable copies under pytest basetemp are changed.
"""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from handeye import active_sampling
from handeye.camera import Camera
from handeye.simulation import generate_dataset
from handeye.active_verification import verify_active
from handeye.pixel_verification import verify_pixels
from handeye.m2_experiments import METRICS, summarize


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def refresh_hashes(folder):
    # Consistency probe, not a cryptographic authenticity test.
    save(folder / 'artifact_hashes.json', {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob('*') if p.is_file() and p.name != 'artifact_hashes.json'
    })


def test_planning_exception_records_failed_decision(monkeypatch):
    data = generate_dataset(35, seed=12)
    saved = []
    def observer(i):
        return dict(status='ok', q=data.t_c_t[i].tolist(), rmse_px=0., reason='')
    def fail(*args, **kwargs):
        raise RuntimeError('injected planning error')
    monkeypatch.setattr(active_sampling, 'choose_next', fail)
    with pytest.raises(RuntimeError, match='injected planning error'):
        active_sampling.run_active_path(data.t_b_g, observer, strategy='random', seed=1,
                                        camera=Camera(), on_event=saved.append)
    assert len(saved) == 9, 'Eight completed attempts survive, but failed planning event is absent'


def test_active_verifier_rejects_inconsistent_status(tmp_path):
    folder = tmp_path / 'active'
    shutil.copytree(ROOT / 'experiments/W4_active_smoke_20261123', folder)
    status = json.loads((folder / 'run_status.json').read_text(encoding='utf-8'))
    status.update(planned=999999, success=999999, trajectories=999999)
    save(folder / 'run_status.json', status)
    refresh_hashes(folder)
    with pytest.raises(ValueError):
        verify_active(folder)


def test_pixel_verifier_rejects_fabricated_failed_trial(tmp_path):
    folder = tmp_path / 'pixels'
    shutil.copytree(ROOT / 'experiments/W3_pixels_smoke_20261123', folder)
    path = folder / 'trials.csv'
    with path.open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    row = next(r for r in rows if r['status'] == 'ok')
    row.update(status='error', failure_stage='solve', message='fabricated solver rejection', estimate_file='')
    row.update({key: '' for key in METRICS})
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = summarize(rows)
    for entry in summary:
        entry['pixel_sigma'] = float(entry['condition'][5:])
    save(folder / 'summary.json', summary)
    status = json.loads((folder / 'run_status.json').read_text(encoding='utf-8'))
    status['success'] -= 1
    status['failed'] += 1
    save(folder / 'run_status.json', status)
    refresh_hashes(folder)
    with pytest.raises(ValueError):
        verify_pixels(folder)

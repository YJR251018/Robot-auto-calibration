"""评价在第二个方法出错，第一项计算结果必须已经提交。"""
import csv,json
import pytest
import handeye.active_experiments as active
from handeye.pixel_experiments import PixelConfig

def small():
    return active.ActiveConfig(base=PixelConfig(repeats=2,seed_start=910000,noise_seed=920000,
        selection_seed=930000,holdout_seed=940000),strategies=('random',),budgets=(12,))

@pytest.mark.parametrize('call',[1,2])
def test_evaluation_error_keeps_committed_rows(tmp_path,monkeypatch,call):
    original=active.trial_metrics; calls=0
    def fail(*args,**kwargs):
        nonlocal calls
        calls+=1
        if calls==call: raise ValueError('injected evaluation failure')
        return original(*args,**kwargs)
    monkeypatch.setattr(active,'trial_metrics',fail)
    folder=tmp_path/'run'
    with pytest.raises(ValueError,match='injected evaluation failure'):
        active.run_active(small(),folder)
    rows=[]
    if (folder/'trials.csv').exists():
        with (folder/'trials.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    assert len(rows)==call-1
    status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
    assert status['status']=='failed' and status['completed']==call-1
    record=json.loads((folder/'failed_trial.json').read_text(encoding='utf-8'))
    assert record['trial_id']==f'random_000_B12_{("PARK","TSAI")[call-1]}'
    assert record['stage']=='evaluate' and record['error']['type']=='ValueError'
    assert record['committed'] is False

@pytest.mark.parametrize('boundary,expected',[('estimate',0),('csv_before',0),('csv_after',1),('status',1),('summary',4)])
def test_commit_boundaries(tmp_path,monkeypatch,boundary,expected):
    from handeye import run_records
    original_append=run_records.append_trial
    def fail(*args,**kwargs): raise RuntimeError('boundary '+boundary)
    if boundary=='estimate': monkeypatch.setattr(run_records,'write_estimate',fail)
    if boundary=='csv_before': monkeypatch.setattr(run_records,'append_trial',fail)
    if boundary=='csv_after':
        def append_then_fail(*args):
            original_append(*args); fail()
        monkeypatch.setattr(run_records,'append_trial',append_then_fail)
    if boundary=='status': monkeypatch.setattr(run_records,'write_running_status',fail)
    if boundary=='summary': monkeypatch.setattr(active,'active_summary',fail)
    folder=tmp_path/'run'
    with pytest.raises(RuntimeError,match='boundary'): active.run_active(small(),folder)
    status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
    assert status['completed']==expected and status['status']=='failed'
    assert len(run_records.read_trials(folder))==expected
    if boundary in ('csv_after','status'):
        assert not (folder/'failed_trial.json').exists()
        post=json.loads((folder/'post_commit_error.json').read_text(encoding='utf-8'))
        assert post['committed'] is True and post['trial_id']=='random_000_B12_PARK'
    if boundary=='summary':
        assert status['current_trial'] is None and status['failed_trial'] is None
        assert not (folder/'failed_trial.json').exists()

def test_partial_csv_is_reported_without_repair(tmp_path,monkeypatch):
    from handeye import run_records
    def partial(folder,row):
        (folder/'trials.csv').write_text('trial_id,status\nunclosed',encoding='utf-8')
        raise RuntimeError('partial write')
    monkeypatch.setattr(run_records,'append_trial',partial)
    folder=tmp_path/'run'
    with pytest.raises(RuntimeError): active.run_active(small(),folder)
    status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
    assert status['persistence_errors'] and status['status']=='failed'
    assert (folder/'trials.csv').read_text(encoding='utf-8').endswith('unclosed')

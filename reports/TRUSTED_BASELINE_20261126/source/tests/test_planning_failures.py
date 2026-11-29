"""规划错误必须可定位，且未执行的采集不能增加预算成本。"""
from dataclasses import replace
import csv
import json

import pytest

import handeye.active_sampling as sampling
from handeye.active_experiments import ActiveConfig,evaluate_path,run_active
from handeye.active_verification import verify_active
from handeye.camera import Camera
from handeye.pixel_experiments import PixelConfig,make_pixel_data
from handeye.simulation import generate_dataset


@pytest.fixture(scope='module')
def ideal_data():
    return generate_dataset(35,seed=12)


def small():
    return ActiveConfig(base=PixelConfig(repeats=2,seed_start=910000,noise_seed=920000,
        selection_seed=930000,holdout_seed=940000),budgets=(12,),strategies=('random',))


@pytest.mark.parametrize('strategy',sampling.ACTIVE_STRATEGIES)
@pytest.mark.parametrize('fail_on',[1,3])
@pytest.mark.parametrize('exception',[RuntimeError,KeyboardInterrupt])
def test_failed_decision_is_not_an_attempt(ideal_data,monkeypatch,strategy,fail_on,exception):
    saved=[]; acquired=[]; decisions=0; original=sampling.choose_next
    def choose(*args,**kwargs):
        nonlocal decisions
        decisions+=1
        if decisions==fail_on:
            raise exception('injected planning failure')
        return original(*args,**kwargs)
    def observer(candidate):
        acquired.append(candidate)
        return dict(status='ok',q=ideal_data.t_c_t[candidate].tolist(),rmse_px=0.,reason='')
    monkeypatch.setattr(sampling,'choose_next',choose)
    with pytest.raises(exception,match='injected planning failure'):
        sampling.run_active_path(ideal_data.t_b_g,observer,strategy=strategy,seed=1,
            camera=Camera(),max_attempts=14,on_event=saved.append)
    attempts=8+fail_on-1
    assert len(acquired)==attempts and len(saved)==attempts+1
    failure=saved[-1]
    assert failure['event_type']=='planning_failed' and failure['event_schema_version']==1
    assert failure['acquisition_attempted'] is False and failure['candidate_id'] is None
    assert failure['attempts_used']==attempts and failure['next_attempt']==attempts+1
    assert 'attempt' not in failure and 'observation' not in failure
    assert failure['accepted_ids']==acquired
    assert failure['remaining_ids']==sorted(set(range(35))-set(acquired))
    assert failure['strategy']==strategy and failure['selection_seed']==1
    assert failure['error']==dict(type=exception.__name__,message='injected planning failure')
    assert failure['x_est']==saved[-2]['x_est'] and failure['y_est']==saved[-2]['y_est']
    assert failure['stable_updates']==saved[-2]['stable_updates']
    assert [event['attempt'] for event in saved[:-1]]==list(range(1,attempts+1))
    assert [event['candidate_id'] for event in saved[:-1]]==acquired
    # 日志只存既有估计和ID，不获取下一帧或真值；能由严格JSON序列化。
    assert not {'x_true','y_true','q_true','pixels'} & set(failure)
    json.dumps(saved,allow_nan=False)


def test_previously_rejected_acquisitions_still_cost_budget(ideal_data,monkeypatch):
    acquired=[]; saved=[]
    def observer(candidate):
        acquired.append(candidate)
        if candidate in (0,1):
            return dict(status='error',q=None,rmse_px=None,reason='not_visible')
        return dict(status='ok',q=ideal_data.t_c_t[candidate].tolist(),rmse_px=0.,reason='')
    def fail(*args,**kwargs):
        raise ValueError('injected scoring error')
    monkeypatch.setattr(sampling,'choose_next',fail)
    with pytest.raises(ValueError,match='injected scoring error'):
        sampling.run_active_path(ideal_data.t_b_g,observer,strategy='random',seed=1,
                                camera=Camera(),on_event=saved.append)
    assert acquired==list(range(8)) and len(saved)==9
    assert saved[-1]['attempts_used']==8
    assert saved[-1]['accepted_ids']==list(range(2,8))
    assert saved[-1]['remaining_ids']==list(range(8,35))


def test_exception_propagates_without_callback(ideal_data,monkeypatch):
    acquired=[]
    def observer(candidate):
        acquired.append(candidate)
        return dict(status='ok',q=ideal_data.t_c_t[candidate].tolist(),rmse_px=0.,reason='')
    def fail(*args,**kwargs):
        raise RuntimeError('no callback')
    monkeypatch.setattr(sampling,'choose_next',fail)
    with pytest.raises(RuntimeError,match='no callback'):
        sampling.run_active_path(ideal_data.t_b_g,observer,strategy='random',seed=1,camera=Camera())
    assert acquired==list(range(8))


@pytest.mark.parametrize('exception',[RuntimeError,KeyboardInterrupt])
def test_runner_persists_context_and_previous_completed_trials(tmp_path,monkeypatch,exception):
    original=sampling.choose_next; decisions=0
    def choose(*args,**kwargs):
        nonlocal decisions
        decisions+=1
        # 第一repeat完成12次采集（4次规划），第二repeat第一次规划失败。
        if decisions==5:
            raise exception('planning on second repeat')
        return original(*args,**kwargs)
    monkeypatch.setattr(sampling,'choose_next',choose)
    folder=tmp_path/'failed_run'
    with pytest.raises(exception,match='planning on second repeat'):
        run_active(small(),folder)
    status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
    assert status['status']=='failed' and status['failure_stage']=='planning'
    assert status['planned']==4 and status['completed']==2
    assert status['current']==dict(repeat=1,strategy='random',attempts_used=8,next_attempt=9,
                                  candidate_id=None,path_file='paths/random_001.jsonl')
    saved=[json.loads(line) for line in (folder/'paths/random_001.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(saved)==9 and saved[-1]['event_type']=='planning_failed'
    assert saved[-1]['error']['type']==exception.__name__
    assert sum('observation' in event for event in saved)==8
    with (folder/'trials.csv').open(encoding='utf-8',newline='') as handle:
        rows=list(csv.DictReader(handle))
    assert len(rows)==2 and all(row['repeat']=='0' and row['attempts_used']=='12' for row in rows)
    assert (folder/'paths/random_000_status.json').is_file()
    assert 'planning on second repeat' in (folder/'traceback.txt').read_text(encoding='utf-8')
    assert not (folder/'summary.json').exists() and not (folder/'artifact_hashes.json').exists()
    with pytest.raises(ValueError,match='未完成'):
        verify_active(folder)


def test_failed_planning_path_cannot_be_evaluated_as_complete():
    config=replace(small(),budgets=(8,))
    raw=make_pixel_data(config.base,0)
    path=sampling.run_active_path(raw['g'],lambda i:dict(status='ok',q=raw['q_true'][i].tolist(),
        rmse_px=0.,reason=''),strategy='random',seed=1,camera=Camera(),max_attempts=8)
    # 即使失败决策在预算8的切片之外，整条异常路径也不能伪装成完整路径。
    path['events'].append(dict(event_type='planning_failed',event_schema_version=1,
        acquisition_attempted=False,attempts_used=8,next_attempt=9,candidate_id=None))
    with pytest.raises(ValueError,match='规划失败'):
        evaluate_path(raw,path,config,'random',0)


def test_normal_callback_events_remain_acquisition_only(ideal_data):
    saved=[]; acquired=[]
    def observer(candidate):
        acquired.append(candidate)
        return dict(status='ok',q=ideal_data.t_c_t[candidate].tolist(),rmse_px=0.,reason='')
    path=sampling.run_active_path(ideal_data.t_b_g,observer,strategy='random',seed=1,
        camera=Camera(),max_attempts=12,on_event=saved.append)
    assert path['events']==saved and len(saved)==len(acquired)==12
    assert all('event_type' not in event and 'event_schema_version' not in event for event in saved)

"""W4信息边界、初始化预算、未来不影响过去、失败计数。"""
import inspect
import numpy as np
import pytest

from handeye.active_sampling import choose_next,run_active_path
from handeye.camera import Camera
from handeye.simulation import generate_dataset


def test_common_initialization_failed_attempts_count_and_no_truth_interface():
    data=generate_dataset(35,seed=12); calls=[]
    def observe(i):
        calls.append(i)
        return dict(status='error',reason='not_visible',q=None,rmse_px=None)
    result=run_active_path(data.t_b_g,observe,strategy='random',seed=1,camera=Camera())
    assert calls==list(range(8)) and result['initialization_failed']
    assert len(result['events'])==8 and result['termination']=='initialization_failed'
    assert 'q_true' not in inspect.signature(choose_next).parameters


def test_noiseless_paths_common_initialization_and_unique_attempts():
    data=generate_dataset(35,seed=12)
    def observe(i): return dict(status='ok',reason='',q=data.t_c_t[i].tolist(),rmse_px=0.)
    paths={s:run_active_path(data.t_b_g,observe,strategy=s,seed=13,camera=Camera()) for s in ('random','rotation_farthest','visibility_coverage','feedback')}
    for strategy,path in paths.items():
        ids=[e['candidate_id'] for e in path['events']]
        assert ids[:8]==list(range(8)) and len(ids)==len(set(ids))
        assert not path['initialization_failed']
        assert len(ids)==30 if strategy!='feedback' else len(ids)<30


def test_future_observation_change_cannot_change_earlier_decision():
    data=generate_dataset(35,seed=13)
    first=[]; second=[]
    def run(log,change):
        def observer(i):
            log.append(i)
            q=data.t_c_t[i].copy()
            if change and len(log)>12: q[0,3]+=.01
            return dict(status='ok',q=q.tolist(),rmse_px=0.,reason='')
        return run_active_path(data.t_b_g,observer,strategy='rotation_farthest',seed=3,camera=Camera(),max_attempts=20)
    run(first,False); run(second,True)
    assert first[:13]==second[:13]


def test_choice_depends_on_estimate_without_future_observation():
    data=generate_dataset(35,seed=14)
    remaining=list(range(8,35)); accepted=list(range(8))
    i,scores,reason=choose_next(data.t_b_g,remaining,accepted,strategy='visibility_coverage',seed=1,
                               camera=Camera(),x_est=data.t_g_c_true,y_est=data.t_b_t_true)
    assert i in remaining and len(scores)==27
    assert reason in ('predicted_visible','fallback_coverage')
    with pytest.raises(ValueError):
        choose_next(data.t_b_g,remaining,accepted,strategy='visibility_coverage',seed=1,camera=Camera())


def test_unexpected_acquisition_persists_current_attempt():
    data=generate_dataset(35,seed=15); saved=[]
    def observer(i): raise NameError('W4 unexpected observer')
    with pytest.raises(NameError):
        run_active_path(data.t_b_g,observer,strategy='random',seed=1,camera=Camera(),on_event=saved.append)
    assert len(saved)==1 and saved[0]['candidate_id']==0
    assert saved[0]['observation']['status']=='unexpected'

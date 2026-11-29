"""W4预算、公平初始化、路径前缀与未采观测边界。"""
from dataclasses import replace
import json
import numpy as np
import pytest

from handeye.active_experiments import ActiveConfig,active_path,active_summary,evaluate_path,run_active
from handeye.active_sampling import choose_next,run_active_path
from handeye.camera import Camera
from handeye.pixel_experiments import PixelConfig,make_pixel_data
from handeye.simulation import generate_dataset


def small():
    return ActiveConfig(base=PixelConfig(repeats=2,seed_start=910000,noise_seed=920000,selection_seed=930000,holdout_seed=940000),budgets=(12,))


def test_policy_does_not_acquire_while_scoring_or_modify_inputs():
    d=generate_dataset(40,seed=1); before=d.t_b_g.copy()
    candidate,scores,_=choose_next(d.t_b_g,list(range(8,40)),[0,1,2,3],strategy='rotation_farthest',seed=1,camera=Camera())
    assert candidate in range(8,40) and len(scores)==32
    np.testing.assert_array_equal(d.t_b_g,before)


@pytest.mark.parametrize('strategy',['random','rotation_farthest','visibility_coverage','feedback'])
def test_future_observations_and_truth_do_not_change_initial_decision(strategy):
    c=small(); raw=make_pixel_data(c.base,0)
    first=active_path(raw,c,strategy,0)
    altered={k:v.copy() for k,v in raw.items()}
    # 仅改变从未实际尝试的数据/评价真值，不应改变本轮random序列。
    attempted={e['candidate_id'] for e in first['events']}
    for i in set(range(120))-attempted:
        altered['pixels'][i]+=1000
    altered['x_true'][:3,3]+=100
    second=active_path(altered,c,strategy,0)
    assert [e['candidate_id'] for e in first['events']]==[e['candidate_id'] for e in second['events']]


def test_initialization_shared_and_no_duplicate_attempts():
    c=small(); raw=make_pixel_data(c.base,0)
    paths=[active_path(raw,c,s,0) for s in c.strategies]
    for path in paths:
        ids=[e['candidate_id'] for e in path['events']]
        assert ids[:8]==list(range(8)) and len(ids)==len(set(ids)) and len(ids)<=12
        for event in path['events']:
            assert 'x_true' not in event['observation'] and 'q_true' not in event['observation']
    initials=[[e['observation'] for e in p['events'][:8]] for p in paths]
    assert all(x==initials[0] for x in initials)


def test_successful_stability_can_stop_without_using_truth():
    d=generate_dataset(40,seed=3)
    def observer(i): return dict(status='ok',q=d.t_c_t[i].tolist(),rmse_px=0.,reason='')
    p=run_active_path(d.t_b_g,observer,strategy='feedback',seed=1,camera=Camera(),max_attempts=30)
    assert p['termination']=='observed_stability' and len(p['events'])<30


def test_summary_groups_by_budget_not_accepted_samples():
    c=small(); raw=make_pixel_data(c.base,0); p=active_path(raw,c,'random',0)
    rows,_=evaluate_path(raw,p,c,'random',0)
    assert all(r['n_samples']==r['accepted'] and r['attempts_used']<=r['budget'] for r in rows)
    summary=active_summary(rows)
    assert len(summary)==2 and all(s['budget']==12 and 'n_samples' not in s for s in summary)


def test_active_cli_core_output_new_directory(tmp_path):
    folder=tmp_path/'active'
    status=run_active(small(),folder)
    assert status['completed']==16 and status['success']+status['failed']==16
    assert len(list((folder/'paths').glob('*.jsonl')))==8
    with pytest.raises(FileExistsError): run_active(small(),folder)

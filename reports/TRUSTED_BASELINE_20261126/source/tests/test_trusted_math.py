"""独立几何性质与四策略信息隔离，沿用原正确性阈值。"""
import numpy as np
import pytest
from handeye.simulation import generate_dataset
from handeye.active_experiments import ActiveConfig,active_path
from handeye.pixel_experiments import PixelConfig,make_pixel_data

@pytest.mark.parametrize('epsilon,expected',[(1e-7,False),(.1,True)])
def test_frozen_near_axis_and_well_excited_controls(epsilon,expected):
    from scipy.spatial.transform import Rotation
    from handeye.calibration import motion_diagnostics
    poses=np.repeat(np.eye(4)[None],5,axis=0)
    vectors=np.array([[0,0,0],[0,0,.1],[epsilon,0,.2],[0,epsilon,.3],[-epsilon,epsilon,.4]])
    poses[:,:3,:3]=Rotation.from_rotvec(vectors).as_matrix()
    diagnostic=motion_diagnostics(poses)
    assert diagnostic['nondegenerate'] is expected
    if expected:
        assert diagnostic['axis_second_first_ratio']>=1e-3
        assert diagnostic['translation_min_max_ratio']>=1e-3
    else:
        assert diagnostic['axis_second_first_ratio']<1e-3

def test_general_inverse_ax_xb_and_known_truth():
    data=generate_dataset(20,seed=123)
    g,q,x,y=data.t_b_g,data.t_c_t,data.t_g_c_true,data.t_b_t_true
    assert np.max(np.abs(g@x@q-y))<1e-12
    for j in range(1,len(g)):
        for i in range(j):
            a=np.linalg.inv(g[j])@g[i]; b=q[j]@np.linalg.inv(q[i])
            assert np.max(np.abs(a@x-x@b))<1e-12

@pytest.mark.parametrize('strategy',['random','rotation_farthest','visibility_coverage','feedback'])
def test_unobserved_pixels_truth_and_holdout_do_not_control_selection(strategy):
    config=ActiveConfig(base=PixelConfig(repeats=2,seed_start=910000,noise_seed=920000,
        selection_seed=930000,holdout_seed=940000),budgets=(12,))
    raw=make_pixel_data(config.base,0); first=active_path(raw,config,strategy,0)
    altered={key:value.copy() for key,value in raw.items()}
    attempted={e['candidate_id'] for e in first['events']}
    for i in set(range(len(raw['g'])))-attempted:
        altered['pixels'][i]+=10000
        altered['q_true'][i,:3,3]+=100
    for key in ('x_true','y_true','holdout_g','holdout_q'):
        altered[key][...,:3,3]+=999
    second=active_path(altered,config,strategy,0)
    assert first==second

"""PnP的已知方向、精度、歧义和输入契约；无真值选解接口。"""
import inspect

import cv2
import numpy as np
import pytest
from scipy.spatial.transform import Rotation

import handeye.pnp as pnp
from handeye.camera import Camera,board_grid,project_points
from handeye.metrics import pose_error
from handeye.transforms import make_transform


def sample():
    q=make_transform(Rotation.from_rotvec([.3,-.2,.1]).as_matrix(),[.05,-.03,.65])
    p=board_grid(); uv,_=project_points(p,q,Camera())
    return p,uv,q


def test_actual_noiseless_pnp_direction_and_input_immutability():
    p,uv,q=sample(); old=(p.copy(),uv.copy())
    result=pnp.solve_planar_pnp(p,uv,Camera())
    e=pose_error(result.t_c_t,q)
    assert e.rotation_rad<1e-8 and e.translation_m<1e-8 and result.rmse_px<1e-8
    for a,b in zip((p,uv),old): np.testing.assert_array_equal(a,b)
    assert set(inspect.signature(pnp.solve_planar_pnp).parameters)=={'points','pixels','camera','policy'}


def test_noisy_pnp_is_finite_and_reprojection_matches():
    p,uv,_=sample(); uv=uv+np.random.default_rng(1).normal(size=uv.shape)*.3
    result=pnp.solve_planar_pnp(p,uv,Camera())
    projected,_=project_points(p,result.t_c_t,Camera())
    assert result.rmse_px==pytest.approx(np.sqrt(np.mean(np.sum((projected-uv)**2,axis=1))))


def test_ambiguous_distinct_branches_rejected(monkeypatch):
    p,uv,_=sample()
    monkeypatch.setattr(pnp.cv2,'solvePnPGeneric',lambda *a,**k:(2,[np.zeros((3,1))]*2,[np.array([[0.],[0.],[1.]]),np.array([[0.],[0.],[2.]])],None))
    monkeypatch.setattr(pnp.cv2,'solvePnPRefineLM',lambda p,u,k,d,r,t,**kw:(r,t))
    monkeypatch.setattr(pnp,'project_points',lambda p,q,c:(uv.copy(),np.ones(len(p))))
    with pytest.raises(pnp.PnPError,match='歧义') as error:
        pnp.solve_planar_pnp(p,uv,Camera())
    assert len(error.value.candidates)==2


def test_negative_depth_and_nonfinite_outputs_rejected(monkeypatch):
    p,uv,_=sample()
    monkeypatch.setattr(pnp.cv2,'solvePnPGeneric',lambda *a,**k:(1,[np.zeros((3,1))],[np.array([[0.],[0.],[-1.]])],None))
    monkeypatch.setattr(pnp.cv2,'solvePnPRefineLM',lambda p,u,k,d,r,t,**kw:(r,t))
    with pytest.raises(pnp.PnPError,match='无正深度'):
        pnp.solve_planar_pnp(p,uv,Camera())


@pytest.mark.parametrize('kind',['few','nan','bool','collinear','nonplanar','duplicate'])
def test_illegal_pnp_inputs(kind):
    p,uv,_=sample()
    if kind=='few': p,uv=p[:3],uv[:3]
    if kind=='nan': uv[0,0]=np.nan
    if kind=='bool': p=p.astype(bool)
    if kind=='collinear': p[:,1]=0
    if kind=='nonplanar': p[0,2]=.01
    if kind=='duplicate': p[0]=p[1]
    with pytest.raises(ValueError): pnp.solve_planar_pnp(p,uv,Camera())

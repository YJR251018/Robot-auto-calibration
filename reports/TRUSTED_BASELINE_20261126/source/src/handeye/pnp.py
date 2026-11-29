"""共面点PnP：IPPE候选+LM精化，按观测选解；不接受仿真真值。"""
from dataclasses import dataclass
from numbers import Real

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from .camera import Camera, project_points
from .metrics import pose_error
from .transforms import make_transform


class PnPError(RuntimeError):
    def __init__(self, message, candidates=None):
        super().__init__(message)
        self.candidates = [] if candidates is None else candidates


@dataclass(frozen=True)
class PnPPolicy:
    ambiguity_gap_px: float = .01
    max_rmse_px: float = 3.0
    duplicate_rotation_rad: float = 1e-5
    duplicate_translation_m: float = 1e-6

    def validate(self):
        for value in (self.ambiguity_gap_px, self.max_rmse_px, self.duplicate_rotation_rad, self.duplicate_translation_m):
            if isinstance(value,(bool,np.bool_)) or not isinstance(value,Real) or not np.isfinite(value) or value<=0:
                raise ValueError('PnP阈值必须为有限正数')


@dataclass(frozen=True)
class PnPResult:
    t_c_t: np.ndarray
    rmse_px: float
    candidates: list


def solve_planar_pnp(points, pixels, camera, *, policy=None):
    """板点米、像素pixel → T_C_T。非唯一/高残差解显式拒收。

    先精化所有IPPE分支，剔除负深度；几乎相同的最终位姿合并。
    不同位姿重投影RMSE差<=0.01pixel时拒绝，绝不借助真值选解。
    """
    policy = PnPPolicy() if policy is None else policy
    if not isinstance(policy,PnPPolicy) or not isinstance(camera,Camera):
        raise ValueError('camera/policy类型不正确')
    policy.validate(); camera.validate()
    p, uv = np.asarray(points), np.asarray(pixels)
    for a in (p,uv):
        if a.dtype.kind not in 'iuf' or not np.all(np.isfinite(a)):
            raise ValueError('点和像素须为有限实数')
    if p.ndim!=2 or p.shape[1]!=3 or len(p)<4 or uv.shape!=(len(p),2):
        raise ValueError('须有至少4组 (N,3)/(N,2) 对应')
    if not np.allclose(p[:,2],0,atol=1e-12,rtol=0) or np.linalg.matrix_rank(p[:,:2]-p[:,:2].mean(axis=0))<2:
        raise ValueError('当前仅支持z=0且非共线的板点')
    if len(np.unique(p,axis=0))!=len(p) or np.linalg.matrix_rank(uv-uv.mean(axis=0))<2:
        raise ValueError('板点不可重复，像素不能共线')
    p, uv = np.ascontiguousarray(p,dtype=float), np.ascontiguousarray(uv,dtype=float)
    candidates=[]
    try:
        count, rvecs, tvecs, *_ = cv2.solvePnPGeneric(p,uv,camera.matrix(),None,flags=cv2.SOLVEPNP_IPPE)
        if not count:
            raise PnPError('IPPE无候选解')
        for index,(r,t) in enumerate(zip(rvecs,tvecs)):
            row={'branch':index,'status':'invalid','rmse_px':None,'t_c_t':None,'message':''}
            try:
                if not np.all(np.isfinite(r)) or not np.all(np.isfinite(t)):
                    raise ValueError('非有限IPPE输出')
                r,t=cv2.solvePnPRefineLM(p,uv,camera.matrix(),None,r.copy(),t.copy(),
                    criteria=(cv2.TERM_CRITERIA_EPS+cv2.TERM_CRITERIA_COUNT,100,1e-12))
                pose=make_transform(Rotation.from_rotvec(np.asarray(r).reshape(3)).as_matrix(),np.asarray(t).reshape(3))
                projected,_=project_points(p,pose,camera)
                rmse=float(np.sqrt(np.mean(np.sum((projected-uv)**2,axis=1))))
                row.update(status='valid',rmse_px=rmse,t_c_t=pose.tolist())
            except (ValueError,cv2.error) as exc:
                row['message']=f'{type(exc).__name__}: {exc}'
            candidates.append(row)
    except cv2.error as exc:
        raise PnPError(f'OpenCV PnP失败: {exc}',candidates) from exc
    valid=sorted((c for c in candidates if c['status']=='valid'),key=lambda c:(c['rmse_px'],c['branch']))
    if not valid:
        raise PnPError('无正深度有效PnP解',candidates)
    best=valid[0]; pose=np.asarray(best['t_c_t'])
    if best['rmse_px']>policy.max_rmse_px:
        raise PnPError('PnP重投影残差超过阈值',candidates)
    for alternative in valid[1:]:
        delta=pose_error(np.asarray(alternative['t_c_t']),pose)
        distinct=delta.rotation_rad>policy.duplicate_rotation_rad or delta.translation_m>policy.duplicate_translation_m
        if distinct and alternative['rmse_px']-best['rmse_px']<=policy.ambiguity_gap_px:
            raise PnPError('平面PnP多解歧义',candidates)
    return PnPResult(pose,best['rmse_px'],candidates)

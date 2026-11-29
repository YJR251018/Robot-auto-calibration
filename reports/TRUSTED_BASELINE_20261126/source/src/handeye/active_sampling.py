"""W4顺序策略：只见计划G和已采观测；observer仅在实际尝试时调用。"""
import numpy as np
from scipy.spatial.transform import Rotation

from .calibration import CalibrationError,calibrate_hand_eye,pose_stack
from .camera import board_grid,estimate_target_in_base,predict_visibility
from .metrics import pose_error

ACTIVE_STRATEGIES=('random','rotation_farthest','visibility_coverage','feedback')


def choose_next(t_b_g, remaining_ids, accepted_ids, *, strategy, seed, camera, x_est=None, y_est=None):
    """评分不接收真实Q、未来像素或实际可见标签；返回完整候选评分。"""
    g=pose_stack(t_b_g)
    if strategy not in ACTIVE_STRATEGIES: raise ValueError('未知主动采样策略')
    for values in (remaining_ids,accepted_ids):
        if len(set(values))!=len(values) or any(isinstance(i,(bool,np.bool_)) or not isinstance(i,(int,np.integer)) or i<0 or i>=len(g) for i in values): raise ValueError('候选ID非法')
    if not remaining_ids: raise ValueError('候选已耗尽')
    if not accepted_ids: raise ValueError('至少需要一个已接收样本')
    remaining=sorted(remaining_ids)
    if strategy=='random':
        order=np.random.default_rng(seed).permutation(len(g)).tolist()
        chosen=next(i for i in order if i in remaining)
        return chosen,[dict(id=int(i),score_rad=None,predicted_visible=None) for i in remaining],'random'
    r=g[:,:3,:3]
    # 已接收样本决定覆盖，失败尝试不伪装成信息增益。
    distances=np.stack([Rotation.from_matrix(r[i]@r[accepted_ids].transpose(0,2,1)).magnitude() for i in remaining])
    scores=distances.min(axis=1)
    predictions=[None]*len(remaining)
    reasons=['not_used']*len(remaining)
    if strategy in ('visibility_coverage','feedback'):
        if x_est is None or y_est is None: raise ValueError('预测策略需要已有估计')
        corners=board_grid()[[0,8,54,62]]
        for j,i in enumerate(remaining):
            result=predict_visibility(g[i],x_est,y_est,camera,points=corners)
            predictions[j]=result.visible; reasons[j]=result.reason
    eligible=[j for j,p in enumerate(predictions) if p] if any(p is True for p in predictions) else list(range(len(remaining)))
    best=max(float(scores[j]) for j in eligible)
    position=next(j for j in eligible if abs(float(scores[j])-best)<=1e-12)
    records=[dict(id=int(i),score_rad=float(scores[j]),predicted_visible=predictions[j],prediction_reason=reasons[j]) for j,i in enumerate(remaining)]
    reason='predicted_visible' if predictions[position] is True else ('fallback_coverage' if strategy in ('visibility_coverage','feedback') else 'coverage')
    return remaining[position],records,reason


def run_active_path(t_b_g, observer, *, strategy, seed, camera, max_attempts=30, initial_count=8,
                    stop_min_accepted=8, stable_updates=3, stop_rotation_rad=np.deg2rad(.1), stop_translation_m=.001,
                    on_event=None):
    """PARK用于规划更新；停止只依赖已观察稳定性，不读取真值误差。

    正常返回的events仅含实际采集。规划异常通过on_event记录独立的
    planning_failed/v1诊断事件后原样抛出，不产生一次虚构采集或正常返回。
    """
    g=pose_stack(t_b_g)
    if not 3<=initial_count<=max_attempts<=len(g): raise ValueError('初始化/预算非法')
    events=[]; accepted=[]; observations=[]; residuals=[]
    x_est=y_est=None; stable=0; termination='budget'; initial_failed=False
    for step in range(max_attempts):
        if step<initial_count:
            candidate=step; scores=[]; decision='common_initialization'
        else:
            remaining=[i for i in range(len(g)) if i not in [e['candidate_id'] for e in events]]
            try:
                candidate,scores,decision=choose_next(g,remaining,accepted,strategy=strategy,seed=seed,camera=camera,x_est=x_est,y_est=y_est)
            except (Exception,KeyboardInterrupt) as exc:
                # 尚未调用observer：不设attempt/observation，也不进入预算前缀。
                failed=dict(event_type='planning_failed',event_schema_version=1,acquisition_attempted=False,
                    attempts_used=step,next_attempt=step+1,candidate_id=None,strategy=strategy,selection_seed=seed,
                    accepted_ids=accepted.copy(),remaining_ids=remaining.copy(),stable_updates=stable,
                    x_est=None if x_est is None else x_est.tolist(),y_est=None if y_est is None else y_est.tolist(),
                    error=dict(type=type(exc).__name__,message=str(exc)))
                if on_event is not None: on_event(failed)
                raise
        try:
            measurement=observer(candidate)
        except (Exception,KeyboardInterrupt) as exc:
            failed=dict(attempt=step+1,candidate_id=int(candidate),decision=decision,scores=scores,
                        observation=dict(status='unexpected',reason=f'{type(exc).__name__}: {exc}',q=None,rmse_px=None))
            if on_event is not None: on_event(failed)
            raise
        event=dict(attempt=step+1,candidate_id=int(candidate),decision=decision,scores=scores,
                   observation=measurement,accepted_ids=[],x_est=None,y_est=None,update_error='',stable_updates=stable)
        if measurement['status']=='ok':
            accepted.append(candidate); observations.append(measurement['q']); residuals.append(measurement['rmse_px'])
        if step+1>=initial_count and (measurement['status']=='ok' or step+1==initial_count):
            try:
                new_x=calibrate_hand_eye(g[accepted],np.asarray(observations),method='PARK')
                new_y=estimate_target_in_base(g[accepted],np.asarray(observations),new_x)
            except (ValueError,CalibrationError) as exc:
                event['update_error']=str(exc)
                if x_est is None: initial_failed=True; termination='initialization_failed'
            except (Exception,KeyboardInterrupt) as exc:
                event.update(update_error=f'{type(exc).__name__}: {exc}',accepted_ids=accepted.copy(),failure_stage='update')
                if on_event is not None: on_event(event)
                raise
            else:
                if x_est is not None:
                    delta=pose_error(new_x,x_est)
                    stable=stable+1 if delta.rotation_rad<stop_rotation_rad and delta.translation_m<stop_translation_m else 0
                x_est,y_est=new_x,new_y
        event.update(accepted_ids=accepted.copy(),x_est=None if x_est is None else x_est.tolist(),
                     y_est=None if y_est is None else y_est.tolist(),stable_updates=stable)
        events.append(event)
        if on_event is not None: on_event(event)
        if initial_failed: break
        if strategy=='feedback' and len(accepted)>=stop_min_accepted and stable>=stable_updates and np.mean(residuals)<1.0:
            termination='observed_stability'; break
    return dict(events=events,termination=termination,initialization_failed=initial_failed)

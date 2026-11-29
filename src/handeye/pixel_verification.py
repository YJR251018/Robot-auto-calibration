"""从保存的二维点和标准噪声重放PnP与手眼计算。"""
import csv,json
from pathlib import Path
import numpy as np
from .calibration import CalibrationError,calibrate_hand_eye
from .m2_experiments import METRICS,digest,summarize
from .metrics import pose_error
from .pixel_experiments import PixelConfig,pnp_observations,trial_metrics


def verify_pixels(folder):
    folder=Path(folder).resolve()
    def read(name): return json.loads((folder/name).read_text(encoding='utf-8'))
    status=read('run_status.json')
    if status['status']!='complete' or not status['baseline_passed']: raise ValueError('W3运行未完成')
    hashes=read('artifact_hashes.json')
    if set(hashes)!={p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}-{'artifact_hashes.json'}: raise ValueError('产物清单不同')
    for name,h in hashes.items():
        p=(folder/name).resolve()
        if not p.is_relative_to(folder) or digest(p)!=h: raise ValueError('产物哈希不同')
    config=PixelConfig.from_dict(read('config.json'))
    with (folder/'trials.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    # 独立从配置展开计划，避免结果行和保存计划同时缺失/改标签后互相背书。
    plan=[dict(trial_id=f'sigma{sigma:g}_{r:03d}_{method}',sigma=float(sigma),repeat=r,method=method)
          for sigma in config.pixel_sigmas for r in range(config.repeats) for method in config.methods]
    if read('trial_plan.json')!=plan: raise ValueError('试次计划与配置不同')
    if [r['trial_id'] for r in rows]!=[p['trial_id'] for p in plan] or len(set(r['trial_id'] for r in rows))!=len(rows): raise ValueError('试次缺失/重复')
    baseline_trials=config.repeats*len(config.methods)
    if read('baseline_gate.json')!=dict(passed=True,trials=baseline_trials): raise ValueError('无噪声关卡记录不同')
    cache={}; raw_sets={}; replayed=0
    for r in range(config.repeats):
        with np.load(folder/f'raw/repeat_{r:03d}.npz',allow_pickle=False) as a: raw_sets[r]={k:a[k] for k in a.files}
    for row,trial in zip(rows,plan):
        r=trial['repeat']; sigma=trial['sigma']; raw=raw_sets[r]; key=(sigma,r)
        expected_fields=dict(condition=f'sigma{sigma:g}',strategy='random_visible',n_samples=config.sample_count,
                             frame_file=f'frames/sigma{sigma:g}_{r:03d}.json',method=trial['method'])
        if (int(row['repeat'])!=r or float(row['sigma'])!=sigma or
                any(row[name]!=str(value) for name,value in expected_fields.items())):
            raise ValueError(f'{trial["trial_id"]}: 试次字段与计划不同')
        if row['status'] not in ('ok','error'): raise ValueError('试次状态非法')
        if len(raw['ids'])!=config.sample_count: raise ValueError('固定样本数不同')
        if key not in cache:
            q,frames=pnp_observations(raw,raw['ids'],sigma,config.camera,config.policy)
            for obs,frame in zip(q,frames):
                frame.update(rotation_error_deg=None,translation_error_mm=None)
                if frame['status']=='ok':
                    error=pose_error(obs,raw['q_true'][frame['candidate_id']]); frame.update(rotation_error_deg=error.rotation_deg,translation_error_mm=error.translation_mm)
            if frames!=read(row['frame_file']): raise ValueError('PnP帧重放不同')
            cache[key]=(q,frames)
        q,frames=cache[key]
        # 先重建真实执行结果，再读取CSV标签；失败行同样不能跳过求解。
        failure_stage=''; message=''
        if any(frame['status']!='ok' for frame in frames):
            failure_stage='pnp'; message='PnPError: 固定N中至少一帧PnP失败，整次手眼试次拒收'
        else:
            if sigma==0:
                for actual,expected in zip(q,raw['q_true'][raw['ids']]):
                    error=pose_error(actual,expected)
                    if error.rotation_rad>=1e-6 or error.translation_m>=1e-6:
                        raise ValueError('无噪声PnP位姿关卡失败')
            try:
                estimate=calibrate_hand_eye(raw['g'][raw['ids']],q,method=trial['method'])
            except (CalibrationError,ValueError) as exc:
                failure_stage='solve'; message=f'{type(exc).__name__}: {exc}'
            else:
                # 评价异常属于意外错误，不能被上面的求解拒收分支吞掉。
                metrics,held=trial_metrics(estimate,raw)
        if sigma==0 and (failure_stage or metrics['rotation_error_deg']>=np.rad2deg(1e-6) or
                          metrics['translation_error_mm']>=.001):
            raise ValueError('无噪声手眼关卡失败')
        expected_status='error' if failure_stage else 'ok'
        if row['status']!=expected_status or row['failure_stage']!=failure_stage or row['message']!=message:
            raise ValueError(f'{trial["trial_id"]}: 重放状态/失败阶段/原因不同')
        if failure_stage:
            if row['estimate_file'] or not all(row[m]=='' for m in METRICS):
                raise ValueError('失败估计须为空、误差须留空')
        else:
            if row['estimate_file']!=f'estimates/{trial["trial_id"]}.json': raise ValueError('成功估计文件引用不同')
            saved=read(row['estimate_file']); np.testing.assert_allclose(estimate,saved['t_g_c'],rtol=0,atol=1e-12)
            for metric in METRICS: np.testing.assert_allclose(float(row[metric]),metrics[metric],rtol=0,atol=1e-10)
            replayed+=1
    expected=summarize(rows)
    for s in expected: s['pixel_sigma']=float(s['condition'][5:])
    if expected!=read('summary.json'): raise ValueError('汇总不同')
    if status['planned']!=len(plan) or status['completed']!=len(rows) or status['success']!=replayed or status['failed']!=len(rows)-replayed: raise ValueError('计数不同')
    frames=[frame for _,group in cache.values() for frame in group]
    if status['pnp_frames']!=len(frames) or status['pnp_failed']!=sum(f['status']!='ok' for f in frames): raise ValueError('帧计数不同')
    return dict(result='PASS',trials=len(rows),replayed_solves=replayed,replayed_pnp_frames=len(frames),failed_trials=status['failed'])

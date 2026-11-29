"""W3像素→PnP→手眼闭环；候选、像素噪声和独立留出全部落盘。"""
from dataclasses import asdict, dataclass, field
import csv
import json
from pathlib import Path
import platform
import traceback

import cv2
import numpy as np

from .calibration import CalibrationError, calibrate_hand_eye
from .camera import Camera, measure_visibility, project_points
from .evaluation import heldout_metrics
from .m2_experiments import METRICS, code_hashes, digest, evaluate_estimate, summarize, write_csv, write_json
from .metrics import pose_error
from .pnp import PnPError, PnPPolicy, solve_planar_pnp
from .projection_experiment import ProjectionConfig, generate_projection_candidates
from .simulation import SceneConfig, nonnegative_integer, nonnegative_real


@dataclass(frozen=True)
class PixelConfig:
    repeats: int = 30
    candidate_count: int = 120
    sample_count: int = 20
    holdout_count: int = 20
    seed_start: int = 610000
    noise_seed: int = 620000
    selection_seed: int = 630000
    holdout_seed: int = 640000
    pixel_sigmas: tuple = (0., .1, .3, .5, 1.)
    methods: tuple = ('PARK','TSAI')
    camera: Camera = field(default_factory=Camera)
    policy: PnPPolicy = field(default_factory=PnPPolicy)
    scene: SceneConfig = field(default_factory=SceneConfig)

    @classmethod
    def from_dict(cls, values):
        values=dict(values)
        for name,constructor in [('camera',Camera),('policy',PnPPolicy),('scene',SceneConfig)]:
            if name in values: values[name]=constructor(**values[name])
        result=cls(**values); result.validate(); return result

    def validate(self):
        for name in ('repeats','candidate_count','sample_count','holdout_count'):
            minimum=2 if name=='repeats' else 3
            if nonnegative_integer(getattr(self,name),name)<minimum: raise ValueError(f'{name}过小')
        if self.sample_count>self.candidate_count: raise ValueError('样本数超出候选数')
        if self.holdout_count<4: raise ValueError('holdout_count至少4')
        starts=[]
        for name in ('seed_start','noise_seed','selection_seed','holdout_seed'):
            starts.append(nonnegative_integer(getattr(self,name),name))
        if any(abs(a-b)<self.repeats for i,a in enumerate(starts) for b in starts[i+1:]): raise ValueError('种子流区间须分离')
        if not self.pixel_sigmas or self.pixel_sigmas[0]!=0 or len(set(self.pixel_sigmas))!=len(self.pixel_sigmas): raise ValueError('噪声水平须唯一且零噪声在前')
        for value in self.pixel_sigmas: nonnegative_real(value,'pixel_sigmas')
        if not self.methods or len(set(self.methods))!=len(self.methods) or any(x not in ('PARK','TSAI') for x in self.methods): raise ValueError('methods非法')
        self.camera.validate(); self.policy.validate(); self.scene.truth()


def make_pixel_data(config, repeat):
    """生成端使用真值；全池像素/标准噪声按ID保存，选择流分离。"""
    projection=ProjectionConfig(repeats=1,candidate_count=config.candidate_count,
                                training_count=min(config.sample_count,config.candidate_count-1),camera=config.camera,scene=config.scene)
    data=generate_projection_candidates(projection,config.seed_start+repeat)
    pixels=np.stack([project_points(data['points'],q,config.camera)[0] for q in data['q']])
    visible=np.array([measure_visibility(q,config.camera,points=data['points']).visible for q in data['q']])
    eligible=np.flatnonzero(visible)
    if len(eligible)<config.sample_count: raise ValueError('可见候选不足；不换种子')
    ids=np.random.default_rng(config.selection_seed+repeat).permutation(eligible)[:config.sample_count]
    hold_projection=ProjectionConfig(repeats=1,candidate_count=config.holdout_count,
                 training_count=min(3,config.holdout_count-1),camera=config.camera,scene=config.scene)
    # holdout_count至少4，才满足ProjectionConfig保留额外候选的契约。
    hold=generate_projection_candidates(hold_projection,config.holdout_seed+repeat)
    return dict(g=data['g'],q_true=data['q'],pixels=pixels,visible=visible,points=data['points'],ids=ids,
                standard_noise=np.random.default_rng(config.noise_seed+repeat).normal(size=pixels.shape),
                x_true=data['x_true'],y_true=data['y_true'],holdout_g=hold['g'],holdout_q=hold['q'])


def pnp_observations(raw, ids, sigma, camera, policy):
    """仅ID对应像素进入PnP；失败不丢帧，输出独立帧日志。"""
    observations=[]; records=[]
    for candidate in ids:
        pixels=raw['pixels'][candidate]+sigma*raw['standard_noise'][candidate]
        record=dict(candidate_id=int(candidate),status='error',reason='',rmse_px=None,t_c_t=None,candidates=[])
        try:
            solved=solve_planar_pnp(raw['points'],pixels,camera,policy=policy)
        except PnPError as exc:
            record.update(reason=str(exc),candidates=exc.candidates)
            observations.append(np.full((4,4),np.nan))
        else:
            record.update(status='ok',rmse_px=solved.rmse_px,t_c_t=solved.t_c_t.tolist(),candidates=solved.candidates)
            observations.append(solved.t_c_t)
        records.append(record)
    return np.stack(observations),records


def trial_metrics(estimate, raw):
    reference=dict(x_true=raw['x_true'],holdout_g=raw['holdout_g'],holdout_q=raw['holdout_q'],y_true=raw['y_true'],points=raw['points'])
    return evaluate_estimate(estimate,reference)


def plot_pixels(folder):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    summary=json.loads((folder/'summary.json').read_text(encoding='utf-8'))
    for metric,label in [('point_rmse_mm','Held-out point RMSE (mm)'),('rotation_error_deg','Hand-eye rotation error (degree)'),('translation_error_mm','Hand-eye translation error (mm)')]:
        fig,ax=plt.subplots(figsize=(6.6,4.6),layout='constrained')
        try:
            for method in sorted({s['method'] for s in summary}):
                group=sorted([s for s in summary if s['method']==method],key=lambda s:s['pixel_sigma'])
                ok=[s for s in group if s[metric+'_mean'] is not None]
                ax.errorbar([s['pixel_sigma'] for s in ok],[s[metric+'_mean'] for s in ok],
                            yerr=[s[metric+'_std'] if s[metric+'_std'] is not None else np.nan for s in ok],marker='o',capsize=4,label=method)
            ax.set(xlabel='Pixel noise sigma per coordinate (pixel)',ylabel=label,title='Synthetic pixels: mean ± sample SD')
            ax.legend(frameon=False); ax.grid(alpha=.2)
            fig.savefig(folder/(metric+'.png'),dpi=180); fig.savefig(folder/(metric+'.pdf'))
        finally: plt.close(fig)


def run_pixels(config, output):
    config.validate(); output=Path(output); output.mkdir(parents=True,exist_ok=False)
    for name in ('raw','frames','estimates'): (output/name).mkdir()
    write_json(output/'config.json',asdict(config)); hashes=code_hashes()
    root=Path(__file__).resolve().parents[2]
    for p in (root/'scripts').glob('*pixels*.py'): hashes[p.relative_to(root).as_posix()]=digest(p)
    write_json(output/'code_hashes.json',hashes)
    write_json(output/'environment.json',dict(python=platform.python_version(),numpy=np.__version__,opencv=cv2.__version__))
    plan=[dict(trial_id=f'sigma{sigma:g}_{r:03d}_{method}',sigma=float(sigma),repeat=r,method=method)
          for sigma in config.pixel_sigmas for r in range(config.repeats) for method in config.methods]
    write_json(output/'trial_plan.json',plan)
    rows=[]; raw_sets={}; frames_total=0; frame_failures=0; stage='prepare'; active=None
    write_json(output/'run_status.json',dict(status='running',completed=0,planned=len(plan)))
    try:
        for r in range(config.repeats):
            raw=make_pixel_data(config,r); raw_sets[r]=raw
            np.savez_compressed(output/f'raw/repeat_{r:03d}.npz',**raw)
        cached={}
        with (output/'trials.csv').open('w',encoding='utf-8',newline='') as handle:
            writer=None
            for trial in plan:
                sigma,r,method=trial['sigma'],trial['repeat'],trial['method']; raw=raw_sets[r]
                active=dict(trial,condition=f'sigma{sigma:g}',strategy='random_visible',n_samples=config.sample_count,
                    status='error',failure_stage='',message='',frame_file=f'frames/sigma{sigma:g}_{r:03d}.json',estimate_file='',
                    **{m:'' for m in METRICS})
                if writer is None: writer=csv.DictWriter(handle,fieldnames=list(active)); writer.writeheader()
                try:
                    stage='pnp'; key=(sigma,r)
                    if key not in cached:
                        q,frames=pnp_observations(raw,raw['ids'],sigma,config.camera,config.policy)
                        for observation,frame in zip(q,frames):
                            frame.update(rotation_error_deg=None,translation_error_mm=None)
                            if frame['status']=='ok':
                                error=pose_error(observation,raw['q_true'][frame['candidate_id']])
                                frame.update(rotation_error_deg=error.rotation_deg,translation_error_mm=error.translation_mm)
                        cached[key]=(q,frames); write_json(output/active['frame_file'],frames)
                        frames_total+=len(frames); frame_failures+=sum(f['status']!='ok' for f in frames)
                    q,frames=cached[key]
                    if any(f['status']!='ok' for f in frames): raise PnPError('固定N中至少一帧PnP失败，整次手眼试次拒收')
                    if sigma==0:
                        for actual,expected in zip(q,raw['q_true'][raw['ids']]):
                            error=pose_error(actual,expected)
                            if error.rotation_rad>=1e-6 or error.translation_m>=1e-6: raise RuntimeError('无噪声PnP位姿关卡失败')
                    stage='solve'; estimate=calibrate_hand_eye(raw['g'][raw['ids']],q,method=method)
                    stage='evaluate'; metrics,held=trial_metrics(estimate,raw)
                    active.update(metrics,status='ok',estimate_file=f'estimates/{trial["trial_id"]}.json')
                    write_json(output/active['estimate_file'],dict(t_g_c=estimate.tolist(),heldout=held))
                except (Exception,KeyboardInterrupt) as exc:
                    active.update(status='error',failure_stage=stage,message=f'{type(exc).__name__}: {exc}')
                    active.update({m:'' for m in METRICS})
                    rows.append(active); writer.writerow(active); handle.flush()
                    if not (isinstance(exc,PnPError) or (stage=='solve' and isinstance(exc,(CalibrationError,ValueError)))): raise
                else: rows.append(active); writer.writerow(active); handle.flush()
                if sigma==0 and not (active['status']=='ok' and active['rotation_error_deg']<np.rad2deg(1e-6) and active['translation_error_mm']<.001):
                    write_json(output/'baseline_gate.json',dict(passed=False,trial=trial['trial_id']))
                    raise RuntimeError('W3无噪声手眼关卡失败，停止噪声分析')
                if len(rows)==config.repeats*len(config.methods): write_json(output/'baseline_gate.json',dict(passed=True,trials=len(rows)))
                write_json(output/'run_status.json',dict(status='running',completed=len(rows),planned=len(plan)))
        stage='summary'; summary=summarize(rows)
        for s in summary: s['pixel_sigma']=float(s['condition'][5:])
        write_json(output/'summary.json',summary); write_csv(output/'summary.csv',summary)
        plot_pixels(output)
        status=dict(status='complete',planned=len(plan),completed=len(rows),success=sum(r['status']=='ok' for r in rows),
                    failed=sum(r['status']!='ok' for r in rows),pnp_frames=frames_total,pnp_failed=frame_failures,baseline_passed=True)
        write_json(output/'run_status.json',status)
        (output/'RESULTS.md').write_text('# W3合成像素实验\n\n'+json.dumps(status,ensure_ascii=False,indent=2)+'\n\n固定20帧；任一PnP失败则该次手眼试次拒收，失败帧与原因保留。图为成功条件下均值±样本SD。\n当前为已知内参、零畸变、理想角点+高斯像素扰动，不是实际图像检测。留出为独立理想观测；可见候选筛选是仿真采集协议，不是主动规划收益。\n',encoding='utf-8')
        write_json(output/'artifact_hashes.json',{p.relative_to(output).as_posix():digest(p) for p in sorted(output.rglob('*')) if p.is_file()})
        return status
    except (Exception,KeyboardInterrupt) as exc:
        (output/'traceback.txt').write_text(traceback.format_exc(),encoding='utf-8')
        write_json(output/'run_status.json',dict(status='failed',completed=len(rows),planned=len(plan),failure_stage=stage,message=str(exc)))
        raise

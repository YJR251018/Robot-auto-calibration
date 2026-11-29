"""W4有限尝试预算实验。未来测量封装于按ID调用的observer，策略不可见。"""
from dataclasses import asdict,dataclass,field,replace
import csv,json,traceback,platform
from pathlib import Path
import cv2
import numpy as np

from .active_sampling import ACTIVE_STRATEGIES,run_active_path
from .calibration import CalibrationError,calibrate_hand_eye
from .camera import measure_visibility
from .m2_experiments import METRICS,code_hashes,digest,summarize,write_csv,write_json
from .pixel_experiments import PixelConfig,make_pixel_data,trial_metrics
from .pnp import PnPError,solve_planar_pnp
from .simulation import nonnegative_integer,nonnegative_real
from . import run_records


@dataclass(frozen=True)
class ActiveConfig:
    base: PixelConfig=field(default_factory=lambda:PixelConfig(seed_start=810000,noise_seed=820000,selection_seed=830000,holdout_seed=840000))
    budgets: tuple=(12,20,30)
    strategies: tuple=ACTIVE_STRATEGIES
    initial_count: int=8
    pixel_sigma: float=.3
    prediction_margin: float=16.
    stable_updates: int=3
    stop_min_accepted: int=8
    stop_rotation_rad: float=float(np.deg2rad(.1))
    stop_translation_m: float=.001

    @classmethod
    def from_dict(cls,values):
        values=dict(values)
        if 'base' in values: values['base']=PixelConfig.from_dict(values['base'])
        result=cls(**values); result.validate(); return result

    def validate(self):
        self.base.validate()
        if not self.budgets or len(set(self.budgets))!=len(self.budgets): raise ValueError('预算须唯一非空')
        initial=nonnegative_integer(self.initial_count,'initial_count')
        if not 3<=initial<=min(self.budgets): raise ValueError('初始化不合法')
        for budget in self.budgets:
            if not initial<=nonnegative_integer(budget,'budget')<=self.base.candidate_count: raise ValueError('预算超限')
        if not self.strategies or len(set(self.strategies))!=len(self.strategies) or any(s not in ACTIVE_STRATEGIES for s in self.strategies): raise ValueError('策略非法')
        nonnegative_real(self.pixel_sigma,'pixel_sigma')
        replace(self.base.camera,margin=self.prediction_margin).validate()
        for name in ('stable_updates','stop_min_accepted'):
            if nonnegative_integer(getattr(self,name),name)<1: raise ValueError('停止次数须为正')
        for name in ('stop_rotation_rad','stop_translation_m'):
            if nonnegative_real(getattr(self,name),name)<=0: raise ValueError('停止阈值须为正')


def measurement(raw, candidate, config):
    """仿真测量端：只有调用时才揭示实际可见性和PnP，不提供真值误差。"""
    actual=measure_visibility(raw['q_true'][candidate],config.base.camera,points=raw['points'])
    if not actual.visible:
        return dict(status='error',reason=actual.reason,q=None,rmse_px=None,candidates=[])
    pixels=raw['pixels'][candidate]+config.pixel_sigma*raw['standard_noise'][candidate]
    try: result=solve_planar_pnp(raw['points'],pixels,config.base.camera,policy=config.base.policy)
    except PnPError as exc:
        return dict(status='error',reason=str(exc),q=None,rmse_px=None,candidates=exc.candidates)
    return dict(status='ok',reason='',q=result.t_c_t.tolist(),rmse_px=result.rmse_px,candidates=result.candidates)


def active_path(raw,config,strategy,repeat,*,on_event=None):
    return run_active_path(raw['g'],lambda candidate:measurement(raw,candidate,config),strategy=strategy,
            seed=config.base.selection_seed+repeat,camera=replace(config.base.camera,margin=config.prediction_margin),
            max_attempts=max(config.budgets),initial_count=config.initial_count,stop_min_accepted=config.stop_min_accepted,
            stable_updates=config.stable_updates,stop_rotation_rad=config.stop_rotation_rad,
            stop_translation_m=config.stop_translation_m,on_event=on_event)


def evaluate_path(raw,path,config,strategy,repeat,*,on_trial_start=None,on_trial_result=None,on_stage=None):
    # 失败决策不属于采集前缀；异常路径不能借较小预算伪装成完整评价。
    if any(event.get('event_type')=='planning_failed' for event in path['events']):
        raise ValueError('规划失败路径不能作为完整路径评价')
    rows=[]; estimates={}
    for budget in config.budgets:
        events=path['events'][:budget]
        good=[e for e in events if e['observation']['status']=='ok']
        ids=[e['candidate_id'] for e in good]
        q=np.asarray([e['observation']['q'] for e in good])
        for method in config.base.methods:
            tid=f'{strategy}_{repeat:03d}_B{budget}_{method}'
            if on_trial_start is not None:
                on_trial_start(dict(trial_id=tid,repeat=repeat,strategy=strategy,budget=budget,method=method))
            value=None
            row=dict(trial_id=tid,condition=f'budget{budget}',strategy=strategy,method=method,repeat=repeat,n_samples=len(ids),
                budget=budget,attempts_used=len(events),accepted=len(ids),acquisition_failures=len(events)-len(ids),
                planning_evaluations=sum(len(e['scores']) for e in events),termination=path['termination'] if len(events)==len(path['events']) else 'checkpoint',
                status='error',failure_stage='initialization' if path['initialization_failed'] else 'solve',message='',
                **{m:'' for m in METRICS})
            if path['initialization_failed']:
                row['message']='共同初始化失败，未更换种子'
            else:
                if on_stage is not None: on_stage('solve')
                try: estimate=calibrate_hand_eye(raw['g'][ids],q,method=method)
                except (CalibrationError,ValueError) as exc: row['message']=str(exc)
                else:
                    if on_stage is not None: on_stage('evaluate')
                    metrics,held=trial_metrics(estimate,raw)
                    row.update(metrics,status='ok',failure_stage='')
                    value=dict(t_g_c=estimate.tolist(),heldout=held)
                    estimates[tid]=value
            if on_trial_result is not None: on_trial_result(row,value)
            rows.append(row)
    return rows,estimates


def active_summary(rows):
    # 内部借用统计函数的分组字段，导出时明确改名budget；不混淆有效样本量。
    summary=summarize([dict(row,n_samples=int(row['budget'])) for row in rows])
    for row in summary: row['budget']=row.pop('n_samples')
    return summary


def plot_active(folder):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    summary=json.loads((folder/'summary.json').read_text(encoding='utf-8'))
    with (folder/'trials.csv').open(encoding='utf-8',newline='') as f: trials=list(csv.DictReader(f))
    for kind in ('accuracy','failures','attempts'):
        fig,ax=plt.subplots(figsize=(7,4.9),layout='constrained')
        try:
            for strategy in sorted({s['strategy'] for s in summary}):
                group=sorted([s for s in summary if s['method']=='PARK' and s['strategy']==strategy],key=lambda s:s['budget'])
                xs=[s['budget'] for s in group]
                if kind=='accuracy':
                    vals=[s['point_rmse_mm_mean'] if s['point_rmse_mm_mean'] is not None else np.nan for s in group]
                elif kind=='failures': vals=[s['failure_rate'] for s in group]
                else: vals=[float(np.mean([int(r['attempts_used']) for r in trials if r['strategy']==strategy and r['method']=='PARK' and int(r['budget'])==b])) for b in xs]
                ax.plot(xs,vals,marker='o',label=strategy)
            ax.set(xlabel='Total attempt budget',ylabel={'accuracy':'Successful held-out point RMSE (mm)','failures':'Failed hand-eye trials / all trials','attempts':'Mean attempts used (including failures)'}[kind],title='Synthetic sequential sampling / PARK')
            if kind=='failures': ax.set_ylim(-.02,1.02)
            ax.grid(alpha=.2); ax.legend(frameon=False)
            fig.savefig(folder/f'{kind}.png',dpi=180); fig.savefig(folder/f'{kind}.pdf')
        finally: plt.close(fig)


def run_active(config,output):
    config.validate(); output=Path(output); output.mkdir(parents=True,exist_ok=False)
    for name in ('raw','paths','estimates'): (output/name).mkdir()
    write_json(output/'config.json',asdict(config)); hashes=code_hashes(); root=Path(__file__).resolve().parents[2]
    for p in (root/'scripts').glob('*active*.py'): hashes[p.relative_to(root).as_posix()]=digest(p)
    write_json(output/'code_hashes.json',hashes)
    write_json(output/'environment.json',dict(python=platform.python_version(),numpy=np.__version__,opencv=cv2.__version__))
    rows=[]; stage='prepare'; current=dict(repeat=None,strategy=None); current_trial=None
    planned=config.base.repeats*len(config.strategies)*len(config.budgets)*len(config.base.methods)
    write_json(output/'record_schema.json',dict(name='active_trial_records',version=1,
        completed='complete CSV rows after flush; expected refusals included',
        unexpected_trial='failed_trial.json; uncommitted only',post_commit='post_commit_error.json'))
    write_json(output/'run_status.json',dict(status='running',planned=planned,completed=0))
    try:
        for repeat in range(config.base.repeats):
            current=dict(repeat=repeat,strategy=None)
            raw=make_pixel_data(config.base,repeat); np.savez_compressed(output/f'raw/repeat_{repeat:03d}.npz',**raw)
            for strategy in config.strategies:
                current=dict(repeat=repeat,strategy=strategy); stage='acquisition'
                with (output/f'paths/{strategy}_{repeat:03d}.jsonl').open('w',encoding='utf-8') as f:
                    def persist(event):
                        nonlocal stage
                        if event.get('event_type')=='planning_failed':
                            stage='planning'
                            current.update(attempts_used=event['attempts_used'],next_attempt=event['next_attempt'],
                                           candidate_id=None,path_file=f'paths/{strategy}_{repeat:03d}.jsonl')
                        elif event.get('failure_stage')=='update':
                            stage='update'
                        f.write(json.dumps(event,ensure_ascii=False,allow_nan=False)+'\n'); f.flush()
                    path=active_path(raw,config,strategy,repeat,on_event=persist)
                write_json(output/f'paths/{strategy}_{repeat:03d}_status.json',{k:v for k,v in path.items() if k!='events'})
                def start_trial(trial):
                    nonlocal current_trial,stage
                    current_trial=trial; stage='evaluate'
                def set_stage(value):
                    nonlocal stage
                    stage=value
                def commit_trial(row,estimate):
                    nonlocal stage,current_trial,rows
                    if estimate is not None:
                        stage='estimate_write'
                        run_records.write_estimate(output,row['trial_id'],estimate)
                    stage='csv_write'; run_records.append_trial(output,row)
                    rows=run_records.read_trials(output)
                    stage='status_update'
                    run_records.write_running_status(output,dict(status='running',planned=planned,completed=len(rows)))
                    current_trial=None
                evaluate_path(raw,path,config,strategy,repeat,on_trial_start=start_trial,
                    on_trial_result=commit_trial,on_stage=set_stage)
        stage='summary'; summary=active_summary(rows)
        write_json(output/'summary.json',summary); write_csv(output/'summary.csv',summary)
        plot_active(output)
        status=dict(status='complete',planned=planned,completed=len(rows),success=sum(r['status']=='ok' for r in rows),failed=sum(r['status']!='ok' for r in rows),trajectories=config.base.repeats*len(config.strategies))
        write_json(output/'run_status.json',status)
        (output/'RESULTS.md').write_text('# W4顺序采样结果\n\n'+json.dumps(status,ensure_ascii=False,indent=2)+'\n\n预算含初始化、不可见与PnP失败；预测评分次数另记。每N为同一路径检查点，提前停止时使用当时全部已采数据，不消耗空余预算挑选结果。\n反馈停止仅用已观测的参数稳定性，不保证真值误差。成功条件下均值与失败率联合解释；每策略重复单位是repeat。无硬件可达性、碰撞和真实图像检测。\n',encoding='utf-8')
        write_json(output/'artifact_hashes.json',{p.relative_to(output).as_posix():digest(p) for p in sorted(output.rglob('*')) if p.is_file()})
        return status
    except (Exception,KeyboardInterrupt) as exc:
        persistence_errors=[]
        try: rows=run_records.read_trials(output)
        except (Exception,KeyboardInterrupt) as record_error:
            persistence_errors.append(f'{type(record_error).__name__}: {record_error}')
        committed=current_trial is not None and any(row['trial_id']==current_trial['trial_id'] for row in rows)
        record=None
        if current_trial is not None:
            record=dict(current_trial,stage=stage,committed=committed,
                error=dict(type=type(exc).__name__,message=str(exc)),**{metric:'' for metric in METRICS})
            name='post_commit_error.json' if committed else 'failed_trial.json'
            try: write_json(output/name,record)
            except (Exception,KeyboardInterrupt) as record_error:
                persistence_errors.append(f'{type(record_error).__name__}: {record_error}')
        (output/'traceback.txt').write_text(traceback.format_exc(),encoding='utf-8')
        write_json(output/'run_status.json',dict(status='failed',planned=planned,completed=len(rows),failure_stage=stage,
            current=current,current_trial=current_trial,failed_trial=None if committed else record,
            post_commit_error=record if committed else None,persistence_errors=persistence_errors,message=str(exc)))
        raise

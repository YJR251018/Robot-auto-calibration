"""固定故障/损坏挑战；只对全新输出或副本操作，不改输入运行。

这是开发验收runner，不是采样算法，也不把故障案例当独立性能重复。
"""
import argparse,csv,json,shutil,sys,subprocess,traceback
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import handeye.active_experiments as active
import handeye.active_sampling as sampling
from handeye import run_records
from handeye.active_verification import verify_active
from handeye.run_audit import audit_active
from handeye.m2_experiments import digest,write_json


def refresh(folder):
    write_json(folder/'artifact_hashes.json',{p.relative_to(folder).as_posix():digest(p)
        for p in folder.rglob('*') if p.is_file() and p.name!='artifact_hashes.json'})


def rows(folder):
    return run_records.read_trials(folder)


def save_rows(folder,values):
    with (folder/'trials.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(values[0])); writer.writeheader(); writer.writerows(values)


def fault_child(folder,stage,position,exception_name):
    config=active.ActiveConfig.from_dict(json.loads((ROOT/'configs/w4_active_smoke.json').read_text(encoding='utf-8')))
    config=replace(config,budgets=(12,),strategies=('random',))
    state={'repeat':None,'triggered':False}; original_data=active.make_pixel_data
    def data(cfg,repeat):
        state['repeat']=repeat
        return original_data(cfg,repeat)
    owner,name={'planning':(sampling,'choose_next'),'acquisition':(active,'measurement'),
        'update':(sampling,'calibrate_hand_eye'),'evaluate':(active,'trial_metrics'),
        'estimate_write':(run_records,'write_estimate'),'csv_write':(run_records,'append_trial'),
        'summary':(active,'active_summary')}[stage]
    original=getattr(owner,name); exception={'RuntimeError':RuntimeError,'KeyboardInterrupt':KeyboardInterrupt}[exception_name]
    def inject(*args,**kwargs):
        if not state['triggered'] and (stage=='summary' or state['repeat']==position):
            state['triggered']=True
            write_json(folder/'fault_trigger.json',dict(stage=stage,repeat=state['repeat'],exception=exception_name))
            raise exception(f'challenge {stage}/{position}/{exception_name}')
        return original(*args,**kwargs)
    with patch.object(active,'make_pixel_data',data),patch.object(owner,name,inject):
        try: active.run_active(config,folder)
        except (RuntimeError,KeyboardInterrupt):
            traceback.print_exc()
            # run_active已原样传播；验收子进程明确以1退出，父进程读取真实returncode。
            raise SystemExit(1)


def faults(output):
    config=active.ActiveConfig.from_dict(json.loads((ROOT/'configs/w4_active_smoke.json').read_text(encoding='utf-8')))
    config=replace(config,budgets=(12,),strategies=('random',))
    cases=[]
    for stage in ('planning','acquisition','update','evaluate','estimate_write','csv_write','summary'):
        for position in ((0,) if stage=='summary' else (0,1)):
            for exception in (RuntimeError,KeyboardInterrupt):
                case_id=f'{stage}_repeat{position}_{exception.__name__}'
                folder=output/case_id
                argv=[sys.executable,str(Path(__file__).resolve()),'--output',str(folder),'--fault-stage',stage,
                      '--fault-repeat',str(position),'--fault-exception',exception.__name__]
                process=subprocess.run(argv,cwd=ROOT,capture_output=True)
                (output/f'{case_id}.stdout.txt').write_bytes(process.stdout)
                (output/f'{case_id}.stderr.txt').write_bytes(process.stderr)
                trigger=json.loads((folder/'fault_trigger.json').read_text(encoding='utf-8')) if (folder/'fault_trigger.json').exists() else None
                actual_exit=process.returncode
                status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
                expected_committed=4 if stage=='summary' else position*2
                trial=f'random_{position:03d}_B12_PARK' if stage in ('evaluate','estimate_write','csv_write') else None
                current=status.get('current_trial')
                current_id=current.get('trial_id') if current else None
                try:
                    audit=audit_active(folder)
                    audit_ok=audit['result']=='INCOMPLETE_RECORD_CONSISTENT' and not audit['eligible_for_performance_analysis']
                    audit_error=None
                except Exception as exc:
                    audit_ok=False; audit_error=f'{type(exc).__name__}: {exc}'
                okay=(trigger is not None and trigger['exception']==exception.__name__ and actual_exit==1 and
                    status['status']=='failed' and status['failure_stage']==stage and
                    status['completed']==len(rows(folder))==expected_committed and current_id==trial and
                    (folder/'traceback.txt').exists() and audit_ok)
                cases.append(dict(case_id=case_id,kind='fault',stage=stage,repeat=None if stage=='summary' else position,exception=exception.__name__,
                    execution_mode='subprocess',argv=argv,triggered=trigger is not None,expected_exit=1,actual_exit=actual_exit,expected_committed=expected_committed,
                    actual_committed=status['completed'],current_trial_expected=trial,current_trial_actual=current_id,
                    audit_error=audit_error,verdict='PASS' if okay else 'FAIL',artifact=folder.relative_to(ROOT).as_posix()))
                write_json(output/'progress.json',cases)
                print(case_id+': '+cases[-1]['verdict'],flush=True)
    # 完整合法控制：证明该fixture确实可走到所有目标位置。
    control=output/'valid_control'; result=active.run_active(config,control)
    control_ok=result['success']==4 and verify_active(control)['result']=='PASS' and audit_active(control)['result']=='PASS'
    cases.append(dict(case_id='valid_fault_fixture_control',kind='control',verdict='PASS' if control_ok else 'FAIL',artifact=control.relative_to(ROOT).as_posix()))
    return cases


def mutations(output,source):
    cases=[]
    names=['planned','success','trajectories','coordinated_counts','missing_row','duplicate_id','method_label',
           'attempts_used','accepted','diagnostic_as_acquisition','missing_estimate','failure_zero','fabricated_failure',
           'estimate_matrix','summary_mean','summary_sd','partial_as_complete','unknown_schema','byte_hash']
    for name in names:
        folder=output/name
        # 空误差约束单独作用于真实拒收行，不与伪造失败状态混在一例。
        case_source=ROOT/'experiments/W4_active_20261123' if name=='failure_zero' else source
        shutil.copytree(case_source,folder)
        values=rows(folder); row=next(item for item in values if item['status']==('error' if name=='failure_zero' else 'ok'))
        status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
        if name in ('planned','success','trajectories'): status[name]+=1; write_json(folder/'run_status.json',status)
        elif name=='coordinated_counts':
            status.update(planned=999,completed=999,success=999,failed=0,trajectories=999); write_json(folder/'run_status.json',status)
        elif name=='missing_row': save_rows(folder,values[:-1])
        elif name=='duplicate_id': values[-1]['trial_id']=values[0]['trial_id']; save_rows(folder,values)
        elif name=='method_label': row['method']='TSAI' if row['method']=='PARK' else 'PARK'; save_rows(folder,values)
        elif name=='attempts_used': row['attempts_used']=str(int(row['attempts_used'])+1); save_rows(folder,values)
        elif name=='accepted': row['accepted']=str(int(row['accepted'])+1); save_rows(folder,values)
        elif name=='diagnostic_as_acquisition':
            path=next((folder/'paths').glob('*.jsonl'))
            log=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
            used=[event['candidate_id'] for event in log]
            diagnostic=dict(event_type='planning_failed',event_schema_version=1,acquisition_attempted=False,
                attempts_used=len(log),next_attempt=len(log)+1,candidate_id=None,accepted_ids=log[-1]['accepted_ids'],
                remaining_ids=sorted(set(range(120))-set(used)),error=dict(type='RuntimeError',message='synthetic'))
            with path.open('a',encoding='utf-8') as f: f.write(json.dumps(diagnostic)+'\n')
        elif name=='missing_estimate': (folder/f'estimates/{row["trial_id"]}.json').unlink()
        elif name in ('failure_zero','fabricated_failure'):
            if name=='fabricated_failure': row.update(status='error',failure_stage='solve',message='fabricated')
            for key in ('rotation_error_deg','translation_error_mm','point_rmse_mm','point_max_mm','closure_rotation_rmse_deg','closure_translation_rmse_mm'):
                row[key]='0' if name=='failure_zero' else ''
            save_rows(folder,values)
        elif name=='estimate_matrix':
            path=folder/f'estimates/{row["trial_id"]}.json'; value=json.loads(path.read_text(encoding='utf-8')); value['t_g_c'][0][3]+=.01; write_json(path,value)
        elif name.startswith('summary_'):
            path=folder/'summary.json'; value=json.loads(path.read_text(encoding='utf-8'))
            key='point_rmse_mm_mean' if name=='summary_mean' else 'point_rmse_mm_std'
            value[0][key]=(value[0][key] or 0)+1; write_json(path,value)
        elif name=='partial_as_complete':
            save_rows(folder,values[:1]); status.update(completed=1,success=1,failed=0); write_json(folder/'run_status.json',status)
        elif name=='unknown_schema': write_json(folder/'record_schema.json',dict(name='active_trial_records',version=999))
        elif name=='byte_hash': (folder/'RESULTS.md').write_text('changed',encoding='utf-8')
        if name!='byte_hash': refresh(folder)
        rejected={}; reasons={}
        for label,check in [('replay',verify_active),('independent_audit',audit_active)]:
            try: check(folder); rejected[label]=False
            except (Exception,KeyboardInterrupt) as exc:
                rejected[label]=True; reasons[label]=f'{type(exc).__name__}: {exc}'
        cases.append(dict(case_id=name,kind='mutation',expected='reject',rejected=rejected,reasons=reasons,
                          verdict='PASS' if all(rejected.values()) else 'FAIL',artifact=folder.relative_to(ROOT).as_posix()))
        write_json(output/'progress.json',cases)
        print(name+': '+cases[-1]['verdict'],flush=True)
    return cases


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',type=Path,required=True); parser.add_argument('--source',type=Path,default=ROOT/'experiments/W4_active_smoke_20261123')
    parser.add_argument('--mutations-only',action='store_true',help='只复核隔离的产物损坏挑战')
    parser.add_argument('--fault-stage',choices=('planning','acquisition','update','evaluate','estimate_write','csv_write','summary'))
    parser.add_argument('--fault-repeat',type=int,choices=(0,1),default=0)
    parser.add_argument('--fault-exception',choices=('RuntimeError','KeyboardInterrupt'),default='RuntimeError')
    args=parser.parse_args(); output=args.output.resolve()
    if not output.is_relative_to(ROOT) or output.is_relative_to(args.source.resolve()): parser.error('输出须为项目内输入目录外的新目录')
    if args.fault_stage:
        fault_child(output,args.fault_stage,args.fault_repeat,args.fault_exception)
        return
    output.mkdir(parents=True,exist_ok=False); (output/'faults').mkdir(); (output/'mutations').mkdir()
    result=([] if args.mutations_only else faults(output/'faults'))+mutations(output/'mutations',args.source.resolve())
    write_json(output/'challenges.json',result)
    with (output/'challenges.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['case_id','kind','verdict','artifact']); writer.writeheader()
        writer.writerows({key:row[key] for key in writer.fieldnames} for row in result)
    failures=[row['case_id'] for row in result if row['verdict']!='PASS']
    print(json.dumps(dict(faults=0 if args.mutations_only else 26,mutations=19,controls=0 if args.mutations_only else 1,failed=failures),ensure_ascii=False))
    if failures: raise SystemExit(1)
if __name__=='__main__': main()

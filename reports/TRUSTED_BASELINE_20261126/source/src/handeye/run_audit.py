"""只读交叉审计：独立计数/前缀/统计/齐次点计算；共享底层手眼求解器。

不导入active_experiments/active_sampling/evaluation/汇总函数。不是PnP分支
或候选排序的第二套实现；完整轨迹仍需verify_active重放。
"""
import csv,hashlib,json,math
from pathlib import Path
from statistics import mean,stdev

import numpy as np
from .calibration import CalibrationError,calibrate_hand_eye

METRICS=('rotation_error_deg','translation_error_mm','point_rmse_mm','point_max_mm',
         'closure_rotation_rmse_deg','closure_translation_rmse_mm')
ATOL=1e-9
RTOL=1e-10


def require(condition,message):
    if not condition: raise ValueError(message)


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def read_csv(path):
    path=Path(path)
    if not path.exists(): return []
    data=path.read_bytes()
    require(bool(data) and data.endswith(b'\n'),'CSV不完整')
    with path.open(encoding='utf-8',newline='') as f:
        reader=csv.DictReader(f,strict=True); rows=list(reader)
        require(bool(reader.fieldnames) and len(set(reader.fieldnames))==len(reader.fieldnames),'CSV表头错误')
    require(all(None not in row and all(v is not None for v in row.values()) for row in rows),'CSV残行')
    return rows


def integer(value,name):
    require(type(value) is int and value>=0,f'{name}须为非负整数')
    return value


def close(actual,expected,label):
    if expected is None:
        require(actual is None,f'{label}应为null'); return
    require(not isinstance(actual,bool),f'{label}类型非法')
    try: value=float(actual)
    except (TypeError,ValueError) as exc: raise ValueError(f'{label}非数值') from exc
    require(math.isfinite(value) and math.isclose(value,expected,rel_tol=RTOL,abs_tol=ATOL),f'{label}不一致')


def pose(value):
    value=np.asarray(value,dtype=float)
    require(value.shape==(4,4) and np.isfinite(value).all(),'非法位姿形状/有限性')
    require(np.allclose(value[3],[0,0,0,1],rtol=0,atol=1e-8),'非法齐次末行')
    r=value[:3,:3]
    require(np.allclose(r.T@r,np.eye(3),rtol=0,atol=1e-8) and abs(np.linalg.det(r)-1)<1e-8,'非法旋转')
    return value


def angle(r):
    # atan2形式与生产代码的Rotation.magnitude交叉，不在近零使用acos。
    skew=np.array([r[2,1]-r[1,2],r[0,2]-r[2,0],r[1,0]-r[0,1]])
    return math.atan2(float(np.linalg.norm(skew)),float(np.trace(r)-1))


def compute_metrics(estimate,raw):
    x=pose(estimate); truth=pose(raw['x_true']); y=pose(raw['y_true'])
    points=np.column_stack((raw['points'],np.ones(len(raw['points']))))
    target=(y@points.T).T[:,:3]
    distances=[]; rotations=[]; translations=[]
    for g,q in zip(raw['holdout_g'],raw['holdout_q']):
        closure=pose(g)@x@pose(q)
        predicted=(closure@points.T).T[:,:3]
        distances.extend(np.linalg.norm(predicted-target,axis=1).tolist())
        rotations.append(angle(closure[:3,:3]@y[:3,:3].T))
        translations.append(float(np.linalg.norm(closure[:3,3]-y[:3,3])))
    require(bool(distances),'留出集为空')
    return dict(rotation_error_deg=math.degrees(angle(x[:3,:3]@truth[:3,:3].T)),
        translation_error_mm=float(np.linalg.norm(x[:3,3]-truth[:3,3]))*1000,
        point_rmse_mm=math.sqrt(mean(d*d for d in distances))*1000,point_max_mm=max(distances)*1000,
        closure_rotation_rmse_deg=math.degrees(math.sqrt(mean(a*a for a in rotations))),
        closure_translation_rmse_mm=math.sqrt(mean(t*t for t in translations))*1000)


def quantile(values,p):
    values=sorted(values); location=(len(values)-1)*p
    i=math.floor(location); j=math.ceil(location)
    return values[i]+(values[j]-values[i])*(location-i)


def stats(values):
    return dict(mean=mean(values) if values else None,std=stdev(values) if len(values)>1 else None,
        median=quantile(values,.5) if values else None,q25=quantile(values,.25) if values else None,
        q75=quantile(values,.75) if values else None,max=max(values) if values else None)


def audit_active(folder):
    folder=Path(folder).resolve(); status=read_json(folder/'run_status.json'); config=read_json(folder/'config.json')
    complete=status.get('status')=='complete'
    require(status.get('status') in ('complete','failed','running','partial'),'非法运行状态')
    schema='legacy'
    if (folder/'record_schema.json').exists():
        record=read_json(folder/'record_schema.json')
        require(record.get('name')=='active_trial_records' and type(record.get('version')) is int and record['version']==1,'未知schema')
        schema='active_trial_records/v1'
    if complete:
        hashes=read_json(folder/'artifact_hashes.json')
        actual={p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}-{'artifact_hashes.json'}
        require(set(hashes)==actual,'完整产物清单不同')
        for name,digest in hashes.items():
            path=(folder/name).resolve()
            require(path.is_relative_to(folder) and hashlib.sha256(path.read_bytes()).hexdigest()==digest,'产物哈希不同')
    base=config['base']; repeats=integer(base['repeats'],'repeats')
    budgets=config['budgets']; strategies=config['strategies']; methods=base['methods']; initial=config['initial_count']
    require(repeats>=2 and budgets and strategies and methods,'空配置')
    require(len(set(budgets))==len(budgets) and all(type(b) is int and initial<=b<=base['candidate_count'] for b in budgets),'非法预算')
    require(len(set(strategies))==len(strategies) and set(strategies)<={'random','rotation_farthest','visibility_coverage','feedback'},'非法策略')
    require(len(set(methods))==len(methods) and set(methods)<={'PARK','TSAI'},'非法方法')
    plan=[(r,s,b,m,f'{s}_{r:03d}_B{b}_{m}') for r in range(repeats) for s in strategies for b in budgets for m in methods]
    require(type(status.get('planned')) is int and status['planned']==len(plan),'planned计数错误')
    raws={}; paths={}; totals=0; diagnostics=0
    for r in range(repeats):
        raw_file=folder/f'raw/repeat_{r:03d}.npz'
        if not raw_file.exists():
            require(not complete,'缺原始数据'); continue
        with np.load(raw_file,allow_pickle=False) as a: raw={key:a[key] for key in a.files}
        require(len(raw['g'])==base['candidate_count'] and len(raw['holdout_g'])==base['holdout_count'],'原始数据数量错误')
        require(np.isfinite(raw['pixels']).all() and np.isfinite(raw['standard_noise']).all(),'原始像素非有限')
        residual=np.max(np.abs(raw['g']@raw['x_true']@raw['q_true']-raw['y_true']))
        require(residual<1e-12,'理想几何闭环失败')
        raws[r]=raw; common=None
        for s in strategies:
            path_file=folder/f'paths/{s}_{r:03d}.jsonl'
            if not path_file.exists():
                require(not complete,'缺采集路径'); continue
            text=path_file.read_text(encoding='utf-8')
            require(not text or text.endswith('\n'),'路径残行')
            log=[json.loads(line) for line in text.splitlines()]
            acquisitions=[]; accepted=[]; used=[]
            for event in log:
                if event.get('event_type')=='planning_failed':
                    require(not complete and event.get('event_schema_version')==1,'完整路径含规划失败/未知诊断')
                    require(event.get('acquisition_attempted') is False and event.get('candidate_id') is None,'诊断被计入采集')
                    require(event['attempts_used']==len(used) and event['next_attempt']==len(used)+1,'诊断预算错误')
                    require(event['accepted_ids']==accepted and event['remaining_ids']==sorted(set(range(len(raw['g'])))-set(used)),'诊断上下文错误')
                    diagnostics+=1; continue
                require('event_type' not in event,'未知事件类型')
                i=integer(event['candidate_id'],'candidate_id')
                require(i<len(raw['g']) and i not in used,'候选越界/重复')
                require(event['attempt']==len(used)+1,'采集序号错误')
                if len(used)<initial: require(i==len(used) and event['decision']=='common_initialization','初始化ID错误')
                else: require([x['id'] for x in event['scores']]==sorted(set(range(len(raw['g'])))-set(used)),'评分候选集错误')
                used.append(i); acquisitions.append(event)
                obs=event['observation']; require(obs['status'] in ('ok','error','unexpected'),'观测状态非法')
                if obs['status']=='ok':
                    accepted.append(i); q=pose(obs['q'])
                    p=np.column_stack((raw['points'],np.ones(len(raw['points']))))
                    camera=(q@p.T).T[:,:3]; require(np.all(camera[:,2]>base['camera']['depth_epsilon']),'接受观测深度非法')
                    pixels=camera[:,:2]/camera[:,2,None]*[base['camera']['fx'],base['camera']['fy']]+[base['camera']['cx'],base['camera']['cy']]
                    observed=raw['pixels'][i]+config['pixel_sigma']*raw['standard_noise'][i]
                    rmse=float(np.sqrt(np.mean(np.sum((pixels-observed)**2,axis=1))))
                    close(obs['rmse_px'],rmse,'观测重投影RMSE')
                elif obs['status']=='unexpected': require(not complete,'完整运行含程序观测异常')
                else: require(obs['q'] is None and obs['reason'],'拒收观测非法')
                if 'accepted_ids' in event: require(event['accepted_ids']==accepted,'接收ID记录错误')
            require(len(used)<=max(budgets),'超过实际尝试预算')
            if complete:
                require(len(used)>=initial,'完整路径初始化不足')
                observations=[event['observation'] for event in acquisitions[:initial]]
                if common is None: common=observations
                else: require(common==observations,'共同初始化不一致')
                state=read_json(folder/f'paths/{s}_{r:03d}_status.json')
                termination=state['termination']; require(termination in ('budget','observed_stability','initialization_failed'),'路径停止状态非法')
                require(state['initialization_failed']==(termination=='initialization_failed'),'初始化标记不一致')
                if termination=='budget': require(len(used)==max(budgets),'预算路径提前缺失')
                if termination=='initialization_failed': require(len(used)==initial and acquisitions[-1]['x_est'] is None and acquisitions[-1]['update_error'],'初始化失败证据不足')
                if termination=='observed_stability':
                    require(s=='feedback' and len(accepted)>=config['stop_min_accepted'] and acquisitions[-1]['stable_updates']>=config['stable_updates'],'早停规则错误')
                    require(mean(e['observation']['rmse_px'] for e in acquisitions if e['observation']['status']=='ok')<1.,'早停残差不满足')
            paths[r,s]=acquisitions; totals+=len(used)
    rows=read_csv(folder/'trials.csv'); ids=[row['trial_id'] for row in rows]
    require(len(ids)==len(set(ids)),'重复trial_id')
    require(type(status.get('completed')) is int and status['completed']==len(rows),'completed与CSV不同')
    if complete: require(ids==[entry[4] for entry in plan],'评价计划行缺失/错序')
    else: require(ids==[entry[4] for entry in plan[:len(rows)]],'未完成CSV不是计划前缀')
    groups={}; committed=set(); max_delta=0.
    for row,(r,s,b,m,tid) in zip(rows,plan):
        require(row['trial_id']==tid and row['strategy']==s and row['method']==m and int(row['repeat'])==r and int(row['budget'])==b and row['condition']==f'budget{b}','试次字段错配')
        prefix=paths[r,s][:b]; good=[e for e in prefix if e['observation']['status']=='ok']
        for key,expected in dict(attempts_used=len(prefix),accepted=len(good),n_samples=len(good),acquisition_failures=len(prefix)-len(good),planning_evaluations=sum(len(e['scores']) for e in prefix)).items():
            require(int(row[key])==expected,f'{key}预算/分母错误')
        state=read_json(folder/f'paths/{s}_{r:03d}_status.json')
        require(row['termination']==(state['termination'] if len(prefix)==len(paths[r,s]) else 'checkpoint'),'检查点停止原因错误')
        require(row['status'] in ('ok','error'),'试次状态非法')
        expected_error='initialization' if state['initialization_failed'] else ''
        if not expected_error:
            try: estimate=calibrate_hand_eye(raws[r]['g'][[e['candidate_id'] for e in good]],np.asarray([e['observation']['q'] for e in good]),method=m)
            except (CalibrationError,ValueError): expected_error='solve'
        require(row['status']==('error' if expected_error else 'ok') and row['failure_stage']==expected_error,'失败状态不符合观测/求解')
        if expected_error: require(all(row[key]=='' for key in METRICS),'失败误差必须为空')
        else:
            saved=read_json(folder/f'estimates/{tid}.json'); x=pose(saved['t_g_c'])
            require(np.allclose(x,estimate,atol=1e-12,rtol=0),'成功估计不符合观测')
            metrics=compute_metrics(x,raws[r])
            for key,value in metrics.items():
                close(row[key],value,key); max_delta=max(max_delta,abs(float(row[key])-value))
            committed.add(tid)
        groups.setdefault((s,m,b),[]).append(row)
    if complete:
        counts=dict(success=sum(r['status']=='ok' for r in rows),failed=sum(r['status']=='error' for r in rows),trajectories=len(paths))
        for key,value in counts.items(): require(type(status.get(key)) is int and status[key]==value,f'{key}计数错误')
        summaries=read_json(folder/'summary.json'); require(len(summaries)==len(groups),'汇总分组错误')
        keys=[]
        for summary in summaries:
            key=(summary['strategy'],summary['method'],summary['budget']); keys.append(key)
            require(key in groups,'未知汇总组'); group=groups[key]; ok=[r for r in group if r['status']=='ok']
            require(summary['total']==len(group) and summary['success']==len(ok) and summary['failed']==len(group)-len(ok),'汇总分母错误')
            close(summary['failure_rate'],(len(group)-len(ok))/len(group),'失败率')
            for metric in METRICS:
                for suffix,value in stats([float(row[metric]) for row in ok]).items(): close(summary[metric+'_'+suffix],value,metric+'_'+suffix)
        require(len(set(keys))==len(keys),'重复汇总组')
        summary_csv=read_csv(folder/'summary.csv'); require(len(summary_csv)==len(summaries),'汇总CSV长度错误')
        for row,expected in zip(summary_csv,summaries):
            require(set(row)==set(expected),'汇总CSV字段错误')
            for key,value in expected.items():
                if value is None: require(row[key]=='','汇总CSV空值错误')
                elif isinstance(value,(int,float)): close(row[key],value,'汇总CSV '+key)
                else: require(row[key]==value,'汇总CSV标签错误')
    else:
        require(not status.get('persistence_errors'),'失败时CSV/持久化不一致')
        failed=read_json(folder/'failed_trial.json') if (folder/'failed_trial.json').exists() else None
        post=read_json(folder/'post_commit_error.json') if (folder/'post_commit_error.json').exists() else None
        require(not(failed and post),'未提交/提交后错误同时存在')
        if failed:
            require(failed['trial_id'] not in ids and failed['committed'] is False and all(failed[key]=='' for key in METRICS),'未提交异常试次非法')
            require(len(rows)<len(plan) and failed['trial_id']==plan[len(rows)][4],'异常试次不是下一计划项')
        if post: require(post['trial_id'] in ids and post['committed'] is True,'提交后错误不匹配CSV')
        if status.get('failure_stage')=='summary': require(status.get('current_trial') is None and failed is None,'summary冒用最后试次')
    orphans=[p.name for p in (folder/'estimates').glob('*') if p.stem not in committed]
    return dict(result='PASS' if complete else 'INCOMPLETE_RECORD_CONSISTENT',eligible_for_performance_analysis=complete,
        schema=schema,rows=len(rows),paths=len(paths),actual_attempts=totals,diagnostic_events=diagnostics,
        max_metric_delta=max_delta,uncommitted_estimates=orphans,
        independent_scope='counts/prefixes/statistics/homogeneous-point metrics; shared calibration; PnP branches and scoring require trajectory replay')

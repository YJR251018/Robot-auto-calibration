"""W4按保存像素重放整个决策轨迹，检验预算、初始、评分、失败及估计。"""
import csv,json
from pathlib import Path
import numpy as np
from .active_experiments import ActiveConfig,active_path,active_summary,evaluate_path
from .m2_experiments import digest

def verify_active(folder):
    folder=Path(folder).resolve()
    def read(name): return json.loads((folder/name).read_text(encoding='utf-8'))
    status=read('run_status.json')
    if status['status']!='complete': raise ValueError('W4未完成')
    hashes=read('artifact_hashes.json')
    if set(hashes)!={p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}-{'artifact_hashes.json'}: raise ValueError('产物清单不同')
    for name,h in hashes.items():
        p=(folder/name).resolve()
        if not p.is_relative_to(folder) or digest(p)!=h: raise ValueError('产物哈希不同')
    if (folder/'record_schema.json').exists():
        schema=read('record_schema.json')
        if schema.get('name')!='active_trial_records' or type(schema.get('version')) is not int or schema['version']!=1:
            raise ValueError('未知记录版本')
    config=ActiveConfig.from_dict(read('config.json')); all_rows=[]; attempts=0; path_count=0
    for repeat in range(config.base.repeats):
        with np.load(folder/f'raw/repeat_{repeat:03d}.npz',allow_pickle=False) as a: raw={k:a[k] for k in a.files}
        initial=None
        for strategy in config.strategies:
            path=active_path(raw,config,strategy,repeat)
            with (folder/f'paths/{strategy}_{repeat:03d}.jsonl').open(encoding='utf-8') as f: saved=[json.loads(line) for line in f]
            if path['events']!=saved: raise ValueError('顺序决策/观测/评分重放不同')
            if read(f'paths/{strategy}_{repeat:03d}_status.json')!={k:v for k,v in path.items() if k!='events'}: raise ValueError('路径状态不同')
            ids=[e['candidate_id'] for e in saved]
            if len(ids)!=len(set(ids)) or ids[:config.initial_count]!=list(range(config.initial_count)) or len(ids)>max(config.budgets): raise ValueError('初始化/预算/重复ID错误')
            observations=[e['observation'] for e in saved[:config.initial_count]]
            if initial is None: initial=observations
            elif initial!=observations: raise ValueError('共同初始化观测不同')
            results,estimates=evaluate_path(raw,path,config,strategy,repeat)
            for tid,estimate in estimates.items():
                if read(f'estimates/{tid}.json')!=estimate: raise ValueError('估计重放不同')
            all_rows.extend(results); attempts+=len(ids); path_count+=1
    with (folder/'trials.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    expected=[{k:str(v) for k,v in r.items()} for r in all_rows]
    if rows!=expected: raise ValueError('评价CSV缺失、重复或重放不同')
    if read('summary.json')!=active_summary(all_rows): raise ValueError('分预算统计不同')
    expected_counts=dict(planned=config.base.repeats*len(config.strategies)*len(config.budgets)*len(config.base.methods),
        completed=len(all_rows),success=sum(r['status']=='ok' for r in all_rows),
        failed=sum(r['status']!='ok' for r in all_rows),trajectories=path_count)
    if path_count!=config.base.repeats*len(config.strategies): raise ValueError('轨迹计数不同')
    if any(type(status.get(name)) is not int or status[name]!=value for name,value in expected_counts.items()):
        raise ValueError('运行计数与配置/重放不同')
    return dict(result='PASS',evaluation_trials=len(rows),replayed_successes=sum(r['status']=='ok' for r in rows),
                replayed_trajectories=path_count,replayed_attempts=attempts,note='重放全部路径而非只重算末次估计；未增加独立样本数')

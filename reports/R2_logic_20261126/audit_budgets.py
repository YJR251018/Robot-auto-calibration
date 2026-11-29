"""直接解析JSONL/CSV，独立交叉核对正常路径预算与统计分母。"""
import csv,json,math
from pathlib import Path
from statistics import mean,stdev

ROOT=Path(__file__).resolve().parents[2]
METRICS=('rotation_error_deg','translation_error_mm','point_rmse_mm','point_max_mm',
         'closure_rotation_rmse_deg','closure_translation_rmse_mm')
names=['W4_active_20261123']+[f'W5_{variant}_20261123' for variant in ('margin0','margin48','scene2','pixel05')]+['R2_active_smoke_20261126']
results=[]
for name in names:
    folder=ROOT/'experiments'/name
    config=json.loads((folder/'config.json').read_text(encoding='utf-8'))
    paths={}
    for repeat in range(config['base']['repeats']):
        for strategy in config['strategies']:
            events=[json.loads(line) for line in (folder/f'paths/{strategy}_{repeat:03d}.jsonl').read_text(encoding='utf-8').splitlines()]
            accepted=[]; ids=[]
            for position,event in enumerate(events,1):
                assert 'event_type' not in event and event['attempt']==position
                ids.append(event['candidate_id'])
                if event['observation']['status']=='ok':
                    accepted.append(event['candidate_id'])
                assert event['accepted_ids']==accepted
            assert len(ids)==len(set(ids)) and ids[:config['initial_count']]==list(range(config['initial_count']))
            assert len(ids)<=max(config['budgets'])
            paths[(repeat,strategy)]=events
    with (folder/'trials.csv').open(encoding='utf-8',newline='') as handle:
        rows=list(csv.DictReader(handle))
    assert len(rows)==config['base']['repeats']*len(config['strategies'])*len(config['budgets'])*len(config['base']['methods'])
    assert len({row['trial_id'] for row in rows})==len(rows)
    groups={}
    for row in rows:
        budget=int(row['budget']); events=paths[(int(row['repeat']),row['strategy'])][:budget]
        accepted=sum(event['observation']['status']=='ok' for event in events)
        assert int(row['attempts_used'])==len(events)
        assert int(row['accepted'])==int(row['n_samples'])==accepted
        assert int(row['acquisition_failures'])==len(events)-accepted
        assert int(row['planning_evaluations'])==sum(len(event['scores']) for event in events)
        assert row['status'] in ('ok','error')
        assert all(math.isfinite(float(row[metric])) if row['status']=='ok' else row[metric]=='' for metric in METRICS)
        groups.setdefault((row['strategy'],row['method'],budget),[]).append(row)
    summaries=json.loads((folder/'summary.json').read_text(encoding='utf-8'))
    assert len(summaries)==len(groups)
    for summary in summaries:
        group=groups[(summary['strategy'],summary['method'],summary['budget'])]
        success=[row for row in group if row['status']=='ok']
        assert len(group)==config['base']['repeats']
        assert summary['total']==len(group) and summary['success']==len(success)
        assert summary['failed']==len(group)-len(success)
        assert math.isclose(summary['failure_rate'],1-len(success)/len(group),abs_tol=1e-15)
        for metric in METRICS:
            values=[float(row[metric]) for row in success]
            for suffix,expected in [('mean',mean(values) if values else None),('std',stdev(values) if len(values)>1 else None)]:
                actual=summary[metric+'_'+suffix]
                assert actual is None if expected is None else math.isclose(actual,expected,rel_tol=1e-12,abs_tol=1e-10)
    results.append(dict(run=name,rows=len(rows),paths=len(paths),attempts=sum(map(len,paths.values())),
                        success=sum(row['status']=='ok' for row in rows),failed=sum(row['status']=='error' for row in rows)))
result=dict(result='PASS',runs=results,note='Standard-library parsing/counts/mean/sample-SD; no evaluate_path or active_summary imported. Replays are not independent samples.')
(Path(__file__).parent/'budget_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))

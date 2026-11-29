"""从落盘证据生成跨进程比较、图表与汇总；不运行新科研试次。"""
import csv,json,math
from pathlib import Path
from statistics import mean
import numpy as np

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent

def read(path): return json.loads(path.read_text(encoding='utf-8'))
def save(path,value): path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def rows(path):
    with path.open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))

first=ROOT/'experiments/TRUSTED_BASELINE_20261126_sigma0.3'
second=ROOT/'experiments/TRUSTED_BASELINE_20261126_cross_process'
checks={name:read(first/name)==read(second/name) for name in ('config.json','run_status.json','record_schema.json','summary.json','code_hashes.json')}
checks['trials']=rows(first/'trials.csv')==rows(second/'trials.csv')
for p in (first/'paths').glob('*'):
    checks['paths/'+p.name]=p.read_bytes()==(second/'paths'/p.name).read_bytes()
for p in (first/'estimates').glob('*.json'):
    checks['estimates/'+p.name]=read(p)==read(second/'estimates'/p.name)
for p in (first/'raw').glob('*.npz'):
    with np.load(p,allow_pickle=False) as a,np.load(second/'raw'/p.name,allow_pickle=False) as b:
        checks['raw/'+p.name]=set(a.files)==set(b.files) and all(np.array_equal(a[k],b[k]) for k in a.files)
assert all(checks.values()),checks
save(OUT/'cross_process_comparison.json',dict(result='PASS',checks=checks,
    excluded='plots/PDF metadata, compression timestamps; no additional independent repeats'))
paired=[]
for repeat in range(2):
    with np.load(ROOT/f'experiments/TRUSTED_BASELINE_20261126_sigma0.1/raw/repeat_{repeat:03d}.npz',allow_pickle=False) as a:
        for sigma in ('0.3','0.5'):
            with np.load(ROOT/f'experiments/TRUSTED_BASELINE_20261126_sigma{sigma}/raw/repeat_{repeat:03d}.npz',allow_pickle=False) as b:
                assert all(np.array_equal(a[k],b[k]) for k in a.files)
            paired.append(dict(repeat=repeat,sigma=sigma,raw_arrays_identical=True))
save(OUT/'paired_raw_check.json',dict(result='PASS',checks=paired))

cases=read(ROOT/'experiments/TRUSTED_BASELINE_20261126_challenges_final/challenges.json')
assert len([x for x in cases if x['kind']=='fault'])==26
assert len([x for x in cases if x['kind']=='mutation'])==19
assert all(x['verdict']=='PASS' for x in cases)
table=[]; audits=[]
for sigma in ('0.1','0.3','0.5'):
    run=ROOT/f'experiments/TRUSTED_BASELINE_20261126_sigma{sigma}'
    values=rows(run/'trials.csv')
    for strategy in ('random','rotation_farthest','visibility_coverage','feedback'):
        for budget in (12,20,30):
            group=[x for x in values if x['strategy']==strategy and x['method']=='PARK' and int(x['budget'])==budget]
            ok=[x for x in group if x['status']=='ok']
            table.append(dict(sigma=float(sigma),strategy=strategy,budget=budget,total=len(group),success=len(ok),
                failure_rate=1-len(ok)/len(group),point_rmse_mm_mean=mean(float(x['point_rmse_mm']) for x in ok) if ok else None,
                attempts_mean_all=mean(int(x['attempts_used']) for x in group)))
with (OUT/'plot_data.csv').open('w',encoding='utf-8',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(table[0])); writer.writeheader(); writer.writerows(table)
for name in ['W4_active','W5_margin0','W5_margin48','W5_scene2','W5_pixel05','sigma0.1','sigma0.3','sigma0.5']:
    value=read(OUT/f'{name}_audit.json'); assert value['result']=='PASS'; audits.append(dict(run=name,**value))
save(OUT/'audit_comparison.json',dict(result='PASS',runs=audits))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
def export(fig,name):
    try:
        fig.savefig(OUT/f'{name}.png',dpi=160); fig.savefig(OUT/f'{name}.pdf')
    finally: plt.close(fig)

faults=[x for x in cases if x['kind']=='fault']
matrix=np.array([[x['triggered'],x['actual_exit']==x['expected_exit'],x['actual_committed']==x['expected_committed'],x['current_trial_actual']==x['current_trial_expected'],x['audit_error'] is None] for x in faults],dtype=int)
fig,ax=plt.subplots(figsize=(10,10),layout='constrained'); ax.imshow(matrix,vmin=0,vmax=1,cmap='RdYlGn',aspect='auto')
ax.set_xticks(range(5),['Triggered','OS exit','Rows retained','Trial context','Audit'])
ax.set_yticks(range(len(faults)),[x['case_id'] for x in faults],fontsize=7)
ax.set_xticks(np.arange(-.5,5,1),minor=True); ax.set_yticks(np.arange(-.5,len(faults),1),minor=True)
ax.grid(which='minor',color='white',linewidth=.8); ax.tick_params(which='minor',length=0)
ax.set_title('26 predefined fault cases (1 = matched expectation)'); export(fig,'fault_matrix')

mutations=[x for x in cases if x['kind']=='mutation']
fig,ax=plt.subplots(figsize=(9,8),layout='constrained'); ax.imshow([[x['rejected']['replay'],x['rejected']['independent_audit']] for x in mutations],vmin=0,vmax=1,cmap='RdYlGn',aspect='auto')
ax.set_xticks([0,1],['Trajectory replay','Independent audit']); ax.set_yticks(range(len(mutations)),[x['case_id'] for x in mutations],fontsize=8)
ax.set_xticks(np.arange(-.5,2,1),minor=True); ax.set_yticks(np.arange(-.5,len(mutations),1),minor=True)
ax.grid(which='minor',color='white',linewidth=.8); ax.tick_params(which='minor',length=0)
ax.set_title('19 corruption cases (1 = rejected as expected)'); export(fig,'mutation_matrix')

fig,ax=plt.subplots(figsize=(9,4),layout='constrained')
ax.bar([x['run'] for x in audits],[x['max_metric_delta']/1e-9 for x in audits]); ax.axhline(1,color='red',linestyle='--')
ax.tick_params(axis='x',rotation=30); ax.set(ylabel='Largest numeric delta / unit-specific absolute tolerance',title='Independent metric cross-check (diagnostic, not calibration accuracy)')
export(fig,'audit_numeric_differences')

fig,axes=plt.subplots(1,3,figsize=(14,4.5),layout='constrained')
for strategy in ('random','rotation_farthest','visibility_coverage','feedback'):
    values=sorted([x for x in table if x['budget']==30 and x['strategy']==strategy],key=lambda x:x['sigma'])
    for ax,key in zip(axes,('failure_rate','point_rmse_mm_mean','attempts_mean_all')):
        ax.plot([x['sigma'] for x in values],[x[key] if x[key] is not None else math.nan for x in values],marker='o',label=strategy)
for ax,label in zip(axes,('Failures / 2 repeats','Successful held-out RMSE (mm)','Mean attempts, all repeats')):
    ax.set(xlabel='Pixel sigma per coordinate (pixel)',ylabel=label); ax.grid(alpha=.2)
axes[0].set_ylim(0,1)
axes[-1].legend(fontsize=7); fig.suptitle('Smoke validation only: PARK, budget 30, n=2; no inferential CI')
export(fig,'smoke_overview')
save(OUT/'delivery_results.json',dict(result='PASS',faults=26,mutations=19,controls=1,
    smoke_rows=144,smoke_paths=24,smoke_attempts=sum(read(OUT/f'sigma{s}_audit.json')['actual_attempts'] for s in ('0.1','0.3','0.5')),
    legacy_rows=sum(x['rows'] for x in audits[:5]),legacy_paths=sum(x['paths'] for x in audits[:5]),
    legacy_attempts=sum(x['actual_attempts'] for x in audits[:5]),max_numeric_delta=max(x['max_metric_delta'] for x in audits)))
print(json.dumps(read(OUT/'delivery_results.json'),ensure_ascii=False,indent=2))

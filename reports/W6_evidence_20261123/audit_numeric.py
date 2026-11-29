"""独立齐次点复算和两个进程的完整数值对照；不重新调用被测误差函数。"""
from pathlib import Path
import csv,json
import numpy as np

ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'reports/W6_evidence_20261123'
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def rows(folder):
    with (folder/'trials.csv').open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))

comparisons={}
for prefix in ('W3_pixels_smoke_20261123','W4_active_smoke_20261123'):
    first,second=ROOT/'experiments'/prefix,ROOT/'experiments'/(prefix+'_b')
    for filename in ('trials.csv','summary.json','summary.csv'):
        assert (first/filename).read_bytes()==(second/filename).read_bytes(),(prefix,filename)
    for path in (first/'raw').glob('*.npz'):
        with np.load(path,allow_pickle=False) as a,np.load(second/'raw'/path.name,allow_pickle=False) as b:
            assert set(a.files)==set(b.files)
            for k in a.files: np.testing.assert_array_equal(a[k],b[k])
    for subfolder in ('frames','paths','estimates'):
        if not (first/subfolder).exists(): continue
        for p in (first/subfolder).iterdir():
            assert p.read_bytes()==(second/subfolder/p.name).read_bytes(),p
    comparisons[prefix]=dict(result='PASS',identical_evaluation_trials=len(rows(first)))

audits={}
for name in ('W3_pixels_20261123','W4_active_20261123'):
    folder=ROOT/'experiments'/name; trials=rows(folder); raw_sets={}; maxdiff=0.; checked=0; pnperror=0.; pnpframes=0
    for p in (folder/'raw').glob('*.npz'):
        with np.load(p,allow_pickle=False) as a: raw_sets[int(p.stem.split('_')[1])]={k:a[k] for k in a.files}
    for row in trials:
        if row['status']!='ok':
            assert row['point_rmse_mm']==''; continue
        raw=raw_sets[int(row['repeat'])]
        estimate_path=folder/'estimates'/(row['trial_id']+'.json')
        x=np.asarray(read(estimate_path)['t_g_c'])
        h=np.column_stack([raw['points'],np.ones(len(raw['points']))]).T
        predicted=(raw['holdout_g']@x@raw['holdout_q'])@h
        expected=raw['y_true']@h
        value=np.sqrt(np.mean(np.sum((predicted[:,:3]-expected[None,:3])**2,axis=1)))*1000
        maxdiff=max(maxdiff,abs(value-float(row['point_rmse_mm']))); checked+=1
    if name.startswith('W3'):
        for p in (folder/'frames').glob('*.json'):
            repeat=int(p.stem.split('_')[-1]); sigma=float(p.stem.split('_')[0][5:]); raw=raw_sets[repeat]
            h=np.column_stack([raw['points'],np.ones(len(raw['points']))]).T
            config=read(folder/'config.json')['camera']; K=np.array([[config['fx'],0,config['cx']],[0,config['fy'],config['cy']],[0,0,1]])
            for frame in read(p):
                if frame['status']!='ok': continue
                candidate=frame['candidate_id']; q=np.asarray(frame['t_c_t']); projected=K@(q@h)[:3]
                uv=(projected[:2]/projected[2]).T
                obs=raw['pixels'][candidate]+sigma*raw['standard_noise'][candidate]
                residual=np.sqrt(np.mean(np.sum((uv-obs)**2,axis=1)))
                pnperror=max(pnperror,abs(residual-frame['rmse_px'])); pnpframes+=1
    assert maxdiff<1e-10 and pnperror<1e-8
    audits[name]=dict(checked_successful_metrics=checked,max_rmse_difference_mm=maxdiff,checked_pnp_residuals=pnpframes,max_reprojection_rmse_difference_px=pnperror)
result=dict(result='PASS',independent_process_comparisons=comparisons,independent_numeric_audits=audits)
(OUT/'numeric_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))

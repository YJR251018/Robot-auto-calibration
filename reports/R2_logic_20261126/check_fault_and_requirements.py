"""独立按日志字段计数，并给出姿态分散不保证旋转轴覆盖的反例。"""
import csv,json
from pathlib import Path
import sys
import numpy as np
from scipy.spatial.transform import Rotation

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from handeye.active_sampling import choose_next
from handeye.calibration import motion_diagnostics
from handeye.camera import Camera

folder=ROOT/'experiments/R2_planning_fault_20261126'
status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
events=[json.loads(line) for line in (folder/'paths/random_001.jsonl').read_text(encoding='utf-8').splitlines()]
# 不复用evaluate_path或其预算统计；诊断事件既无attempt也无observation。
attempts=[event for event in events if 'attempt' in event and 'observation' in event]
diagnostics=[event for event in events if event.get('event_type')=='planning_failed']
with (folder/'trials.csv').open(encoding='utf-8',newline='') as f:
    previous=list(csv.DictReader(f))
assert status['status']=='failed' and status['failure_stage']=='planning'
assert status['planned']==4 and status['completed']==len(previous)==2
assert len(attempts)==8 and len(diagnostics)==1
failure=diagnostics[0]
assert failure['attempts_used']==len(attempts) and failure['next_attempt']==9
assert failure['acquisition_attempted'] is False and failure['candidate_id'] is None
assert failure['accepted_ids']==[e['candidate_id'] for e in attempts if e['observation']['status']=='ok']
assert failure['remaining_ids']==sorted(set(range(120))-{e['candidate_id'] for e in attempts})
assert all(row['repeat']=='0' for row in previous)
assert (folder/'traceback.txt').exists() and not (folder/'summary.json').exists()

# 独立构造纯绕z旋转的四个位姿：姿态距离可很大，运动轴仍只有一条。
angles=np.array([0.,.1,.5,1.])
g=np.repeat(np.eye(4)[None],4,axis=0)
g[:,:3,:3]=Rotation.from_rotvec(np.column_stack((np.zeros(4),np.zeros(4),angles))).as_matrix()
chosen,scores,reason=choose_next(g,[2,3],[0,1],strategy='rotation_farthest',seed=1,camera=Camera())
expected=[min(abs(angles[i]-angles[j]) for j in (0,1)) for i in (2,3)]
np.testing.assert_allclose([row['score_rad'] for row in scores],expected,rtol=0,atol=1e-12)
axis_vectors=Rotation.from_matrix(g[1:,:3,:3]@g[0,:3,:3].T).as_rotvec()
axes=axis_vectors/np.linalg.norm(axis_vectors,axis=1)[:,None]
singular=np.linalg.svd(axes,compute_uv=False)
assert chosen==3 and singular[1]==0.
diagnostic=motion_diagnostics(g)
assert not diagnostic['nondegenerate']
result=dict(result='PASS',fault=dict(log_lines=len(events),actual_attempts=len(attempts),
    planning_failures=len(diagnostics),completed_previous_trials=len(previous),run_status=status),
    scope_counterexample=dict(chosen=chosen,scores_rad=expected,axis_singular_values=singular.tolist(),
        nondegenerate=diagnostic['nondegenerate'],interpretation='Orientation distance is not axis-direction coverage; this is a scope distinction, not a new solver defect.'))
(Path(__file__).parent/'fault_and_requirements.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))

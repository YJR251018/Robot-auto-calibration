"""冻结配置顺序运行与核验；失败保留日志并停止依赖分支。"""
from pathlib import Path
import json,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'reports/W5_evidence_20261123'
commands=[]
for name in ('margin0','margin48','scene2','pixel05'):
    started=time.perf_counter()
    p=ROOT/'plans/progress.json'; state=json.loads(p.read_text(encoding='utf-8'))
    state.update(current_run_directory=f'experiments/W5_{name}_20261123',next_action=f'W5 run/verify {name}')
    p.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    for phase,args in [('run',['scripts/run_active.py','--config',f'configs/w5_{name}.json','--output',f'experiments/W5_{name}_20261123']),
                       ('verify',['scripts/verify_active.py','--run',f'experiments/W5_{name}_20261123','--report',f'reports/W5_evidence_20261123/{name}_verification.json'])]:
        cmd=[sys.executable,'-W','error',*args]
        with (OUT/f'{name}_{phase}.txt').open('x',encoding='utf-8') as f: result=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
        commands.append(dict(command=cmd,exit_code=result.returncode))
        (OUT/'commands.json').write_text(json.dumps(commands,indent=2),encoding='utf-8')
        if result.returncode: raise RuntimeError(f'{name}/{phase} failed; inspect saved evidence')
    print(json.dumps(dict(variant=name,elapsed_seconds=time.perf_counter()-started)),flush=True)

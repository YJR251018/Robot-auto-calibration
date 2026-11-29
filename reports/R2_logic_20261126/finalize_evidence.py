"""核对本轮最小改动、历史数据保护、验收日志和续做链接。"""
import difflib,hashlib,json,platform,re,subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT).decode('utf-8').splitlines()

def test_result(name):
    cases=list(ET.parse(OUT/f'{name}.xml').iter('testcase'))
    return dict(tests=len(cases),failed=sum(case.find('failure') is not None for case in cases),
        errors=sum(case.find('error') is not None for case in cases),skipped=sum(case.find('skipped') is not None for case in cases),
        exitcode=int((OUT/f'{name}.exitcode.txt').read_text(encoding='utf-8-sig')))

before=read(OUT/'protected_before.json')
changed=[]; missing=[]
for item in before:
    path=ROOT/item['path']
    if not path.is_file(): missing.append(item['path'])
    elif sha(path)!=item['sha256']: changed.append(item['path'])
allowed={'src/handeye/active_sampling.py','src/handeye/active_experiments.py','plans/progress.json','plans/CONTINUE_WORK_NEXT.md'}
backups_match=True; patches=[]
for name in ('active_sampling.py','active_experiments.py'):
    path=ROOT/'src/handeye'/name; old=OUT/f'{name}.before'
    entry=next(item for item in before if item['path']==path.relative_to(ROOT).as_posix())
    backups_match &= sha(old)==entry['sha256']
    patches.extend(difflib.unified_diff(old.read_text(encoding='utf-8').splitlines(keepends=True),
        path.read_text(encoding='utf-8').splitlines(keepends=True),fromfile=f'before/src/handeye/{name}',tofile=f'after/src/handeye/{name}'))
(OUT/'source_change.patch').write_text(''.join(patches),encoding='utf-8')

docs=[ROOT/name for name in ('plans/CONTINUE_WORK_NEXT.md','plans/REQUIREMENTS_AND_ACCEPTANCE_20261126.md',
    'docs/planning_failure_events.md','reports/M2_LEARNING_GUIDE_R2_20261126.md',
    'reports/M2_DEVELOPMENT_REPORT_R2_20261126.md','reviews/R2_REVIEW_REQUEST_20261126.md')]
broken=[]
for doc in docs:
    for target in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
        if not target.startswith(('http:','https:','#')) and not (doc.parent/target.split('#',1)[0]).exists():
            broken.append(dict(file=doc.relative_to(ROOT).as_posix(),target=target))

tests={name:test_result(name) for name in ('red','green','full')}
replay_names=['W4_formal_replay']+[f'W5_{name}_replay' for name in ('margin0','margin48','scene2','pixel05')]+['smoke_replay']
replays={name:read(OUT/f'{name}.json') for name in replay_names}
fault=read(OUT/'fault_and_requirements.json'); audit=read(OUT/'budget_audit.json')
progress=read(ROOT/'plans/progress.json')
progress_refs=[item for item in progress['extension_tasks'] if item['id']=='M2_R2_20261126'][0]['evidence']
old_progress=read(OUT/'progress.json.before')
new_run=ROOT/'experiments/R2_active_smoke_20261126'
run_manifest=read(new_run/'artifact_hashes.json')
current_manifest={p.relative_to(new_run).as_posix():sha(p) for p in new_run.rglob('*') if p.is_file() and p.name!='artifact_hashes.json'}
checks=dict(only_expected_existing_files_changed=set(changed)==allowed,no_existing_files_missing=not missing,
    source_backups_match=backups_match,head_unchanged=git('rev-parse','HEAD')==(OUT/'head_before.txt').read_text(encoding='utf-8-sig').splitlines(),
    index_unchanged=git('ls-files','--stage')==(OUT/'index_before.txt').read_text(encoding='utf-8-sig').splitlines(),
    existing_deletions_preserved=all(not (ROOT/name).exists() for name in ('plans/README.md','plans/TONIGHT_M2_20261123.md')),
    links_valid=not broken,W1_W7_preserved=progress['tasks']==old_progress['tasks'],
    red_exposes_gap=tests['red']==dict(tests=22,failed=20,errors=0,skipped=0,exitcode=1),
    targeted_pass=tests['green']==dict(tests=36,failed=0,errors=0,skipped=0,exitcode=0),
    full_pass=tests['full']==dict(tests=302,failed=0,errors=0,skipped=0,exitcode=0),
    replays_pass=all(value['result']=='PASS' for value in replays.values()),
    fault_and_scope_probe_pass=fault['result']=='PASS',budget_audit_pass=audit['result']=='PASS',
    new_run_manifest_matches=run_manifest==current_manifest,
    independent_review_remains_pending=progress['next_phase']['independent_review']=='pending')

commands=[]
base=['.venv/Scripts/python.exe','-W','error']
for name,targets in [('red',['tests/test_planning_failures.py']),('green',['tests/test_planning_failures.py','tests/test_active_sampling.py','tests/test_active_experiments.py']),('full',[])]:
    commands.append(dict(stage=name,argv=base+['-m','pytest']+targets+['-q','-p','no:cacheprovider',f'--basetemp=.venv/R2_{name}_20261126',f'--junitxml=reports/R2_logic_20261126/{name}.xml'],
        actual_exitcode=tests[name]['exitcode'],log=f'reports/R2_logic_20261126/{name}.txt'))
extra=[('fault_run','reports/R2_logic_20261126/run_fault_probe.py',[]),
       ('fault_check','reports/R2_logic_20261126/check_fault_and_requirements.py',[]),
       ('smoke','scripts/run_active.py',['--config','configs/w4_active_smoke.json','--output','experiments/R2_active_smoke_20261126']),
       ('budget_audit','reports/R2_logic_20261126/audit_budgets.py',[])]
for name in replay_names:
    run='W4_active_20261123' if name=='W4_formal_replay' else ('R2_active_smoke_20261126' if name=='smoke_replay' else name.removesuffix('_replay')+'_20261123')
    extra.append((name,'scripts/verify_active.py',['--run',f'experiments/{run}','--report',f'reports/R2_logic_20261126/{name}.json']))
for name,script,args in extra:
    commands.append(dict(stage=name,argv=base+[script]+args,actual_exitcode=int((OUT/f'{name}.exitcode.txt').read_text(encoding='utf-8-sig')),log=f'reports/R2_logic_20261126/{name}.txt'))
save(OUT/'commands.json',dict(cwd=str(ROOT),environment=dict(PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf8',MPLCONFIGDIR=str(ROOT/'.venv/matplotlib-cache')),commands=commands))

import numpy,scipy,cv2,matplotlib,pytest
save(OUT/'environment.json',dict(python=platform.python_version(),platform=platform.platform(),
    versions={module.__name__:module.__version__ for module in (numpy,scipy,cv2,matplotlib,pytest)}))
result=dict(result='PASS' if all(checks.values()) else 'FAIL',checks=checks,
    protected_before_count=len(before),unchanged_count=len(before)-len(changed)-len(missing),changed=changed,missing=missing,
    broken_links=broken,tests=tests,replays=replays,fault_run=fault['fault'],budget_audit=audit,
    independent_review='pending',no_commit_or_upload=True,
    source_sha256={name:sha(ROOT/name) for name in sorted(allowed) if name.startswith('src/')},
    note='Developer checks only; old experiment files and reviews preserved; R3 and formal scope approval remain pending.')
save(OUT/'validation.json',result)
checks['progress_evidence_exists']=all((ROOT/name).exists() for name in progress_refs)
result['result']='PASS' if all(checks.values()) else 'FAIL'
save(OUT/'validation.json',result)
(OUT/'git_status_after.txt').write_text('\n'.join(git('status','--short','--untracked-files=all'))+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
if not all(checks.values()): raise SystemExit(1)

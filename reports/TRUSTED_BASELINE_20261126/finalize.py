"""冻结本轮开发证据；不改旧实验、审查或Git暂存区。"""
import difflib,hashlib,json,platform,re,subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT)
def result(name):
    tree=ET.parse(OUT/f'{name}.xml'); cases=list(tree.iter('testcase'))
    return dict(cases=len(cases),failures=sum(x.find('failure') is not None for x in cases),
        errors=sum(x.find('error') is not None for x in cases),skipped=sum(x.find('skipped') is not None for x in cases),
        exitcode=int((OUT/f'{name}.exitcode.txt').read_text(encoding='utf-8-sig')))

tests={name:result(name) for name in ('baseline','red','r3_green','persistence_green','audit_green','math','full','full_final')}
delivery=read(OUT/'delivery_results.json')
cases=read(ROOT/'experiments/TRUSTED_BASELINE_20261126_challenges_final/challenges.json')
assert tests['full_final']==dict(cases=327,failures=0,errors=0,skipped=0,exitcode=0)
assert all(x['verdict']=='PASS' for x in cases)
faults=[x for x in cases if x['kind']=='fault']
assert len(faults)==26 and all(x['execution_mode']=='subprocess' and x['actual_exit']==1 and x['triggered'] for x in faults)
assert len([x for x in cases if x['kind']=='mutation'])==19

# 更新本轮实际状态，历史W1—W7及其数字保持。
p=ROOT/'plans/progress.json'; progress=read(p)
task=dict(id='TRUSTED_BASELINE_20261126',status='in_progress',scope='8-stage trusted development baseline; no new algorithm or hardware',
    evidence=['reports/TRUSTED_BASELINE_20261126/README.md','reports/TRUSTED_BASELINE_20261126/final_validation.json',
        'reports/TRUSTED_BASELINE_20261126/full_final.xml','reports/TRUSTED_BASELINE_20261126/delivery_results.json',
        'docs/TRUSTED_BASELINE_LEARNING_20261126.md','reviews/TRUSTED_BASELINE_REVIEW_REQUEST_20261126.md'])
old=[x for x in progress['extension_tasks'] if x['id']!=task['id']]
progress['extension_tasks']=old+[task]
progress.update(updated_date='2026-11-26',current_scope='trusted_baseline_validation',current_task=task['id'],
    last_completed_checkpoint='327 tests;26 subprocess faults,19 corruptions,144 smoke rows,2160 legacy rows validated; final protection pending',
    next_action='Read plans/TRUSTED_BASELINE_CONTINUE_20261126.md and submit new baseline review request to Claude when authorized; do not auto-start new research.')
progress['next_phase']['stages']['A_logic_fixes']='developer_validated_independent_review_pending'
progress['next_phase']['confirmed_open_findings']=[]
progress['next_phase']['resolved_findings']['R3']=dict(status='developer_fixed_and_tested',evidence=task['evidence'][0],independent_review='pending')
progress['next_phase']['latest_continuation']='plans/TRUSTED_BASELINE_CONTINUE_20261126.md'
progress['independent_reviews']=dict(R1_W3=dict(status='accepted_with_nonblocking_suggestions',report='reviews/M2_independent_review_claude.md'),R2_and_trusted_baseline='pending')
progress['trusted_baseline_validation']=dict(date='2026-11-26',pytest_passed=327,seconds=152.85,failed=0,
    faults=26,corruptions=19,controls=1,smoke_rows=144,smoke_paths=24,smoke_attempts=621,
    old_rows=2160,old_paths=360,old_attempts=7742,cross_process='PASS',new_formal_research_runs=0,independent_review='pending')
save(p,progress)

before=read(OUT/'protected_before.json'); originals={x['path']:x['sha256'] for x in before}
# 仅异常事件一行变化；补存字节指纹可验证的改前副本，不回写工作区。
sample=ROOT/'src/handeye/active_sampling.py'
old_bytes=sample.read_bytes().replace(b",accepted_ids=accepted.copy(),failure_stage='update')",b",accepted_ids=accepted.copy())")
variants=[old_bytes,old_bytes.replace(b'\r\n',b'\n'),old_bytes.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')]
old_bytes=next(data for data in variants if hashlib.sha256(data).hexdigest()==originals['src/handeye/active_sampling.py'])
target=OUT/'before/src/handeye/active_sampling.py'; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(old_bytes)

changed=[]; missing=[]
for item in before:
    file=ROOT/item['path']
    if not file.is_file(): missing.append(item['path'])
    elif sha(file)!=item['sha256']: changed.append(item['path'])
allowed={'src/handeye/active_sampling.py','src/handeye/active_experiments.py','src/handeye/active_verification.py','plans/progress.json'}
patches=[]
for name in sorted(allowed-{'plans/progress.json'}):
    old_file=OUT/'before'/name
    assert sha(old_file)==originals[name]
    patches.extend(difflib.unified_diff(old_file.read_text(encoding='utf-8').splitlines(keepends=True),
        (ROOT/name).read_text(encoding='utf-8').splitlines(keepends=True),fromfile='before/'+name,tofile='after/'+name))
(OUT/'source_change.patch').write_text(''.join(patches),encoding='utf-8')

# 精确源码冻结包括未跟踪文件，不能以HEAD替代。
frozen=OUT/'source'; frozen.mkdir(exist_ok=True); source_manifest={}
for directory in ('src','tests','scripts','configs'):
    for file in sorted((ROOT/directory).rglob('*')):
        if not file.is_file() or '__pycache__' in file.parts: continue
        rel=file.relative_to(ROOT); dest=frozen/rel; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(file.read_bytes())
        source_manifest[rel.as_posix()]=sha(dest)
for name in ('requirements-lock.txt','pytest.ini','AGENTS.md','plans/TRUSTED_BASELINE_PROTOCOL_20261126.md'):
    file=ROOT/name; dest=frozen/name; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(file.read_bytes()); source_manifest[name]=sha(dest)
save(OUT/'source_manifest.json',source_manifest)

broken=[]
documents=[OUT/'README.md',ROOT/'docs/TRUSTED_BASELINE_LEARNING_20261126.md',ROOT/'docs/run_artifact_contract.md',
    ROOT/'reviews/TRUSTED_BASELINE_REVIEW_REQUEST_20261126.md',ROOT/'plans/TRUSTED_BASELINE_CONTINUE_20261126.md']
for doc in documents:
    for target in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
        if target.startswith(('https://','http://','#')): continue
        target=target.split('#',1)[0]
        # 两个自引用最终产物将在本脚本结束前生成。
        if (doc.parent/target).resolve() in {(OUT/'final_validation.json').resolve(),(OUT/'commands.json').resolve()}: continue
        if not (doc.parent/target).exists(): broken.append(dict(document=str(doc.relative_to(ROOT)),target=target))

normal_runs=['W4_active','W5_margin0','W5_margin48','W5_scene2','W5_pixel05','sigma0.1','sigma0.3','sigma0.5']
for name in normal_runs:
    assert read(OUT/f'{name}_replay.json')['result']=='PASS'
    assert read(OUT/f'{name}_audit.json')['result']=='PASS'
assert read(OUT/'cross_process_comparison.json')['result']=='PASS'
assert read(OUT/'manual_example_replay.json')['result']=='PASS' and read(OUT/'manual_example_audit.json')['result']=='PASS'

checks=dict(only_expected_existing_files_changed=set(changed)==allowed,no_existing_file_missing=not missing,
    head_unchanged=git('rev-parse','HEAD')==(OUT/'head_before.txt').read_bytes(),
    index_unchanged=git('ls-files','--stage')==(OUT/'index_before.txt').read_bytes(),
    user_deletions_preserved=not (ROOT/'plans/README.md').exists() and not (ROOT/'plans/TONIGHT_M2_20261123.md').exists(),
    W1_W7_preserved=progress['tasks']==read(OUT/'before/plans/progress.json')['tasks'],
    links_valid=not broken,full_tests_pass=True,real_subprocess_faults_pass=True,mutations_and_controls_pass=True,
    legacy_and_smoke_replays_audits_pass=True,cross_process_and_raw_pairing_pass=read(OUT/'paired_raw_check.json')['result']=='PASS',
    frozen_source_matches=all(sha(ROOT/name)==digest and sha(frozen/name)==digest for name,digest in source_manifest.items()))

# 完整、可复用的命令账本；阶段故障另有逐例argv/OS returncode。
commands=[]; python=['.venv/Scripts/python.exe','-W','error']
target_sets={'baseline':[],'red':['tests/test_active_verification.py','tests/test_active_persistence.py'],
 'r3_green':['tests/test_active_verification.py'],'persistence_green':['tests/test_active_persistence.py','tests/test_planning_failures.py','tests/test_active_experiments.py'],
 'audit_green':['tests/test_active_verification.py','tests/test_active_persistence.py','tests/test_run_audit.py','tests/test_planning_failures.py'],
 'math':['tests/test_trusted_math.py','tests/test_m1.py','tests/test_m2_math.py','tests/test_camera.py','tests/test_pnp.py','tests/test_review_fixes.py'],'full':[],'full_final':[]}
temps={'baseline':'trusted_baseline','red':'trusted_red','r3_green':'trusted_r3','persistence_green':'trusted_persist','audit_green':'trusted_audit','math':'trusted_math','full':'trusted_full','full_final':'trusted_full_final'}
for name,targets in target_sets.items():
    commands.append(dict(stage=name,argv=python+['-m','pytest']+targets+['-q','-p','no:cacheprovider',f'--basetemp=.venv/{temps[name]}',f'--junitxml=reports/TRUSTED_BASELINE_20261126/{name}.xml'],exitcode=tests[name]['exitcode'],log=name+'.txt'))
for name in normal_runs+['manual_example']:
    run=(name+'_20261123') if name.startswith('W') else ('TRUSTED_BASELINE_20261126_'+name if name!='manual_example' else 'TRUSTED_BASELINE_20261126_cross_process')
    for kind,script in [('replay','verify_active.py'),('audit','audit_active.py')]:
        stage=f'{name}_{kind}'
        commands.append(dict(stage=stage,argv=python+[f'scripts/{script}','--run',f'experiments/{run}','--report',f'reports/TRUSTED_BASELINE_20261126/{stage}.json'],
            exitcode=int((OUT/f'{stage}.exitcode.txt').read_text(encoding='utf-8-sig')),log=stage+'.txt'))
for name in ('sigma0.1','sigma0.3','sigma0.5','cross'):
    run='TRUSTED_BASELINE_20261126_'+(name if name!='cross' else 'cross_process')
    stage=name+'_run'; cfg=name if name!='cross' else 'sigma0.3'
    commands.append(dict(stage=stage,argv=python+['scripts/run_active.py','--config',f'configs/trusted_baseline_{cfg}.json','--output',f'experiments/{run}'],exitcode=int((OUT/f'{stage}.exitcode.txt').read_text(encoding='utf-8-sig')),log=stage+'.txt'))
for name,folder,extra in [('challenges','challenges',[]),('mutations_final','mutations_final',['--mutations-only']),('challenges_final','challenges_final',[])]:
    commands.append(dict(stage=name,argv=python+['scripts/run_validation_suite.py','--output',f'experiments/TRUSTED_BASELINE_20261126_{folder}']+extra,exitcode=int((OUT/f'{name}.exitcode.txt').read_text(encoding='utf-8-sig')),log=name+'.txt'))
commands.append(dict(stage='delivery',argv=python+['reports/TRUSTED_BASELINE_20261126/build_delivery.py'],exitcode=int((OUT/'build_delivery_final.exitcode.txt').read_text(encoding='utf-8-sig')),log='build_delivery_final.txt'))
save(OUT/'commands.json',dict(cwd=str(ROOT),env=dict(PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf8',MPLCONFIGDIR=str(ROOT/'.venv/matplotlib-cache')),commands=commands,per_fault_argv='experiments/TRUSTED_BASELINE_20261126_challenges_final/challenges.json'))
import numpy,scipy,cv2,matplotlib,pytest
save(OUT/'environment.json',dict(python=platform.python_version(),platform=platform.platform(),dependencies={m.__name__:m.__version__ for m in (numpy,scipy,cv2,matplotlib,pytest)}))

validation=dict(result='PASS' if all(checks.values()) else 'FAIL',checks=checks,protected_before=len(before),unchanged=len(before)-len(changed)-len(missing),
    changed=changed,missing=missing,broken_links=broken,tests=tests,delivery=delivery,source_snapshot='source/',
    active_sampling_backup='Reconstructed only the one changed exception-stage field in snapshot; verified exact pre-change SHA256.',
    root_readme='Supplementary before/README.md captured before authorized navigation update; not in initial directory-only manifest.',
    independent_review='R1 accepted in its scope; R2 and new trusted baseline pending',no_commit_or_upload=True)
save(OUT/'final_validation.json',validation)
assert (OUT/'final_validation.json').exists() and (OUT/'commands.json').exists()
if not all(checks.values()):
    print(json.dumps(validation,ensure_ascii=False,indent=2)); raise SystemExit(1)

states=read(OUT/'stages.json')
states['stages']['7']=dict(status='done',evidence=['full_final.xml','cross_process_comparison.json','final_validation.json'],result='327 full tests;2160 legacy rows;144 smoke rows;paired arrays and independent process comparison PASS')
states['stages']['8']=dict(status='done',evidence=['README.md','final_validation.json','source_manifest.json','commands.json'],result='Standard developer delivery; independent code review pending')
save(OUT/'stages.json',states)
task['status']='done'; progress['extension_tasks']=old+[task]
progress.update(current_scope='trusted_baseline_delivered',current_task=None,
    last_completed_checkpoint='TRUSTED_BASELINE_20261126 standard developer delivery:327 tests;26 subprocess faults;19 corruptions;144 smoke and2160 legacy rows;protection PASS')
save(p,progress)
(OUT/'git_status_after.txt').write_bytes(git('status','--short','--untracked-files=all'))
# 最后检查新实验（含有意失败/损坏）不强求统一PASS，仅冻结实际字节供复查。
manifest={}
for file in sorted(OUT.rglob('*')):
    runtime_log=file.name.startswith('finalize') and file.suffix=='.txt'
    if file.is_file() and file.name!='delivery_manifest.json' and not runtime_log:
        manifest[file.relative_to(ROOT).as_posix()]=sha(file)
for folder in sorted((ROOT/'experiments').glob('TRUSTED_BASELINE_20261126*')):
    for file in sorted(folder.rglob('*')):
        if file.is_file(): manifest[file.relative_to(ROOT).as_posix()]=sha(file)
for name in ('docs/TRUSTED_BASELINE_LEARNING_20261126.md','docs/run_artifact_contract.md','plans/TRUSTED_BASELINE_PROTOCOL_20261126.md',
    'plans/TRUSTED_BASELINE_CONTINUE_20261126.md','reviews/TRUSTED_BASELINE_REVIEW_REQUEST_20261126.md'):
    manifest[name]=sha(ROOT/name)
save(OUT/'delivery_manifest.json',manifest)
print(json.dumps(dict(result='PASS',checks=checks,protected=len(before),unchanged=validation['unchanged'],changed=changed,
    frozen_files=len(manifest),standard_delivery=True),ensure_ascii=False,indent=2))

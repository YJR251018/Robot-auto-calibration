"""只核验本地交付并生成差异/清单，不执行暂存、提交或上传。"""
from pathlib import Path
import ast,difflib,hashlib,json,re,subprocess
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'reports/W6_evidence_20261123'; BEFORE=ROOT/'reports/W3_evidence_20261123'
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def git(*args): return subprocess.run(['git',*args],cwd=ROOT,capture_output=True,check=True).stdout

baseline=read(BEFORE/'before_manifest.json'); changed=[]; missing=[]
allowed={'README.md','AGENTS.md','docs/README.md','docs/PROJECT_SPEC.md','plans/progress.json','plans/README.md',
         'plans/WEEK_PLAN_20261123.md','reports/README.md','experiments/README.md','src/README.md'}
for index,(name,h) in enumerate(baseline.items()):
    p=ROOT/name
    if not p.exists(): missing.append(name)
    elif digest(p)!=h: changed.append(name)
    if index and index%4000==0: print('Protected file check:',index,flush=True)
assert not missing and set(changed)<=allowed,(missing,changed)
assert git('rev-parse','HEAD')==(BEFORE/'head_before.txt').read_bytes()
assert git('diff','--cached','--binary')==(BEFORE/'index_before.patch').read_bytes()

for name in ('full','isolated'):
    counts={k:sum(int(s.get(k,0)) for s in ET.parse(OUT/(name+'.xml')).getroot().iter('testsuite')) for k in ('tests','failures','errors','skipped')}
    assert counts==dict(tests=257,failures=0,errors=0,skipped=0),(name,counts)
assert read(OUT/'numeric_audit.json')['result']=='PASS'
assert read(ROOT/'reports/W5_evidence_20261123/audit.json')['result']=='PASS'

frozen={}
for folder in sorted((ROOT/'experiments').iterdir()):
    if not folder.is_dir() or not (folder/'artifact_hashes.json').exists(): continue
    hashes=read(folder/'artifact_hashes.json')
    for name,h in hashes.items():
        p=(folder/name).resolve()
        assert p.is_relative_to(folder.resolve()) and digest(p)==h,f'{folder.name}/{name}'
    if (folder/'code_hashes.json').exists():
        for name,h in read(folder/'code_hashes.json').items(): assert digest(ROOT/name)==h,f'Pinned source changed: {folder.name}/{name}'
    frozen[folder.name]=len(hashes)
print('Frozen experiment hashes checked:',len(frozen),flush=True)

# 检查新/更新的入口和新报告，不把历史副本相对链接当当前入口。
documents=[ROOT/'README.md',ROOT/'docs/README.md',ROOT/'plans/README.md',ROOT/'reports/README.md',
           ROOT/'docs/W3_W4_learning_guide.md',ROOT/'docs/week_learning_path.md',ROOT/'plans/WEEK_PLAN_20261123.md']
documents.extend(ROOT/'reports'/name for name in ('W3_development_report_20261123.md','W4_development_report_20261123.md',
    'W5_development_report_20261123.md','W6_reproducibility_report_20261123.md','W6_review_request_20261123.md','week_report_20261123_20261129.md'))
links=0
for p in documents:
    text=p.read_text(encoding='utf-8'); assert text.count('```')%2==0,p
    for target in re.findall(r'\]\(([^)]+)\)',text):
        if target.startswith(('http://','https://','#')): continue
        assert (p.parent/target.split('#')[0]).exists(),(p,target)
        links+=1

progress=read(ROOT/'plans/progress.json')
assert all(t['status']=='done' for t in progress['tasks'])
for task in progress['tasks']:
    assert all((ROOT/name).exists() for name in task['evidence']),task['id']
progress.update(last_completed_checkpoint='W1-W7 basic delivery accepted:257 tests in main and isolated source copy; all formal replays, preservation and links passed',
                next_action='Run independent review from reports/W6_review_request_20261123.md; advanced experiments need a frozen new protocol',current_run_directory=None)
(ROOT/'plans/progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')

diff=[]; new=[]
for directory in ('src','tests','scripts','configs','docs','plans'):
    for path in sorted((ROOT/directory).rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts: continue
        name=path.relative_to(ROOT).as_posix(); before=BEFORE/'before'/name
        old=before.read_text(encoding='utf-8').splitlines(keepends=True) if before.exists() else []
        text=path.read_text(encoding='utf-8')
        if path.suffix=='.py': ast.parse(text,filename=name)
        current=text.splitlines(keepends=True)
        if old!=current: diff.extend(difflib.unified_diff(old,current,fromfile='before/'+name if before.exists() else '/dev/null',tofile='after/'+name))
        if name not in baseline: new.append(name)
for name in ('README.md','AGENTS.md'):
    diff.extend(difflib.unified_diff((BEFORE/'before'/name).read_text(encoding='utf-8').splitlines(keepends=True),
        (ROOT/name).read_text(encoding='utf-8').splitlines(keepends=True),fromfile='before/'+name,tofile='after/'+name))
(OUT/'changes.patch').write_text(''.join(diff),encoding='utf-8')
(OUT/'git_status_after.txt').write_bytes(git('status','--short','--branch'))
pip=subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-m','pip','check'],cwd=ROOT,capture_output=True)
assert pip.returncode==0; (OUT/'pip_check.txt').write_bytes(pip.stdout+pip.stderr)
result=dict(result='PASS',protected_existing_files=len(baseline),deleted_existing=missing,changed_existing_only=changed,
    old_sources_tests_data_reviews_unchanged=True,head_unchanged=True,index_unchanged=True,no_commit_or_push=True,
    complete_pytest=257,isolated_pytest=257,frozen_experiments=frozen,links_checked=links,new_code_config_doc_plan_files=new,
    new_formal_evaluation_trials=2460,new_formal_successes=2130,new_formal_failures=330,
    note='Evaluation trials include rejections; internal planner solves/replays are not independent repetitions')
(OUT/'final_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
paths=[]
for directory in ('src','tests','scripts','configs','docs','plans'):
    paths.extend(p for p in (ROOT/directory).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
paths.extend(documents)
paths.extend(p for directory in ('W3','W4','W5','W6') for p in (ROOT/f'reports/{directory}_evidence_20261123').rglob('*')
    if p.is_file() and 'before' not in p.parts and p.name not in ('delivery_manifest.json','finalize_log.txt'))
paths.extend(p for p in (ROOT/'reports').glob('*20261123.md'))
paths.append(ROOT/'reports/week_report_20261123_20261129.md')
manifest={p.relative_to(ROOT).as_posix():digest(p) for p in sorted(set(paths))}
(OUT/'delivery_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)

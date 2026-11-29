"""Record local preservation, test outcomes and the exact scoped source diff."""
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT).decode('utf-8').splitlines()


def test_result(name):
    cases = list(ET.parse(EVIDENCE / f'{name}.xml').iter('testcase'))
    return dict(tests=len(cases),
                failed=sum(case.find('failure') is not None for case in cases),
                errors=sum(case.find('error') is not None for case in cases),
                skipped=sum(case.find('skipped') is not None for case in cases),
                exitcode=int((EVIDENCE / f'{name}.exitcode.txt').read_text(encoding='utf-8-sig')))


before = read_json(EVIDENCE / 'protected_before.json')
changed = []
missing = []
for item in before:
    path = ROOT / item['path']
    if not path.is_file():
        missing.append(item['path'])
    elif sha(path) != item['sha256']:
        changed.append(item['path'])
old_source = EVIDENCE / 'pixel_verification.py.before'
source = ROOT / 'src/handeye/pixel_verification.py'
snapshot = next(item for item in before if Path(item['path']).as_posix() == 'src/handeye/pixel_verification.py')
source_backup_matches = sha(old_source) == snapshot['sha256']
(EVIDENCE / 'source_change.patch').write_text(''.join(difflib.unified_diff(
    old_source.read_text(encoding='utf-8').splitlines(keepends=True),
    source.read_text(encoding='utf-8').splitlines(keepends=True),
    fromfile='before/src/handeye/pixel_verification.py',
    tofile='after/src/handeye/pixel_verification.py')), encoding='utf-8')

docs = [ROOT / name for name in (
    'reports/M2_LEARNING_GUIDE.md', 'reports/M2_DEVELOPMENT_REPORT.md',
    'reviews/M2_REVIEW_REQUEST.md', 'plans/CONTINUE_WORK_NEXT.md')]
broken_links = []
for doc in docs:
    for target in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
        if not target.startswith(('http:', 'https:', '#')):
            if not (doc.parent / target.split('#', 1)[0]).exists():
                broken_links.append(dict(document=str(doc.relative_to(ROOT)), target=target))

head_same = git('rev-parse', 'HEAD') == (EVIDENCE / 'head_before.txt').read_text(encoding='utf-8-sig').splitlines()
index_same = git('ls-files', '--stage') == (EVIDENCE / 'index_before.txt').read_text(encoding='utf-8-sig').splitlines()
stages = {name: test_result(name) for name in ('red', 'green', 'red_final', 'green_final', 'full')}
replays = {name: read_json(EVIDENCE / f'{name}.json') for name in ('smoke_replay', 'W3_formal_replay')}
run = ROOT / 'experiments/M2_night_pixels_smoke_20261124'
hashes = read_json(run / 'artifact_hashes.json')
new_run_hashes_match = all(hashlib.sha256((run / name).read_bytes()).hexdigest() == digest
                           for name, digest in hashes.items())
allowed_change = [str(Path('src/handeye/pixel_verification.py'))]
checks = dict(expected_only_source_changed=changed == allowed_change,
              no_protected_file_missing=not missing, source_backup_matches=source_backup_matches,
              head_unchanged=head_same, index_unchanged=index_same,
              links_valid=not broken_links, new_run_artifacts_match=new_run_hashes_match,
              final_red_exposes_gap=stages['red_final'] == dict(tests=23, failed=17, errors=0, skipped=0, exitcode=1),
              targeted_pass=stages['green_final'] == dict(tests=30, failed=0, errors=0, skipped=0, exitcode=0),
              full_pass=stages['full'] == dict(tests=280, failed=0, errors=0, skipped=0, exitcode=0),
              replays_pass=all(item['result'] == 'PASS' for item in replays.values()))
result = dict(result='PASS' if all(checks.values()) else 'FAIL', checks=checks,
              protected_before_count=len(before), unchanged_count=len(before)-len(changed)-len(missing),
              changed=changed, missing=missing, broken_links=broken_links,
              tests=stages, replays=replays, smoke_status=read_json(run / 'run_status.json'),
              source_sha256=sha(source), test_sha256=sha(ROOT / 'tests/test_pixel_verification.py'),
              independent_review='pending', no_commit_or_upload=True,
              note='One W3 verifier source changed; old experiments and existing reviews preserved. Developer validation only.')
save(EVIDENCE / 'validation.json', result)
(EVIDENCE / 'git_status_after.txt').write_text('\n'.join(git('status', '--short', '--untracked-files=all'))+'\n', encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
if not all(checks.values()):
    raise SystemExit(1)

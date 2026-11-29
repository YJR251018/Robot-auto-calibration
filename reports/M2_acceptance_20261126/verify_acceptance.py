"""本轮验收证据采集；只新增本目录文件，不修改算法或原审查产物。"""
import csv
import difflib
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, value):
    with (OUT / name).open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def protected():
    result = {}
    for directory, dirs, files in os.walk(ROOT):
        here = Path(directory)
        dirs[:] = [d for d in dirs if d not in {'.git', '.venv', '__pycache__', '.pytest_cache'}
                   and (here / d) != OUT]
        for name in files:
            path = here / name
            rel = path.relative_to(ROOT).as_posix()
            # 全部科研产物记录大小/mtime；精确字节保护覆盖代码、测试、配置、
            # 审查/报告/计划和全部实验的产物清单。W3重放另实际核验其所有字节哈希。
            stat = path.stat()
            item = dict(size=stat.st_size, mtime_ns=stat.st_mtime_ns)
            if not rel.startswith('experiments/') or name in {'artifact_hashes.json','code_hashes.json','config.json','run_status.json'}:
                item['sha256'] = sha(path)
            result[rel] = item
    return result


def xml_summary(path):
    root = ET.parse(path).getroot()
    cases = root.findall('.//testcase')
    return dict(cases=len(cases), failures=len(root.findall('.//failure')),
                errors=len(root.findall('.//error')), skipped=len(root.findall('.//skipped')),
                seconds=sum(float(c.get('time', 0)) for c in cases))


def case_ids(path):
    return sorted((c.get('classname'), c.get('name')) for c in ET.parse(path).findall('.//testcase'))


def main():
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf8',
               MPLCONFIGDIR=str(ROOT / '.venv/matplotlib-cache'))
    print('SNAPSHOT START', flush=True)
    before = protected()
    print('SNAPSHOT DONE', len(before), flush=True)
    save('protected_before.json', before)
    for name, args in [('git_status_before.txt', ('status', '--porcelain=v1', '--untracked-files=all')),
                       ('git_index_before.txt', ('ls-files', '--stage')),
                       ('git_diff_tracked.patch', ('diff', '--no-ext-diff', '--binary'))]:
        (OUT / name).write_bytes(git(*args))
    identity = dict(branch=git('branch', '--show-current').decode().strip(),
                    head=git('rev-parse', 'HEAD').decode().strip(),
                    index_sha256=sha(OUT / 'git_index_before.txt'))
    save('git_identity.json', identity)
    save('environment.json', dict(python=sys.version, executable=sys.executable,
         platform=platform.platform(), packages={n: importlib.metadata.version(n) for n in
         ['numpy', 'scipy', 'opencv-python', 'matplotlib', 'pytest']}))
    selected = sorted(p for p in before if
                      (p.startswith(('src/', 'tests/', 'scripts/', 'configs/')) and not p.endswith('.pyc'))
                      or p in {'AGENTS.md', 'pytest.ini', 'requirements.txt', 'requirements-lock.txt', '.gitignore'})
    save('source_manifest.json', {p: before[p]['sha256'] for p in selected})
    with zipfile.ZipFile(OUT / 'source_tests_configs.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for name in selected:
            archive.write(ROOT / name, name)
    original = ROOT / 'reports/M2_independent_claude'
    shutil.copy2(original / 'independent_recompute.py', OUT / 'independent_recompute.py')
    tamper = (original / 'tamper_tests.py').read_text(encoding='utf-8')
    old = "dir=ROOT / 'reports/M2_independent_claude'"
    new = "dir=ROOT / 'reports/M2_acceptance_20261126/tamper_workspace'"
    assert tamper.count(old) == 1
    (OUT / 'tamper_workspace').mkdir()
    (OUT / 'tamper_tests.py').write_text(tamper.replace(old, new), encoding='utf-8')
    save('review_script_copy_policy.json', dict(
         independent_recompute='Exact bytes copied; output naturally writes beside this copy.',
         independent_copy_identical=sha(original / 'independent_recompute.py') == sha(OUT / 'independent_recompute.py'),
         tamper_only_change=dict(before=old, after=new),
         original_hashes={p.name: sha(p) for p in original.iterdir() if p.is_file()}))
    older = ROOT / 'reports/M2_night_20261124/pixel_verification.py.before'
    current = ROOT / 'src/handeye/pixel_verification.py'
    patch = ''.join(difflib.unified_diff(older.read_text(encoding='utf-8').splitlines(True),
                  current.read_text(encoding='utf-8').splitlines(True),
                  fromfile='before_R1/pixel_verification.py', tofile='current/pixel_verification.py'))
    (OUT / 'R1_actual_current.patch').write_text(patch, encoding='utf-8')
    frozen = json.loads((ROOT / 'reports/TRUSTED_BASELINE_20261126/source_manifest.json').read_text(encoding='utf-8'))
    # Source manifest keys are paths relative to the project root.
    save('trusted_source_comparison.json', dict(files=len(frozen),
         mismatches=[p for p, h in frozen.items() if not (ROOT / p).is_file() or sha(ROOT / p) != h]))
    historical = {}
    for name, rel in [('R1_full', 'reports/M2_night_20261124/full.xml'),
                      ('R2_full', 'reports/R2_logic_20261126/full.xml'),
                      ('trusted_baseline', 'reports/TRUSTED_BASELINE_20261126/baseline.xml'),
                      ('trusted_final', 'reports/TRUSTED_BASELINE_20261126/full_final.xml')]:
        historical[name] = dict(path=rel, **xml_summary(ROOT / rel))
    save('historical_test_xml.json', historical)
    py = str(ROOT / '.venv/Scripts/python.exe')
    common = ['-W', 'error', '-m', 'pytest', '-q', '-p', 'no:cacheprovider']
    jobs = [
        ('historical_302', common + [f'--ignore=tests/{p}' for p in
         ['test_active_verification.py', 'test_active_persistence.py', 'test_run_audit.py', 'test_trusted_math.py']]
         + ['--basetemp=.venv/M2_acceptance302_20261126', f'--junitxml={OUT / "historical_302.xml"}']),
        ('current_327', common + ['--basetemp=.venv/M2_acceptance327_20261126', f'--junitxml={OUT / "current_327.xml"}']),
        ('W3_replay', ['scripts/verify_pixels.py', '--run', 'experiments/W3_pixels_20261123',
                       '--report', str(OUT / 'W3_replay.json')]),
        ('independent_recompute', [str(OUT / 'independent_recompute.py'), 'experiments/W3_pixels_20261123']),
        ('tamper_tests', [str(OUT / 'tamper_tests.py')]),
    ]
    commands = []
    for name, args in jobs:
        print('START', name, flush=True)
        started = time.monotonic()
        with (OUT / f'{name}.txt').open('x', encoding='utf-8') as log:
            run = subprocess.run([py, *args], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        (OUT / f'{name}.exitcode.txt').write_text(str(run.returncode) + '\n', encoding='ascii')
        commands.append(dict(name=name, argv=[py, *args], exitcode=run.returncode,
                             wall_seconds=time.monotonic() - started))
        print('DONE', name, run.returncode, flush=True)
    save('commands.json', dict(env={k: env[k] for k in ['PYTHONDONTWRITEBYTECODE','PYTHONIOENCODING','MPLCONFIGDIR']}, jobs=commands))
    after = protected()
    changed = [p for p, h in before.items() if p in after and after[p] != h]
    missing = sorted(set(before) - set(after))
    save('verification.json', dict(
        jobs_passed=all(c['exitcode'] == 0 for c in commands),
        tests={n: xml_summary(OUT / f'{n}.xml') for n in ['historical_302', 'current_327']},
        historical_302_case_ids_identical=case_ids(ROOT / 'reports/R2_logic_20261126/full.xml') == case_ids(OUT / 'historical_302.xml'),
        original_files=len(before), changed=changed, missing=missing,
        head_unchanged=git('rev-parse', 'HEAD').decode().strip() == identity['head'],
        index_unchanged=git('ls-files', '--stage') == (OUT / 'git_index_before.txt').read_bytes(),
        w3_status_counts=dict(Counter(r['status'] for r in csv.DictReader((ROOT / 'experiments/W3_pixels_20261123/trials.csv').open(encoding='utf-8', newline=''))))))
    print('EVIDENCE COMPLETE', flush=True)


if __name__ == '__main__':
    main()

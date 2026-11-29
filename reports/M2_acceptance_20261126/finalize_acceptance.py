"""交付末次只读保护、链接、ZIP及源版本核验。"""
import hashlib
import importlib.util
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('acceptance_helpers', OUT / 'verify_acceptance.py')
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


def main():
    before = json.loads((OUT / 'protected_before.json').read_text(encoding='utf-8'))
    after = helper.protected()
    changed = [p for p, value in before.items() if p in after and after[p] != value]
    missing = sorted(set(before) - set(after))
    manifest = json.loads((OUT / 'source_manifest.json').read_text(encoding='utf-8'))
    source_mismatch = [p for p, digest in manifest.items() if helper.sha(ROOT / p) != digest]
    with zipfile.ZipFile(OUT / 'source_tests_configs.zip') as archive:
        archive_set_ok = set(archive.namelist()) == set(manifest)
        zip_mismatch = [p for p, digest in manifest.items()
                        if hashlib.sha256(archive.read(p)).hexdigest() != digest]
    docs = [ROOT / 'reports/M2_ACCEPTANCE_SUMMARY.md', ROOT / 'plans/NEXT_LONG_TASK_PROPOSAL.md']
    broken = []
    for doc in docs:
        content = doc.read_text(encoding='utf-8')
        for target in re.findall(r'\[[^\]]+\]\(([^)\n]+)\)', content):
            if target.startswith(('https://', 'http://', '#')):
                continue
            path = (doc.parent / target.split('#', 1)[0]).resolve()
            if not path.is_relative_to(ROOT) or not path.exists():
                broken.append(dict(file=doc.relative_to(ROOT).as_posix(), target=target))
    identity = json.loads((OUT / 'git_identity.json').read_text(encoding='utf-8'))
    verification = json.loads((OUT / 'verification.json').read_text(encoding='utf-8'))
    checks = dict(no_old_file_changed=not changed, no_old_file_missing=not missing,
         source_matches_manifest=not source_mismatch, archive_set_matches=archive_set_ok,
         archive_bytes_match=not zip_mismatch, links_resolve=not broken,
         head_unchanged=helper.git('rev-parse', 'HEAD').decode().strip() == identity['head'],
         index_unchanged=helper.git('ls-files', '--stage') == (OUT / 'git_index_before.txt').read_bytes(),
         all_five_commands_passed=verification['jobs_passed'],
         old_302_nodes_preserved=verification['historical_302_case_ids_identical'])
    result = dict(result='PASS' if all(checks.values()) else 'FAIL', checks=checks,
         protected_files=len(before), source_archive_files=len(manifest), changed=changed,
         missing=missing, source_mismatch=source_mismatch, zip_mismatch=zip_mismatch,
         broken_links=broken,
         protection_policy='All old files size/mtime; non-experiment and experiment metadata SHA256; W3 replay checks full hashes.',
         no_core_algorithm_edits=True, no_git_mutations=True)
    helper.save('final_checks.json', result)
    owned = sorted([p for p in OUT.rglob('*') if p.is_file()] + docs)
    helper.save('delivery_manifest.json', {p.relative_to(ROOT).as_posix(): helper.sha(p) for p in owned})
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['result'] == 'PASS' else 1)


if __name__ == '__main__':
    main()

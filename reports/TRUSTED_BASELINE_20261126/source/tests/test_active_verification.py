"""运行计数由配置与重放推导，不能仅互相凑和。"""
import json
from pathlib import Path
import shutil

import pytest
from handeye.active_verification import verify_active
from handeye.m2_experiments import digest,write_json

ROOT=Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('field',['planned','success','trajectories'])
def test_each_counter_is_checked(tmp_path,field):
    folder=tmp_path/'run'
    shutil.copytree(ROOT/'experiments/W4_active_smoke_20261123',folder)
    status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
    status[field]=999999
    write_json(folder/'run_status.json',status)
    write_json(folder/'artifact_hashes.json',{p.relative_to(folder).as_posix():digest(p)
        for p in folder.rglob('*') if p.is_file() and p.name!='artifact_hashes.json'})
    with pytest.raises(ValueError,match='计数'):
        verify_active(folder)

def test_coordinated_wrong_counters_are_rejected(tmp_path):
    folder=tmp_path/'run'
    shutil.copytree(ROOT/'experiments/W4_active_smoke_20261123',folder)
    status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
    status.update(planned=49,completed=49,success=49,failed=0,trajectories=9)
    write_json(folder/'run_status.json',status)
    write_json(folder/'artifact_hashes.json',{p.relative_to(folder).as_posix():digest(p)
        for p in folder.rglob('*') if p.is_file() and p.name!='artifact_hashes.json'})
    with pytest.raises(ValueError,match='计数'):
        verify_active(folder)

def test_valid_legacy_control():
    assert verify_active(ROOT/'experiments/W4_active_smoke_20261123')['evaluation_trials']==48

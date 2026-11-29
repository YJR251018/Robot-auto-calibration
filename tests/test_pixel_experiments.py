from dataclasses import replace
import json
import numpy as np
import pytest
import handeye.pixel_experiments as pixel
from handeye.pixel_verification import verify_pixels
from handeye.pnp import PnPError,PnPPolicy

def tiny():
    return pixel.PixelConfig(repeats=2,candidate_count=60,sample_count=8,holdout_count=5,
        seed_start=710000,noise_seed=720000,selection_seed=730000,holdout_seed=740000,pixel_sigmas=(0.,.3),methods=('PARK',))

def test_actual_pixel_pipeline_and_replay(tmp_path):
    folder=tmp_path/'pixel'; status=pixel.run_pixels(tiny(),folder)
    assert status['completed']==4 and status['success']==4
    assert verify_pixels(folder)['replayed_pnp_frames']==32
    with pytest.raises(FileExistsError): pixel.run_pixels(tiny(),folder)

def test_pnp_expected_failure_keeps_frame_and_trial(tmp_path,monkeypatch):
    original=pixel.solve_planar_pnp; calls=0
    def fail_later(*args,**kwargs):
        nonlocal calls
        calls+=1
        if calls==17: raise PnPError('injected ambiguity')
        return original(*args,**kwargs)
    monkeypatch.setattr(pixel,'solve_planar_pnp',fail_later)
    folder=tmp_path/'expected'; status=pixel.run_pixels(tiny(),folder)
    assert status['failed']==1 and status['pnp_failed']==1
    frames=json.loads((folder/'frames/sigma0.3_000.json').read_text(encoding='utf-8'))
    assert frames[0]['status']=='error' and 'ambiguity' in frames[0]['reason']

def test_unexpected_pnp_stops_and_persists_trial(tmp_path,monkeypatch):
    def fail(*args,**kwargs): raise NameError('unexpected pixel error')
    monkeypatch.setattr(pixel,'solve_planar_pnp',fail)
    folder=tmp_path/'failed'
    with pytest.raises(NameError): pixel.run_pixels(tiny(),folder)
    status=json.loads((folder/'run_status.json').read_text(encoding='utf-8'))
    assert status['status']=='failed' and status['completed']==1
    assert (folder/'traceback.txt').exists() and not (folder/'summary.json').exists()

@pytest.mark.parametrize('value',[True,-1,complex(1,1),float('nan')])
def test_policy_bad_value(value):
    with pytest.raises(ValueError): replace(PnPPolicy(),ambiguity_gap_px=value).validate()

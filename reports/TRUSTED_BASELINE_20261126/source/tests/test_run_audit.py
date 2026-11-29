import ast,json
from pathlib import Path
import numpy as np
import pytest
from handeye.run_audit import audit_active,compute_metrics,stats

ROOT=Path(__file__).resolve().parents[1]

def test_known_independent_point_metric():
    raw=dict(x_true=np.eye(4),y_true=np.eye(4),points=np.array([[0.,0.,0.],[1.,0.,0.]]),
        holdout_g=np.repeat(np.eye(4)[None],3,axis=0),holdout_q=np.repeat(np.eye(4)[None],3,axis=0))
    x=np.eye(4); x[:3,3]=[.003,.004,0]
    result=compute_metrics(x,raw)
    assert result['point_rmse_mm']==pytest.approx(5.)
    assert result['translation_error_mm']==pytest.approx(5.)
    x=np.eye(4); x[:3,:3]=[[0,-1,0],[1,0,0],[0,0,1]]
    result=compute_metrics(x,raw)
    assert result['rotation_error_deg']==pytest.approx(90.)
    assert result['point_rmse_mm']==pytest.approx(1000.)

def test_empty_single_and_sample_statistics():
    assert all(v is None for v in stats([]).values())
    assert stats([2.])['std'] is None
    assert stats([1.,3.])['std']==pytest.approx(np.sqrt(2))
    assert stats([1.,3.])['q25']==pytest.approx(1.5)

def test_auditor_has_independent_import_boundary():
    tree=ast.parse((ROOT/'src/handeye/run_audit.py').read_text(encoding='utf-8'))
    imports=[node.module or '' for node in ast.walk(tree) if isinstance(node,ast.ImportFrom)]
    assert not any(any(word in module for word in ('active_experiments','evaluation','m2_experiments','pixel_experiments')) for module in imports)

def test_valid_legacy_and_no_changes():
    result=audit_active(ROOT/'experiments/W4_active_smoke_20261123')
    assert result['result']=='PASS' and result['rows']==48
    assert result['actual_attempts']==211 and result['eligible_for_performance_analysis']

def test_failed_run_cannot_be_used_for_performance():
    result=audit_active(ROOT/'experiments/R2_planning_fault_20261126')
    assert result['result']=='INCOMPLETE_RECORD_CONSISTENT'
    assert result['eligible_for_performance_analysis'] is False
    assert result['diagnostic_events']==1

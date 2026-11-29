"""有意在第二repeat首次规划时失败；预期进程退出1，保留落盘证据。"""
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
import handeye.active_sampling as sampling
from handeye.active_experiments import ActiveConfig,run_active

config=ActiveConfig.from_dict(json.loads((ROOT/'configs/w4_active_smoke.json').read_text(encoding='utf-8')))
config=replace(config,budgets=(12,),strategies=('random',))
original=sampling.choose_next
decisions=0
def inject(*args,**kwargs):
    global decisions
    decisions+=1
    if decisions==5:
        raise RuntimeError('R2 evidence: planning failed on repeat 1 before acquisition 9')
    return original(*args,**kwargs)
sampling.choose_next=inject
try:
    run_active(config,ROOT/'experiments/R2_planning_fault_20261126')
finally:
    sampling.choose_next=original

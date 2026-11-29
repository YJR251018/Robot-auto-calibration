"""评价记录提交边界：先估计、后CSV；不提供跨文件事务或自动恢复。"""
import csv
from pathlib import Path

from .m2_experiments import write_json


def read_trials(folder):
    path=Path(folder)/'trials.csv'
    if not path.exists(): return []
    data=path.read_bytes()
    if data and not data.endswith(b'\n'): raise ValueError('评价CSV尾行未完整提交')
    with path.open(encoding='utf-8',newline='') as handle:
        reader=csv.DictReader(handle,strict=True)
        rows=list(reader)
        if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)):
            raise ValueError('评价CSV表头非法')
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError('评价CSV存在不完整行')
    ids=[row['trial_id'] for row in rows]
    if len(ids)!=len(set(ids)): raise ValueError('评价CSV重复trial_id')
    return rows


def write_estimate(folder,trial_id,value):
    if Path(trial_id).name!=trial_id: raise ValueError('估计ID不能包含路径')
    target=Path(folder)/'estimates'/f'{trial_id}.json'
    if target.exists(): raise FileExistsError(target)
    pending=target.with_suffix('.json.pending')
    write_json(pending,value)
    pending.replace(target)


def append_trial(folder,row):
    """完整行写出并flush即提交；异常后由read_trials核对磁盘证据。"""
    path=Path(folder)/'trials.csv'
    existing=read_trials(folder)
    if any(item['trial_id']==row['trial_id'] for item in existing): raise ValueError('拒绝重复提交')
    new=not path.exists()
    if not new:
        with path.open(encoding='utf-8',newline='') as handle:
            if next(csv.reader(handle))!=list(row): raise ValueError('评价CSV字段改变')
    with path.open('a',encoding='utf-8',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(row))
        if new: writer.writeheader()
        writer.writerow(row)
        handle.flush()


def write_running_status(folder,status):
    write_json(Path(folder)/'run_status.json',status)

"""W5单因素配对、数据一致性和失败分母审计；输出负结果。"""
from pathlib import Path
from collections import Counter
import csv,json
import numpy as np

ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'reports/W5_evidence_20261123'
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def load_rows(folder):
    with (folder/'trials.csv').open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))
base=ROOT/'experiments/W4_active_20261123'; base_rows=load_rows(base)
records=[]; checks={}; statuses={}
for name in ('margin0','margin48','scene2','pixel05'):
    folder=ROOT/f'experiments/W5_{name}_20261123'
    assert read(OUT/f'{name}_verification.json')['result']=='PASS'
    statuses[name]=read(folder/'run_status.json'); assert statuses[name]['completed']==360
    for repeat in range(30):
        with np.load(base/f'raw/repeat_{repeat:03d}.npz',allow_pickle=False) as a, np.load(folder/f'raw/repeat_{repeat:03d}.npz',allow_pickle=False) as b:
            if name!='scene2':
                for key in a.files: np.testing.assert_array_equal(a[key],b[key])
            else:
                for key in ('pixels','q_true','standard_noise','visible','points','ids','holdout_q'):
                    np.testing.assert_array_equal(a[key],b[key])
                left=b['y_true']@np.linalg.inv(a['y_true']); right=a['x_true']@np.linalg.inv(b['x_true'])
                np.testing.assert_allclose(b['g'],left@a['g']@right,atol=1e-12,rtol=0)
    variant_rows=load_rows(folder)
    for strategy in ('visibility_coverage','feedback'):
        a={int(r['repeat']):r for r in base_rows if r['strategy']==strategy and r['method']=='PARK' and int(r['budget'])==30}
        b={int(r['repeat']):r for r in variant_rows if r['strategy']==strategy and r['method']=='PARK' and int(r['budget'])==30}
        common=[i for i in sorted(a) if a[i]['status']==b[i]['status']=='ok']
        delta=np.array([float(b[i]['point_rmse_mm'])-float(a[i]['point_rmse_mm']) for i in common])
        interval=None
        if len(delta)>1:
            rng=np.random.default_rng(850000)
            interval=np.quantile(rng.choice(delta,(2000,len(delta)),replace=True).mean(axis=1),[.025,.975]).tolist()
        records.append(dict(variant=name,strategy=strategy,paired_success=len(common),total=30,
            base_failed=sum(r['status']!='ok' for r in a.values()),variant_failed=sum(r['status']!='ok' for r in b.values()),
            mean_delta_mm=float(delta.mean()) if len(delta) else None,ci95_mm=interval,
            variant_mean_rmse_mm=float(np.mean([float(r['point_rmse_mm']) for r in b.values() if r['status']=='ok'])),
            mean_attempts_all=float(np.mean([int(r['attempts_used']) for r in b.values()])),
            worse_in_pairs=int(np.sum(delta>1e-10)),pairs=[dict(repeat=i,delta_mm=float(d)) for i,d in zip(common,delta)]))
    checks[name]='all30shared_arrays_passed' if name!='scene2' else 'all30equivariance_relations_passed'
result=dict(result='PASS',variants=statuses,data_checks=checks,comparisons=records,
             planned_evaluation_trials=1440,completed=sum(s['completed'] for s in statuses.values()),
             succeeded=sum(s['success'] for s in statuses.values()),failed=sum(s['failed'] for s in statuses.values()))
(OUT/'audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
lines=['# W5稳健性与消融报告','', '日期2026-11-23。四个配置先冻结，各30配对repeat、两策略、三预算、两方法，共1440评价试次及240路径，全部按保存观测重放。','',
       f"实际成功{result['succeeded']}、失败{result['failed']}、未运行0。失败保留，不换种子。",'',
       '| 变体 | 策略 | 成功配对/30 | 基线失败/变体失败 | RMSE配对差mm | 95%bootstrap区间mm | 变体成功RMSE均值mm | 全体尝试均值 |',
       '| --- | --- | --- | --- | --- | --- | --- | --- |']
for r in records:
    ci=r['ci95_mm']; ci='未定义' if ci is None else f"[{ci[0]:.6f}, {ci[1]:.6f}]"
    lines.append(f"| {r['variant']} | {r['strategy']} | {r['paired_success']}/30 | {r['base_failed']}/{r['variant_failed']} | {r['mean_delta_mm']:.6f} | {ci} | {r['variant_mean_rmse_mm']:.6f} | {r['mean_attempts_all']:.3f} |")
lines+=['','表为PARK、预算30，差值=变体-主配置；只在共同成功repeat配对，失败率仍按全部30计算。bootstrap按repeat重采样2000次，种子850000。全体尝试包含初始化失败，不能单独把低成本当优势。',
 '', 'margin0/48只改预测余量，实际可见性始终16pixel；pixel05只增加实际像素噪声。三组与主配置30套原始数组逐字节一致，噪声表按同一ID缩放。不得把条件间共用repeat合并成更多独立重复。',
 '', 'scene2保持Q/像素分布不变，由新X/Y导出G，验证了G\'=L G R形式的协变关系。它是表示/安装变换不变性检查；近零差值不代表在更困难的独立物理场景下仍稳定。没有把这组当作新视觉难度成果。',
 '', '存在无收益、变差或区间跨零时照实解释，不能强求余量越大越好。反馈停止规则仅观察参数稳定性，精度/成本取舍没有被消除。多个次要比较为探索性，没有做全家族多重比较校正，不据此宣称普遍最优。',
 '', '实际命令/退出码见W5_evidence_20261123/commands.json；各配置、run/verify日志、audit.json同目录。原始路径experiments/W5_<变体>_20261123，逐步评分与失败原因保存paths/*.jsonl。',
 '', '未开展粗初值偏差、系统偏差、畸变、遮挡、真实检测或实机验证。本周主线基础稳健性/消融已交付，这些扩展保留下一轮。']
(ROOT/'reports/W5_development_report_20261123.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='comparisons'},indent=2))
print(json.dumps([{k:v for k,v in r.items() if k!='pairs'} for r in records],indent=2))

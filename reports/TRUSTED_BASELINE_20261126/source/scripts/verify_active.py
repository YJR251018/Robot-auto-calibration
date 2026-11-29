"""W4完整路径重放CLI。"""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from handeye.active_verification import verify_active
def main():
    p=argparse.ArgumentParser(); p.add_argument('--run',type=Path,required=True); p.add_argument('--report',type=Path,required=True)
    a=p.parse_args(); target=a.report.resolve()
    if not target.is_relative_to(ROOT) or target.is_relative_to(a.run.resolve()) or target.exists(): p.error('核验报告须为项目内实验目录外新文件')
    result=verify_active(a.run)
    with target.open('x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__': main()

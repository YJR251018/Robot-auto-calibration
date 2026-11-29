"""只读独立审计；报告写项目内且在输入实验目录之外。"""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from handeye.run_audit import audit_active

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--run',type=Path,required=True); parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args(); report=args.report.resolve()
    if not report.is_relative_to(ROOT) or report.is_relative_to(args.run.resolve()) or report.exists(): parser.error('报告须为项目内输入目录外的新文件')
    result=audit_active(args.run)
    with report.open('x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__': main()

"""从保存二维点重放W3，核验报告放在项目内实验目录外新文件。"""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from handeye.pixel_verification import verify_pixels
def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--run',type=Path,required=True); parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args(); p=args.report.resolve()
    if not p.is_relative_to(ROOT) or p.is_relative_to(args.run.resolve()) or p.exists(): parser.error('报告须为项目内实验目录外新文件')
    result=verify_pixels(args.run)
    with p.open('x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__': main()

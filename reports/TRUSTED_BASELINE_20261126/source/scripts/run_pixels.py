"""W3运行入口；项目内全新目录。"""
import argparse,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.venv/matplotlib-cache'))
from handeye.pixel_experiments import PixelConfig,run_pixels

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--config',type=Path,required=True); parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if not args.output.resolve().is_relative_to(ROOT): parser.error('输出须在项目内')
    config=PixelConfig.from_dict(json.loads(args.config.read_text(encoding='utf-8')))
    print(json.dumps(run_pixels(config,args.output),ensure_ascii=False,indent=2))
if __name__=='__main__': main()

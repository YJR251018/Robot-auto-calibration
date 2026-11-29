"""W4运行入口，输出项目内新目录。"""
import argparse,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.venv/matplotlib-cache'))
from handeye.active_experiments import ActiveConfig,run_active
def main():
    p=argparse.ArgumentParser(); p.add_argument('--config',type=Path,required=True); p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT): p.error('输出须为项目内新目录')
    print(json.dumps(run_active(ActiveConfig.from_dict(json.loads(a.config.read_text(encoding='utf-8'))),a.output),ensure_ascii=False,indent=2))
if __name__=='__main__': main()

"""Run the final regression cases against the saved pre-fix verifier.

The working source is never replaced. The original module is loaded in this
process only, with its package context preserved for relative imports.
"""
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
import handeye
import pytest

module = types.ModuleType('handeye.pixel_verification')
module.__package__ = 'handeye'
module.__file__ = str(Path(__file__).with_name('pixel_verification.py.before'))
exec(compile(Path(module.__file__).read_text(encoding='utf-8'), module.__file__, 'exec'), module.__dict__)
sys.modules[module.__name__] = module
handeye.pixel_verification = module
raise SystemExit(pytest.main(sys.argv[1:]))

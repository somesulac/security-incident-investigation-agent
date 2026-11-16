"""Optional runner for embedded Python installations that ignore PYTHONPATH."""
import runpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / '.python-deps'), str(root / 'backend')]
module = sys.argv.pop(1)
runpy.run_module(module, run_name='__main__', alter_sys=True)

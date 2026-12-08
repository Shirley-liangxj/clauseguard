"""连跑 N 次评测，观察指标波动（LLM 精修不是完全确定性的）。

用法：python scripts/eval_variance.py [次数]
输出：每次运行的「精修前 → 精修后」P/R/F1 + 汇总区间。
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3

PCT = re.compile(r"(\d+\.\d)%")
ROWS = []
for i in range(1, N + 1):
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "eval.py")],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout
    line_p = next((ln for ln in out.splitlines() if "精确率 Precision" in ln), "")
    line_r = next((ln for ln in out.splitlines() if "召回率 Recall" in ln), "")
    line_f = next((ln for ln in out.splitlines() if ln.startswith("| F1")), "")
    p = PCT.findall(line_p)
    r = PCT.findall(line_r)
    f = re.findall(r"(\d\.\d+)", line_f)
    if len(p) == 2 and len(r) == 2 and len(f) == 2:
        ROWS.append({"before": (p[0], r[0], f[0]), "after": (p[1], r[1], f[1])})
        print(f"run {i}: 精修前 P={p[0]} R={r[0]} F1={f[0]} → 精修后 P={p[1]} R={r[1]} F1={f[1]}")

if ROWS:
    print("\n汇总（精修后）：")
    print(f"  P  {sorted({x['after'][0] for x in ROWS})}")
    print(f"  R  {sorted({x['after'][1] for x in ROWS})}")
    print(f"  F1 {sorted({x['after'][2] for x in ROWS})}")

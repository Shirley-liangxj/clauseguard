"""一键自检：把"这个项目现在能不能对外说"变成一条命令。

面向两类人：
- 不懂代码的人（用户本人）：只看最后一屏 ✅/❌ 和一句人话结论；
- 接手的 AI / 面试官：`python scripts/selfcheck.py` 就能复现全部关键结论。

它**只做离线检查**，不调模型、不联网、不改任何文件：
  1) 跑单元测试（tests/，数量以实际输出为准，本文不写死）；
  2) 重算规则档基线（2 份标注合同），核对 TP/FP/FN 与 P/R/F1；
  3) 扫对外文档里的"高危数字/措辞"，没带限定词的直接报错；
  4) 核对演示脚本里的数字与实跑一致（改规则没改稿子，这里会红）；
  5) 核对落地页指标标注、样本数、免责与三条限定；
  6) 查仓库卫生（禁入库文件、部署包是否带走本地库、未跟踪文件清单）。

退出码：0 = 全绿；1 = 有 ❌。
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Windows 的管道/重定向默认走 GBK，打 ❌ 会抛 UnicodeEncodeError 直接崩；这里兜底成 utf-8
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ANNOT_DIR = ROOT / "data" / "contracts" / "annotations"
RAW_DIR = ROOT / "data" / "contracts" / "raw"

# 对外文档：README + docs 下所有 md（docs/09 是内部记录，不参与对外口径检查）
PUBLIC_DOCS = [ROOT / "README.md"] + sorted(
    p for p in (ROOT / "docs").glob("*.md") if "09-" not in p.name
)

# 出自"姊妹实现"（4 个 clause 属性口径）的数字，引用时必须带限定词
SISTER_NUMBERS = re.compile(r"91\.7\s*%|95\.8\s*%|90\.0\s*%|81\.8\s*%")
QUALIFIER = re.compile(r"姊妹|外部|未复现|未复现于本仓库|不可直接引用|口径不同")

# 没有真实用户证据就不能出现的说法。但“不等于付费”“不得声称已验证”这类**警告句**要排除。
UNSUPPORTED_CLAIMS = re.compile(
    r"用户验证通过|已完成用户验证|客户在使用|已上线运行|日均处理|付费用户|PMF"
)
NEGATION = re.compile(r"不等于|不能|不得|禁止|别把|尚未|未验证|不算|不是|报错|检查|扫描|自检")

# 禁止入库（含浏览器登录态或内部记录）。注意 raw/ 只指仓库根目录下的采集目录，
# 不要误伤 data/contracts/raw/（那是评测样本，本来就该入库）。
FORBIDDEN_TRACKED = re.compile(
    r"(^|/)(\.xhs-profile|\.xhs-state\.json|xhs_[^/]*\.(py|mjs)|_shots/|config\.local\.json|deploy\.env)|"
    r"^raw/|^\.env$|data/(contracts_lead|reports_lead)/|docs/09-[^/]*\.md"
)

EXPECTED = {"tp": 13, "fp": 7, "fn": 0}


class Checker:
    def __init__(self) -> None:
        self.rows: list[tuple[str, bool, str]] = []

    def add(self, name: str, ok: bool, detail: str) -> None:
        self.rows.append((name, ok, detail))
        mark = "✅" if ok else "❌"
        print(f"  {mark} {name}：{detail}")

    def warn(self, name: str, detail: str) -> None:
        print(f"  ⚠️  {name}：{detail}")


def check_tests(c: Checker) -> None:
    print("\n[1/6] 单元测试")
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    ran = re.search(r"Ran (\d+) tests?", proc.stderr + proc.stdout)
    n = ran.group(1) if ran else "?"
    ok = proc.returncode == 0
    c.add("单元测试", ok, f"{n} 例，{'全绿' if ok else '有失败'}（0.1 秒内，不联网）")
    if not ok:
        tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
        print("     失败摘要：" + " / ".join(tail))


def check_baseline(c: Checker) -> None:
    print("\n[2/6] 规则档基线（对外承诺的核心数字）")
    if not (ANNOT_DIR.is_dir() and RAW_DIR.is_dir()):
        c.warn("规则档基线", "样本不在仓库里，跳过")
        return
    sys.path.insert(0, str(ROOT))
    from src.detector import detect  # 延迟导入，避免无数据时也加载

    tp = fp = fn = 0
    detail = []
    for ap in sorted(ANNOT_DIR.glob("*.json")):
        ann = json.loads(ap.read_text(encoding="utf-8"))
        cid = ann["contract_id"]
        raw = (RAW_DIR / f"{cid}.txt").read_text(encoding="utf-8")
        gt = {f["rule_id"] for f in ann["findings"]}
        pred = {f["rule_id"] for f in detect(raw)}
        t, p, n = len(gt & pred), len(pred - gt), len(gt - pred)
        tp, fp, fn = tp + t, fp + p, fn + n
        detail.append(f"{cid} {t}/{p}/{n}")
    ok = (tp, fp, fn) == (EXPECTED["tp"], EXPECTED["fp"], EXPECTED["fn"])
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    c.add("规则档基线", ok,
          f"TP{tp}/FP{fp}/FN{fn} → P {prec:.3f} / R {rec:.3f} / F1 {f1:.3f}（{'与对外口径一致' if ok else '与承诺不符，禁止对外引用'}）")
    print(f"     明细：{'，'.join(detail)}（格式 TP/FP/FN）")


def check_public_claims(c: Checker) -> None:
    print("\n[3/6] 对外文档口径")
    bad_number: list[str] = []
    bad_claim: list[str] = []
    for path in PUBLIC_DOCS:
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines, 1):
            # 表格行本身不带限定词，关键是它上文有归属说明（docs/04 就是这种写法），
            # 所以往前看 12 行，有任何限定词就算已标明。
            window = "\n".join(lines[max(0, i - 13):i])
            if SISTER_NUMBERS.search(line) and not (QUALIFIER.search(line) or QUALIFIER.search(window)):
                bad_number.append(f"{path.relative_to(ROOT)}:{i}")
            if UNSUPPORTED_CLAIMS.search(line) and not NEGATION.search(line):
                bad_claim.append(f"{path.relative_to(ROOT)}:{i}「{line.strip()[:40]}」")
    c.add("姊妹实现数字都带了限定词", not bad_number,
          "无裸引用" if not bad_number else f"{len(bad_number)} 处缺限定：" + "；".join(bad_number[:3]))
    c.add("没有无证据的用户/付费宣称", not bad_claim,
          "无" if not bad_claim else "；".join(bad_claim[:3]))


def check_hygiene(c: Checker) -> None:
    print("\n[5/6] 仓库卫生")
    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
    leaked = [p for p in tracked.stdout.splitlines() if FORBIDDEN_TRACKED.search(p)]
    c.add("禁入库文件未被跟踪", not leaked,
          "干净" if not leaked else "已入库：" + "、".join(leaked[:3]) + "（需重写 git 历史）")

    untracked = [ln[3:].strip().strip('"') for ln in status.stdout.splitlines() if ln.startswith("??")]
    plain = [p for p in untracked if not p.startswith(("data/tmp/", ".xhs", "raw/"))
             and not pathlib.Path(p).name.startswith(("xhs_", "_"))]
    if plain:
        c.warn("未跟踪文件", f"{len(plain)} 个待决定是否入库：" + "、".join(plain[:4]))
    else:
        c.add("工作区无待决文件", True, "干净")


def check_demo_facts(c: Checker, demo_text: str | None = None) -> None:
    """演示脚本里的数字必须等于现场真跑出来的数字。

    这一条防的是最尴尬的失败：稿子上写"8 条命中、商务层 3 条"，上台点开却是 10 条、
    4 条——面试官不会说，但你已经不可信了。规则一改，这里就会红。
    """
    print("\n[4/6] 演示脚本与实测一致")
    raw = RAW_DIR / "zoom-terms.txt"
    demo = ROOT / "docs" / "08-五分钟演示脚本.md"
    if not raw.is_file() or (demo_text is None and not demo.is_file()):
        c.warn("演示脚本", "样例脚本或合同不在仓库里，跳过")
        return
    sys.path.insert(0, str(ROOT))
    from src.detector import detect
    from src.doc_type import classify
    from src.verdict import summarize

    text = raw.read_text(encoding="utf-8")
    findings = detect(text)
    s = summarize(findings, classify(text).type)
    by_layer = {x["layer"]: x["total"] for x in s["by_layer"]}
    doc = demo_text if demo_text is not None else demo.read_text(encoding="utf-8")
    expected = [
        f"{len(findings)} 条命中",
        f"高 {s['counts']['high']} / 中 {s['counts']['medium']} / 低 {s['counts']['low']}",
        f"商务层 {by_layer.get('L1', 0)} 条",
        f"服务层 {by_layer.get('L2', 0)} 条",
        f"法律风险层 {by_layer.get('L4', 0)} 条",
    ]
    missing = [e for e in expected if e not in doc]
    c.add("演示脚本数字", not missing,
          "与实测一致：" + "、".join(expected) if not missing
          else "稿子里找不到/已过时：" + "、".join(missing))


def check_landing_claims(c: Checker, html: str | None = None) -> None:
    """落地页是最容易被外人打开的一页，它的数字必须与实测口径一致。"""
    if html is None:
        f = ROOT / "web" / "static" / "landing.html"
        html = f.read_text(encoding="utf-8") if f.exists() else ""

    # 1) 65% -> 100% 是精确率；召回率是 100% -> 92.3-100%，别把两者标反
    mislabel = "65% \u2192 100%</b><span>\u7cbe\u4fee\u540e\u6761\u6b3e\u53ec\u56de\u7387</span>" in html
    c.add("\u843d\u5730\u9875\u6307\u6807\u6807\u6ce8\u4e0e\u5b9e\u6d4b\u53e3\u5f84\u4e00\u81f4", not mislabel,
          "65% \u662f\u7cbe\u786e\u7387\uff0c\u4e0d\u662f\u53ec\u56de\u7387" if mislabel else "\u53e3\u5f84\u6b63\u786e")
    # 2) 评测样本是 2 份合同 13 条标注，不是 13 份合同
    wrong_n = "13 \u4efd\u4eba\u5de5\u6807\u6ce8" in html
    c.add("\u843d\u5730\u9875\u6837\u672c\u6570\u4e0d\u88ab\u653e\u5927", not wrong_n,
          "\u5199\u6210 13 \u4efd\u5408\u540c\uff0c\u5b9e\u4e3a 2 \u4efd / 13 \u6761" if wrong_n else "2 \u4efd / 13 \u6761")
    # 3) 免责声明与三条限定必须在页脚出现
    need = ["\u4e0d\u6784\u6210\u6cd5\u5f8b\u610f\u89c1", "\u65e0\u771f\u5b9e\u7528\u6237\u9a8c\u8bc1", "\u65e0\u4eba\u5de5\u901a\u8bfb\u57fa\u7ebf"]
    miss = [w for w in need if w not in html]
    c.add("\u843d\u5730\u9875\u514d\u8d23\u4e0e\u9650\u5b9a\u9f50\u5168", not miss,
          "\u7f3a\uff1a" + "\u3001".join(miss) if miss else "\u514d\u8d23 + \u4e09\u6761\u9650\u5b9a\u5747\u5728")


def main() -> int:
    print("=" * 64)
    print("ClauseGuard 一键自检（离线，不调模型，不改文件）")
    print("=" * 64)
    c = Checker()
    check_tests(c)
    check_baseline(c)
    check_public_claims(c)
    check_demo_facts(c)
    check_landing_claims(c)
    check_hygiene(c)

    # 部署包不许带走本地库（含用户 pw_hash）与临时文件
    dep = ROOT / "scripts" / "deploy_aliyun.py"
    if dep.exists():
        dt = dep.read_text(encoding="utf-8")
        bad = [k for k in ("data/clauseguard.db", "data/tmp") if k not in dt]
        c.add("部署排除本地库与临时目录", not bad,
              ("部署脚本未排除：" + "、".join(bad) + "（会连用户表一起上传）") if bad else "已排除")
    failed = [r for r in c.rows if not r[1]]
    print("\n" + "=" * 64)
    if failed:
        print(f"结论：有 {len(failed)} 项没过 —— " + "、".join(r[0] for r in failed))
        print("对外材料先别发；把上面的 ❌ 修掉再看。")
        return 1
    print("结论：核心承诺与仓库现状一致。可以对外说的只有：")
    print("  2 份文档（1 份 MSA + 1 份 ToS）/ 13 条人工标注；规则档 P .650 R 1.000 F1 .788；")
    print("  加模型精修后 P 1.000 R .923–1.000（三次抽样）。")
    print("  必须同时说：样本小、自标注、无真实用户验证、无人工通读基线、无付费验证。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""LLM 精修接口（火山方舟 / 豆包，OpenAI 兼容协议）。

核心思路：关键词预筛保证高召回（不漏），LLM 精修保证高精确（删误报）。
本模块只做「过滤误报」——把预筛出的候选逐条交给豆包判断是否真实存在该风险。

配置优先级：环境变量 > config.local.json > 内置默认值。
- 环境变量：CLAUSEGUARD_LLM_KEY / CLAUSEGUARD_LLM_MODEL / CLAUSEGUARD_LLM_BASE_URL
- config.local.json（项目根目录，已 gitignore）：{"api_key":"...","model":"...","base_url":"..."}
无 Key 时自动退回「离线透传」，流水线照跑，只是不删误报。
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_LOCAL_CFG = _ROOT / "config.local.json"

_DEFAULT = {
    "provider": "volcengine",
    "api_key": "",
    "model": "doubao-1-5-pro-32k-250115",
    "base_url": "https://ark.cn-beijing.volces.com/api/v3",
}


def _load_config() -> dict:
    cfg = dict(_DEFAULT)
    if _LOCAL_CFG.exists():
        try:
            data = json.loads(_LOCAL_CFG.read_text(encoding="utf-8"))
            for k in ("api_key", "model", "base_url", "provider"):
                if data.get(k):
                    cfg[k] = data[k]
        except Exception:
            pass
    # 环境变量优先级最高
    for env, key in (
        ("CLAUSEGUARD_LLM_KEY", "api_key"),
        ("CLAUSEGUARD_LLM_MODEL", "model"),
        ("CLAUSEGUARD_LLM_BASE_URL", "base_url"),
    ):
        if os.environ.get(env):
            cfg[key] = os.environ[env]
    # 欠费/停机/不想花钱时整体停用：不删 key，只是不调用。
    # 产品行为必须与「没有 key」完全一致（纯规则档），不能因为停用而 500。
    if os.environ.get("CLAUSEGUARD_LLM_OFF", "").strip().lower() in {"1", "true", "yes", "on"}:
        cfg["api_key"] = ""
    return cfg


def llm_off() -> bool:
    """是否被显式停用（与「没配 key」区分，用于报告里说清原因）。"""
    return os.environ.get("CLAUSEGUARD_LLM_OFF", "").strip().lower() in {"1", "true", "yes", "on"}


def llm_available() -> bool:
    """是否已配置可用的 API Key（被停用时为 False）。"""
    return bool(_load_config()["api_key"])


def _call(cfg: dict, system: str, user: str) -> str:
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    payload = {
        "model": cfg["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.0,
        "stream": False,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"LLM HTTP {e.code}: {detail[:500]}") from e
    _record_usage(body.get("usage") or {}, cfg.get("model", ""))
    return body["choices"][0]["message"]["content"]


def _record_usage(usage: dict, model: str) -> None:
    """记录每次调用的 token 数，用于回答「一次审查要花多少钱」。

    价格不写死在代码里（会过时）：用环境变量
    CLAUSEGUARD_PRICE_IN / CLAUSEGUARD_PRICE_OUT（元/百万 token）折算，未配置就只记 token。
    """
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    if not (prompt or completion):
        return
    try:
        price_in = float(os.environ.get("CLAUSEGUARD_PRICE_IN", "0") or 0)
        price_out = float(os.environ.get("CLAUSEGUARD_PRICE_OUT", "0") or 0)
    except ValueError:
        price_in = price_out = 0.0
    cost = prompt / 1e6 * price_in + completion / 1e6 * price_out
    row = {
        "ts": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "model": model, "prompt_tokens": prompt, "completion_tokens": completion,
        "cost_cny": round(cost, 6),
    }
    try:
        os.makedirs("data", exist_ok=True)
        with open("data/llm_usage.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass
    print(f"[llm] tokens in={prompt} out={completion}" +
          (f"，约 ¥{cost:.4f}" if cost else ""))


def _parse_decisions(content: str):
    """从模型回复里稳健地抠出 JSON（容忍 ```json 围栏、前后废话）。"""
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
        return data.get("decisions")
    except Exception:
        return None


def _decide(candidates: list[dict], doc_type: str = "") -> list[dict] | None:
    """把候选条款成批送给 LLM 判断，返回 decisions 列表；任何失败都返回 None。"""
    cfg = _load_config()
    if not cfg["api_key"]:
        return None

    items = [
        {
            "rule_id": c["rule_id"],
            "name": c["name"],
            # 用比展示引文更宽的上下文：判断误报要看得到「豁免句/但书」，
            # 只给 220 字的短引文会把「责任上限」这类条款的但书切掉，导致真阳性被删。
            "quote": (c.get("context") or c["quote"])[:700],
        }
        for c in candidates
    ]
    system = (
        "你是资深采购方法务，帮助采购方审查 SaaS 服务协议。"
        "下面给出一批「关键词引擎预筛」出的候选风险条款，请你逐条判断是否**真实存在**该风险。"
        "关键词命中但语境不符的，要判为误报（keep=false）。"
        "例如：quote 讲的是『客户自行使用 AI 功能』，就不算『客户数据被用于训练』；"
        "quote 讲的是『供应商对自己知识产权的所有权』，就不算『客户数据归属不清』。"
    )
    user = (
        f"文档类型：{doc_type or '未知'}\n"
        f"候选条款（JSON）：\n{json.dumps(items, ensure_ascii=False)}\n\n"
        "只输出一个 JSON 对象，格式："
        '{"decisions":[{"rule_id":"R09","keep":false,"reason":"一句话中文理由"}]}'
    )

    try:
        decisions = _parse_decisions(_call(cfg, system, user))
    except Exception as exc:  # 网络/鉴权/解析失败都不致命：透传保召回
        print(f"[llm] 精修失败，已透传关键词结果：{exc}")
        return None
    if not decisions:
        return None
    return [d for d in decisions if isinstance(d, dict) and d.get("rule_id")]


def refine_detailed(candidates: list[dict], doc_type: str = "") -> dict:
    """带理由的精修，供 Web 界面展示「为什么这条被删掉」。

    返回 {"findings": 保留项, "dropped": [{rule_id,name,reason}], "used_llm": bool}。
    无 Key / 调用失败时 used_llm=False 且全部保留（宁多勿漏）。
    """
    if not candidates:
        return {"findings": [], "dropped": [], "used_llm": False}

    decisions = _decide(candidates, doc_type)
    if decisions is None:
        # 说清为什么没精修：停用 / 没配 key / 调用失败，三种在界面上是不同的话术
        if llm_off():
            why = "disabled"
        elif not _load_config()["api_key"]:
            why = "no_key"
        else:
            why = "failed"
        return {"findings": candidates, "dropped": [], "used_llm": False, "llm_skip": why}

    by_id = {d["rule_id"]: d for d in decisions if isinstance(d, dict) and d.get("rule_id")}

    kept, dropped, unmentioned = [], [], 0
    for c in candidates:
        d = by_id.get(c["rule_id"])
        if d is None:
            # 模型没提到的候选一律保留：漏掉一条真风险，比多留一条误报贵得多
            unmentioned += 1
            kept.append(c)
        elif d.get("keep"):
            kept.append(c)
        else:
            dropped.append({
                "rule_id": c["rule_id"],
                "name": c["name"],
                "severity": c["severity"],
                "layer": c["layer"],
                "subclass": c.get("subclass", ""),
                "quote": c["quote"],
                "reason": d.get("reason") or "模型判定为误报",
            })
    if unmentioned:
        print(f"[llm] 模型未提及 {unmentioned} 条候选，已按宁多勿漏保留")
    if dropped:
        print(f"[llm] 精修删除误报 {len(dropped)} 条：{', '.join(d['rule_id'] for d in dropped)}")
    return {"findings": kept, "dropped": dropped, "used_llm": True}


def refine(candidates: list[dict], doc_type: str = "") -> list[dict]:
    """对关键词候选做 LLM 精修，过滤误报。无 Key 或调用失败时透传（宁多勿漏）。"""
    return refine_detailed(candidates, doc_type)["findings"]

"""分层元数据：把 L1–L4 的层级名、子类名集中在这里。

产品定义（docs/01）里的「分层」是核心差异点，界面和报告都要按层组织，
所以层/子类的**显示名**必须只有一处定义，避免文档、CLI、Web 三处各说各话。
"""

# 层级顺序 + 显示名 + 一句话说明（界面里的分组标题用）
LAYERS = {
    "L1": {
        "name": "商务层",
        "desc": "钱和期限：涨价、续约、付款、退款",
        "order": 1,
    },
    "L2": {
        "name": "服务层",
        "desc": "供应商承诺什么：服务范围、SLA、支持补偿",
        "order": 2,
    },
    "L3": {
        "name": "数据与合规层",
        "desc": "数据归谁、去哪里：所有权、出境、子处理方、删除",
        "order": 3,
    },
    "L4": {
        "name": "法律风险层",
        "desc": "出了事谁担责：责任上限、赔偿、终止、管辖",
        "order": 4,
    },
}

# 子类显示名（与 docs/02 的表格一一对应）
SUBCLASSES = {
    "L1.1": "价格与涨价",
    "L1.2": "期限与续约",
    "L1.3": "付款与退款",
    "L2.1": "服务范围与变更",
    "L2.2": "SLA 与可用性",
    "L2.3": "支持与补偿",
    "L3.1": "数据所有权与使用",
    "L3.2": "数据出境与子处理方",
    "L3.3": "安全与保密",
    "L3.4": "退出时的数据返还与删除",
    "L4.1": "责任限制",
    "L4.2": "赔偿与免责",
    "L4.3": "终止与解除",
    "L4.4": "争议解决与适用法律",
}

# 文档类型显示名（界面里把 user-tos 之类翻成人话）
DOC_TYPE_ZH = {
    "customer-agreement": "客户协议 / 主协议（MSA）",
    "user-tos": "终端用户条款（ToS）",
    "dpa": "数据处理附录（DPA）",
    "sla": "服务等级协议（SLA）",
    "order-form": "订单表（Order Form）",
    "unknown": "未能识别的文档",
}


def layer_name(code: str) -> str:
    return LAYERS.get(code, {}).get("name", code)


def subclass_name(code: str) -> str:
    return SUBCLASSES.get(code, code)


def doc_type_zh(code: str) -> str:
    return DOC_TYPE_ZH.get(code, code)

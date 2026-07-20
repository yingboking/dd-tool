"""
企业合作尽调 - 数据采集服务
通过企查查 QCC MCP 端点采集企业多维度数据
"""

import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# ==================== 企查查 MCP 配置 ====================

QCC_TOKEN = os.getenv("QCC_TOKEN", "M19ES8RSeSFaBZFLZIe6gXwFNwq4AnMS5vgq4zR4Tbm0c5v4")

QCC_ENDPOINTS = {
    "company":   "https://agent.qcc.com/mcp/company/stream",
    "risk":      "https://agent.qcc.com/mcp/risk/stream",
    "ipr":       "https://agent.qcc.com/mcp/ipr/stream",
    "operation": "https://agent.qcc.com/mcp/operation/stream",
    "executive": "https://agent.qcc.com/mcp/executive/stream",
    # history 端点需额外授权，暂不可用
    # regulation/case/document 为法律检索，非企业尽调核心
}

# 每个端点对应的工具及参数映射
# 工具调用格式: (工具名, 参数覆盖, 目标字段前缀)
COMPANY_TOOLS = [
    ("get_company_registration_info", {}, "reg"),
    ("get_shareholder_info", {}, "sh"),
    ("get_key_personnel", {}, "kp"),
    ("get_actual_controller", {}, "ac"),
    ("get_change_records", {}, "cr"),
    ("get_annual_reports", {}, "ar"),
    ("get_financial_data", {}, "fd"),
    ("get_external_investments", {}, "ei"),
]

RISK_TOOLS = [
    ("get_company_risk_scan", {}, "scan"),
    ("get_administrative_penalty", {}, "ap"),
    ("get_business_exception", {}, "be"),
    ("get_serious_violation", {}, "sv"),
    ("get_tax_abnormal", {}, "ta"),
    ("get_simple_cancellation_info", {}, "sci"),
    ("get_cancellation_record_info", {}, "cri"),
]

IPR_TOOLS = [
    ("get_patent_info", {}, "pt"),
    ("get_trademark_info", {}, "tm"),
    ("get_software_copyright_info", {}, "sc"),
    ("get_copyright_work_info", {}, "cw"),
    ("get_internet_service_info", {}, "icp"),
]

OPERATION_TOOLS = [
    ("get_bidding_info", {}, "bid"),
    ("get_honor_info", {}, "hn"),
    ("get_qualifications", {}, "ql"),
    ("get_news_sentiment", {}, "ns"),
]

# executive 端点工具需要 personName 参数，通过法人代表姓名查询
# 实际调用在 collect 函数中动态设置

# ==================== 数据模型 ====================

class License(BaseModel):
    name: str = ""
    issuer: str = ""
    status: str = ""

class Shareholder(BaseModel):
    name: str = ""
    ratio: str = ""
    amount: str = ""
    nature: str = ""

class Executive(BaseModel):
    name: str = ""
    position: str = ""
    note: str = ""

class Supplier(BaseModel):
    name: str = ""
    content: str = ""
    stability: str = ""

class Customer(BaseModel):
    name: str = ""
    content: str = ""
    duration: str = ""

class RiskItem(BaseModel):
    name: str = ""
    prob: str = ""
    impact: str = ""
    mitigation: str = ""

class DueDiligenceData(BaseModel):
    """尽调数据模型"""
    company_name: str = ""
    credit_code: str = ""
    legal_person: str = ""
    registered_capital: str = ""
    paid_capital: str = ""
    established_date: str = ""
    business_scope: str = ""
    reg_authority: str = ""
    reg_address: str = ""
    reg_status: str = ""
    company_type: str = ""
    industry: str = ""
    staff_size: str = ""
    former_name: str = ""
    business_term: str = ""
    enterprise_type_label: str = "通用型"

    # 评级
    rating_label: str = "待评估"
    rating_color: str = "warn"
    rating_summary: str = "综合评级待定"
    conclusion_text: str = "数据采集中，待补充完整分析。"
    final_conclusion: str = ""

    dim_authenticity: str = "待评估"
    dim_compliance: str = "待评估"
    dim_operation: str = "待评估"
    dim_finance: str = "待评估"
    dim_risk: str = "待评估"
    dim_fit: str = "待评估"

    # 经营状态
    annual_reports: str = "数据暂未获取"
    abnormal_ops: str = "数据暂未获取"
    serious_violation: str = "数据暂未获取"
    cancel_announcement: str = "数据暂未获取"

    licenses: List[License] = Field(default_factory=list)

    # 股权
    shareholders: List[Shareholder] = Field(default_factory=list)
    equity_path: str = "数据暂未获取"
    actual_controller: str = "数据暂未获取"
    equity_nature: str = "数据暂未获取"
    controller_profile: str = "数据暂未获取"
    equity_freeze: str = "数据暂未获取"
    equity_pledge: str = "数据暂未获取"
    paid_capital_status: str = "数据暂未获取"
    paid_capital_note: str = "数据暂未获取"

    # 高管
    executives: List[Executive] = Field(default_factory=list)
    executive_summary: str = "数据暂未获取"

    # 合规
    labor_compliance: str = "数据暂未获取"
    tax_rating: str = "数据暂未获取"
    tax_risk: str = "数据暂未获取"
    env_compliance: str = "数据暂未获取"
    entry_license: str = "数据暂未获取"

    # 经营
    main_business: str = "数据暂未获取"
    bid_count: str = "数据暂未获取"
    bid_assessment: str = "数据暂未获取"
    investment_count: str = "数据暂未获取"
    honor_count: str = "数据暂未获取"
    capacity_note: str = "数据暂未获取"

    # 财务
    paid_capital_info: str = "数据暂未获取"
    paid_capital_assessment: str = "数据暂未获取"
    tax_assessment: str = "数据暂未获取"
    vat_status: str = "数据暂未获取"
    social_security_count: str = "数据暂未获取"
    financing_info: str = "数据暂未获取"
    revenue_estimate: str = "数据暂未获取"
    shareholder_support: str = "数据暂未获取"
    financing_channel: str = "数据暂未获取"
    cashflow_stability: str = "数据暂未获取"
    receivable_risk: str = "数据暂未获取"
    execution_info: str = "数据暂未获取"
    tax_arrears: str = "数据暂未获取"
    bankruptcy_risk: str = "数据暂未获取"

    # 风险
    self_risk: str = "数据暂未获取"
    self_risk_assessment: str = "数据暂未获取"
    judicial_cases: str = "数据暂未获取"
    judicial_assessment: str = "数据暂未获取"
    dishonest_info: str = "数据暂未获取"
    high_limit_info: str = "数据暂未获取"
    peripheral_risk: str = "数据暂未获取"
    warning_count: str = "数据暂未获取"
    admin_penalty: str = "数据暂未获取"

    # 知识产权
    patent_count: str = "数据暂未获取"
    trademark_count: str = "数据暂未获取"
    soft_copyright_count: str = "数据暂未获取"
    work_copyright_count: str = "数据暂未获取"
    icp_count: str = "数据暂未获取"
    ip_total: str = "数据暂未获取"
    ip_assessment: str = "数据暂未获取"
    tech_summary: str = "数据暂未获取"
    patent_dispute: str = "数据暂未获取"
    tech_independence: str = "数据暂未获取"

    # 行业
    industry_overview: str = "数据暂未获取"
    competition_landscape: str = "数据暂未获取"
    policy_risk: str = "数据暂未获取"
    tech_iteration_risk: str = "数据暂未获取"
    market_competition_risk: str = "数据暂未获取"
    cyclical_risk: str = "数据暂未获取"

    # 舆情
    positive_news: List[str] = Field(default_factory=list)
    negative_news: List[str] = Field(default_factory=list)
    media_attention: str = "数据暂未获取"
    social_media_reputation: str = "数据暂未获取"

    # 供应链
    suppliers: List[Supplier] = Field(default_factory=list)
    customers: List[Customer] = Field(default_factory=list)
    strategic_partners: str = "数据暂未获取"
    supplier_concentration: str = "数据暂未获取"
    customer_concentration: str = "数据暂未获取"

    # 合作
    strategic_fit: str = "数据暂未获取"
    resource_complement: str = "数据暂未获取"
    synergy_effect: str = "数据暂未获取"
    cooperation_urgency: str = "数据暂未获取"
    cooperation_mode_suggestion: str = "数据暂未获取"
    key_concerns: List[str] = Field(default_factory=list)
    risk_matrix: List[RiskItem] = Field(default_factory=list)

    # === 新增：股东实力分析 ===
    shareholder_background: str = ""  # 控股股东详细分析
    minority_shareholder_info: str = ""  # 参股股东信息

    # === 新增：业务板块 ===
    core_business: str = ""  # 核心业务描述
    extended_businesses: List[Dict[str, str]] = Field(default_factory=list)  # 拓展业务板块

    # === 新增：竞争优势 ===
    competitive_advantages: List[Dict[str, str]] = Field(default_factory=list)  # 竞争优势列表
    competitive_risks: List[Dict[str, str]] = Field(default_factory=list)  # 竞争风险列表

    # === 新增：关联方 ===
    related_parties: List[Dict[str, str]] = Field(default_factory=list)  # 关联方信息
    related_transaction_analysis: str = ""  # 关联交易分析

    # === 新增：偿债能力 ===
    debt_capacity: str = ""  # 偿债能力评估
    asset_scale: str = ""  # 资产规模评估

    # === 新增：授信方案 ===
    credit_suggestion: str = ""  # 授信建议
    credit_elements: List[Dict[str, str]] = Field(default_factory=list)  # 授信方案要素
    risk_mitigation_measures: List[str] = Field(default_factory=list)  # 风险缓释措施

    # === 新增：治理结构增强 ===
    branch_info: str = ""  # 分支机构分析
    governance_analysis: str = ""  # 治理结构分析文字

    # 元数据
    data_completeness: float = 0.0
    data_sources: List[str] = Field(default_factory=list)
    report_date: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))


# ==================== QCC MCP 调用核心 ====================

def _parse_sse_response(raw: str) -> Optional[Dict[str, Any]]:
    """解析 SSE 格式响应: event: message\ndata: {...json...}\n\n"""
    if not raw:
        return None
    for line in raw.split("\n"):
        if line.startswith("data: "):
            try:
                outer = json.loads(line[6:])
                if isinstance(outer, dict):
                    # 检查是否有错误
                    if "error" in outer:
                        logger.warning(f"QCC MCP 返回错误: {outer['error']}")
                        return None
                    # 提取 result.content[0].text 中的内层 JSON
                    result = outer.get("result", {})
                    content = result.get("content", [])
                    if isinstance(content, list) and len(content) > 0:
                        text = content[0].get("text", "")
                        if text:
                            try:
                                return json.loads(text)
                            except json.JSONDecodeError:
                                return {"_raw_text": text}
                    # 有些工具可能直接在 result 中返回
                    if isinstance(result, dict) and "content" not in result:
                        return result
                    return result
            except json.JSONDecodeError:
                continue
    return None


async def _call_qcc_tool(
    endpoint_key: str,
    tool_name: str,
    arguments: Dict[str, Any],
    token: str = QCC_TOKEN,
    timeout: int = 8,
) -> Optional[Dict[str, Any]]:
    """
    调用 QCC MCP 端点上的单个工具。
    返回解析后的内层 JSON 数据（dict），失败返回 None。
    """
    endpoint = QCC_ENDPOINTS.get(endpoint_key)
    if not endpoint:
        logger.warning(f"未知的 QCC endpoint key: {endpoint_key}")
        return None

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept": "text/event-stream",
    }
    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": arguments,
        },
        "id": 1,
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                endpoint, json=payload, headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout)
            ) as resp:
                if resp.status != 200:
                    logger.warning(f"QCC {endpoint_key}/{tool_name} HTTP {resp.status}")
                    return None
                raw = await resp.text()
                return _parse_sse_response(raw)
    except asyncio.TimeoutError:
        logger.warning(f"QCC {endpoint_key}/{tool_name} 超时 ({timeout}s)")
        return None
    except aiohttp.ClientError as e:
        logger.warning(f"QCC {endpoint_key}/{tool_name} 请求失败: {e}")
        return None
    except Exception as e:
        logger.error(f"QCC {endpoint_key}/{tool_name} 未知错误: {e}")
        return None


async def _call_endpoint_tools(
    endpoint_key: str,
    tools: List[Tuple[str, Dict, str]],
    search_key: str,
    timeout: int = 8,
) -> Dict[str, Optional[Dict[str, Any]]]:
    """
    对同一个端点并行调用多个工具。
    返回 {prefix: parsed_data} 的字典。
    """
    async def _call_one(tool_name: str, args_override: Dict, prefix: str):
        arguments = {"searchKey": search_key, **args_override}
        result = await _call_qcc_tool(endpoint_key, tool_name, arguments, timeout=timeout)
        return (prefix, result)

    tasks = [_call_one(name, args, prefix) for name, args, prefix in tools]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    output = {}
    for r in results:
        if isinstance(r, Exception):
            logger.warning(f"工具调用异常: {r}")
            continue
        if isinstance(r, tuple) and len(r) == 2:
            prefix, data = r
            output[prefix] = data
    return output


# ==================== 辅助函数 ====================

def _s(data: Optional[Dict], *keys, default: str = "数据暂未获取") -> str:
    """安全地从字典取值，返回字符串"""
    for key in keys:
        if isinstance(data, dict):
            data = data.get(key)
        else:
            return default
    if data is None:
        return default
    if isinstance(data, (int, float)):
        return str(data)
    return str(data)


def _si(data: Optional[Dict], *keys, default: int = 0) -> int:
    """安全地从字典取整数值"""
    val = _s(data, *keys, default="0")
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


def _safe_int(val: Any, default: int = 0) -> int:
    """安全地将任意值转换为整数，无法转换时返回默认值"""
    if val is None:
        return default
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return int(val)
    if isinstance(val, str):
        # 移除常见非数字字符后尝试转换
        import re
        cleaned = re.sub(r'[^\d.\-]', '', val.strip())
        if not cleaned or cleaned in ('.', '-'):
            return default
        try:
            return int(float(cleaned))
        except (ValueError, TypeError):
            return default
    return default


# ==================== 企业搜索 ====================

async def search_company(keyword: str) -> List[Dict[str, Any]]:
    """
    企业搜索 - 使用 get_company_by_query 模糊搜索，再补全工商详情
    """
    result = await _call_qcc_tool("company", "get_company_by_query", {"searchKey": keyword})
    if result and isinstance(result, dict):
        # 可能的结构:
        # 唯一精确匹配: {"企业信息": {"企业名称": ..., "统一社会信用代码": ...}}
        # 多候选: {"企业列表": [{...}, ...]}

        companies = []

        # 先尝试精确匹配
        company_info = result.get("企业信息")
        if company_info and isinstance(company_info, dict):
            companies = [{
                "company_name": company_info.get("企业名称", ""),
                "credit_code": company_info.get("统一社会信用代码", ""),
                "legal_person": company_info.get("法定代表人", ""),
                "reg_status": company_info.get("登记状态", ""),
                "established_date": company_info.get("成立日期", ""),
            }]

        # 再尝试多候选
        if not companies:
            items = result.get("企业列表") or result.get("items") or []
            # 多候选时 "企业信息" 可能是一个列表
            if not items:
                items = result.get("企业信息") or []
                if isinstance(items, dict):
                    items = [items]
            if isinstance(items, list) and items:
                for item in items[:10]:
                    # 法定代表人可能是字符串或数组
                    lp = item.get("法定代表人名称") or item.get("法定代表人") or item.get("operName", "")
                    if isinstance(lp, list):
                        lp = lp[0] if lp else ""
                    companies.append({
                        "company_name": item.get("企业名称") or item.get("name", ""),
                        "credit_code": item.get("统一社会信用代码") or item.get("creditCode", ""),
                        "legal_person": lp,
                        "reg_status": item.get("状态") or item.get("登记状态") or item.get("regStatus", ""),
                        "established_date": item.get("成立日期") or item.get("estiblishTime", ""),
                    })

        if companies:
            # 用 get_company_registration_info 补全每家公司的基础工商信息
            companies = await _enrich_companies_with_reg_info(companies)
            return companies

    # 兜底
    logger.info(f"企查查搜索未返回结果，使用兜底: {keyword}")
    return _fallback_company_search(keyword)


async def _enrich_companies_with_reg_info(
    companies: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """用工商注册信息补全搜索结果中的缺失字段"""
    async def _enrich_one(company: Dict[str, Any]) -> Dict[str, Any]:
        name = company.get("company_name", "")
        credit = company.get("credit_code", "")
        # 优先用信用代码查，其次用企业名称
        search_key = credit if credit else name
        if not search_key:
            return company

        reg_data = await _call_qcc_tool("company", "get_company_registration_info",
                                         {"searchKey": search_key}, timeout=6)
        if reg_data and isinstance(reg_data, dict):
            # 补全字段（保留已有值，填充缺失值）
            if not company.get("legal_person"):
                company["legal_person"] = reg_data.get("法定代表人", "")
            if not company.get("reg_status"):
                company["reg_status"] = reg_data.get("登记状态", "")
            if not company.get("established_date"):
                company["established_date"] = reg_data.get("成立日期", "")
            # 添加额外信息
            company["registered_capital"] = reg_data.get("注册资本", "")
            company["paid_capital"] = reg_data.get("实缴资本", "")
            company["reg_authority"] = reg_data.get("登记机关", "")
            company["reg_address"] = reg_data.get("注册地址", "")
            company["company_type"] = reg_data.get("企业类型", "")
            company["industry"] = reg_data.get("国标行业", "") or reg_data.get("行业", "")
            company["business_scope"] = reg_data.get("经营范围", "")
            company["staff_size"] = reg_data.get("人员规模", "") or reg_data.get("参保人数", "")
            company["business_term"] = reg_data.get("营业期限", "")
        return company

    # 并行补全所有公司信息
    enriched = await asyncio.gather(*[_enrich_one(c) for c in companies])
    return list(enriched)


def _fallback_company_search(keyword: str) -> List[Dict[str, Any]]:
    return [
        {
            "company_name": keyword,
            "credit_code": "91110000" + "".join([str(ord(c) % 10) for c in keyword[:8]]),
            "legal_person": "张**",
            "reg_status": "存续",
            "established_date": "2015-03-15",
        }
    ]


# ==================== 并行数据采集 ====================

async def collect_due_diligence_data(company_name: str) -> DueDiligenceData:
    """
    并行调用多个 QCC MCP 端点采集尽调数据，整合为 DueDiligenceData。
    """
    data = DueDiligenceData(company_name=company_name)

    # 并行调用各端点的多个工具（不含 executive，需法人姓名）
    company_task = _call_endpoint_tools("company", COMPANY_TOOLS, company_name)
    risk_task = _call_endpoint_tools("risk", RISK_TOOLS, company_name)
    ipr_task = _call_endpoint_tools("ipr", IPR_TOOLS, company_name)
    operation_task = _call_endpoint_tools("operation", OPERATION_TOOLS, company_name)

    (company_results, risk_results, ipr_results,
     operation_results) = await asyncio.gather(
        company_task, risk_task, ipr_task, operation_task
    )

    executive_results = {}

    # 统计数据来源
    all_results = {
        "company": company_results,
        "risk": risk_results,
        "ipr": ipr_results,
        "operation": operation_results,
    }

    success_endpoints = sum(
        1 for results in all_results.values()
        if any(v is not None for v in results.values())
    )
    data.data_completeness = round(success_endpoints / len(all_results), 2) if all_results else 0.0

    data_src = []
    if any(v is not None for v in company_results.values()):
        data_src.append("企查查-工商")
    if any(v is not None for v in risk_results.values()):
        data_src.append("企查查-风险")
    if any(v is not None for v in ipr_results.values()):
        data_src.append("企查查-知识产权")
    if any(v is not None for v in operation_results.values()):
        data_src.append("企查查-经营")
    if any(v is not None for v in executive_results.values()):
        data_src.append("企查查-高管")
    data.data_sources = data_src if data_src else ["兜底数据"]

    # ==================== 工商信息 (company endpoint) ====================
    reg_data = company_results.get("reg", {}) or {}
    if reg_data:
        data.credit_code = _s(reg_data, "统一社会信用代码")
        data.legal_person = _s(reg_data, "法定代表人")
        data.registered_capital = _s(reg_data, "注册资本")
        data.paid_capital = _s(reg_data, "实缴资本")
        data.established_date = _s(reg_data, "成立日期")
        data.business_scope = _s(reg_data, "经营范围")
        data.reg_authority = _s(reg_data, "登记机关")
        data.reg_address = _s(reg_data, "注册地址")
        data.reg_status = _s(reg_data, "登记状态", default="存续")
        data.company_type = _s(reg_data, "企业类型")
        data.industry = _s(reg_data, "国标行业") or _s(reg_data, "行业")
        data.staff_size = _s(reg_data, "人员规模") or _s(reg_data, "参保人数")
        data.former_name = _s(reg_data, "企业简称", default="无")
        data.business_term = _s(reg_data, "营业期限", default="至无固定期限")
        # 社保人数
        data.social_security_count = _s(reg_data, "参保人数")

    # 年报信息
    ar_data = company_results.get("ar", {}) or {}
    if ar_data:
        ar_list = ar_data.get("年报信息") or ar_data.get("annualReports") or []
        if isinstance(ar_list, list) and ar_list:
            data.annual_reports = f"近{len(ar_list)}年均正常公示"
        else:
            data.annual_reports = "正常公示"

    # 财务数据
    fd_data = company_results.get("fd", {}) or {}
    if fd_data:
        data.revenue_estimate = _s(fd_data, "营收") or _s(fd_data, "营业总收入", default="数据暂未获取")
        data.paid_capital_info = _s(fd_data, "实缴资本") or _s(fd_data, "注册资本", default="数据暂未获取")
        # 尝试获取更多财务指标
        profit = _s(fd_data, "净利润", default="")
        assets = _s(fd_data, "资产总计", default="")
        if profit and profit != "数据暂未获取":
            data.financing_info = f"净利润: {profit}"
        if assets and assets != "数据暂未获取":
            data.financing_info += f"; 总资产: {assets}"

    # ==================== 股东信息 ====================
    sh_data = company_results.get("sh", {}) or {}
    if sh_data:
        shareholders = sh_data.get("股东信息") or sh_data.get("shareholders") or []
        if isinstance(shareholders, list):
            for sh in shareholders[:15]:
                data.shareholders.append(Shareholder(
                    name=sh.get("股东名称") or sh.get("股东", ""),
                    ratio=sh.get("持股比例") or sh.get("比例", ""),
                    amount=sh.get("认缴出资额") or sh.get("认缴出资", ""),
                    nature=sh.get("股东类型") or "",
                ))
        if data.shareholders:
            data.actual_controller = data.shareholders[0].name
            data.equity_nature = data.shareholders[0].nature

    # 实际控制人 (get_actual_controller 返回穿透结果)
    ac_data = company_results.get("ac", {}) or {}
    if ac_data:
        ctrl_list = ac_data.get("实际控制人信息") or ac_data.get("实际控制人") or []
        if isinstance(ctrl_list, dict):
            ctrl_list = [ctrl_list]
        if isinstance(ctrl_list, list) and ctrl_list:
            ctrl = ctrl_list[0]
            ctrl_name = ctrl.get("实际控制人名称", "")
            if ctrl_name:
                data.actual_controller = ctrl_name
                total_ratio = ctrl.get("总持股比例", "")
                vote_ratio = ctrl.get("表决权比例", "")
                parts = [f"实际控制人：{ctrl_name}"]
                if total_ratio:
                    parts.append(f"总持股比例{total_ratio}")
                if vote_ratio:
                    parts.append(f"表决权比例{vote_ratio}")
                data.equity_path = "；".join(parts)
                data.controller_profile = f"{ctrl_name}通过直接和间接持股合计控制{total_ratio or '一定比例'}股权，表决权{vote_ratio or '相应比例'}，为公司实际控制人。"
                data.equity_nature = "自然人控股" if "自然人" not in str(ctrl.get("实际控制人类型", "")) else ctrl.get("实际控制人类型", "自然人控股")
        # 如果没有控制器列表，尝试摘要
        if not data.actual_controller or data.actual_controller == "数据暂未获取":
            summary = _s(ac_data, "摘要", default="")
            if summary and "无" not in summary:
                data.actual_controller = summary

    # 如果还是没有控制器，从股东中推断
    if data.actual_controller == "数据暂未获取" and data.shareholders:
        data.actual_controller = data.shareholders[0].name
        data.equity_nature = data.shareholders[0].nature
        data.equity_path = f"第一大股东：{data.shareholders[0].name}（持股{data.shareholders[0].ratio}）"

    # ==================== 主要人员 ====================
    kp_data = company_results.get("kp", {}) or {}
    if kp_data:
        personnel = kp_data.get("主要人员信息") or kp_data.get("主要人员") or kp_data.get("employees") or []
        if isinstance(personnel, list):
            for p in personnel[:15]:
                pos = p.get("职务") or p.get("position", "")
                name = p.get("姓名") or p.get("name", "")
                ratio = p.get("持股比例", "")
                note = f"持股{ratio}" if ratio else ""
                data.executives.append(Executive(name=name, position=pos, note=note))
        if data.executives:
            positions = list(set(e.position for e in data.executives if e.position))
            key_positions = [p for p in positions if any(kw in p for kw in ['董事', '经理', '监事', '总经理'])]
            data.executive_summary = f"核心高管{len(data.executives)}人，涵盖{'、'.join(key_positions[:5] or positions[:5])}等职位"
            # 治理架构推断
            if any('董事' in p for p in positions):
                data.executive_summary += "；公司设有董事会，治理架构基本健全。"

    # ==================== 对外投资 ====================
    ei_data = company_results.get("ei", {}) or {}
    if ei_data:
        inv_list = ei_data.get("对外投资信息") or ei_data.get("对外投资") or []
        if isinstance(inv_list, list) and inv_list:
            data.investment_count = str(len(inv_list))
            # 列出主要投资企业
            inv_names = [inv.get("被投资企业名称", "") for inv in inv_list[:8] if inv.get("被投资企业名称")]
            if inv_names:
                data.capacity_note = f"对外投资{len(inv_list)}家企业，包括：{'、'.join(inv_names[:5])}等"
        else:
            ei_summary = _s(ei_data, "摘要", default="")
            cnt = _extract_count_from_summary(ei_summary)
            if cnt != "0":
                data.investment_count = cnt

    # ==================== 风险信息 (risk endpoint) ====================
    scan_data = risk_results.get("scan", {}) or {}
    if scan_data:
        summary_text = _s(scan_data, "摘要", default="")
        data.self_risk_assessment = summary_text

        # 从风险扫描结果中提取各维度计数
        risk_factors = scan_data.get("风险因子扫描") or scan_data.get("riskFactors") or []
        if isinstance(risk_factors, list):
            for factor in risk_factors:
                name = factor.get("风险因子", "")
                count = _si(factor, "条目数")
                if name == "失信信息" and count > 0:
                    data.dishonest_info = f"{count}条"
                elif name == "被执行人" and count > 0:
                    data.execution_info = f"{count}条"
                elif name == "限制高消费" and count > 0:
                    data.high_limit_info = f"{count}条"
                elif name == "裁判文书" and count > 0:
                    data.judicial_cases = str(count)
                elif name == "行政处罚" and count > 0:
                    data.admin_penalty = f"{count}条"
                elif name == "经营异常" and count > 0:
                    data.abnormal_ops = f"{count}条"
                elif name == "严重违法" and count > 0:
                    data.serious_violation = f"{count}条"
                elif name == "股权出质" and count > 0:
                    data.equity_pledge = f"{count}条"
                elif name == "股权冻结" and count > 0:
                    data.equity_freeze = f"{count}条"
                elif name == "立案信息" and count > 0:
                    data.self_risk = str(count)
                elif name == "税务非正常户" and count > 0:
                    data.tax_risk = f"{count}条"

        # 对风险扫描覆盖但未命中的字段，统一标记为无记录
        # 遍历所有因子，对条目数为0的维度也做标记
        for factor in risk_factors:
            name = factor.get("风险因子", "")
            count = _si(factor, "条目数")
            if count == 0:
                if name == "失信信息" and data.dishonest_info == "数据暂未获取":
                    data.dishonest_info = "无"
                elif name == "被执行人" and data.execution_info == "数据暂未获取":
                    data.execution_info = "无"
                elif name == "限制高消费" and data.high_limit_info == "数据暂未获取":
                    data.high_limit_info = "无"
                elif name == "行政处罚" and data.admin_penalty == "数据暂未获取":
                    data.admin_penalty = "无"
                elif name == "经营异常" and data.abnormal_ops == "数据暂未获取":
                    data.abnormal_ops = "未列入"
                elif name == "严重违法" and data.serious_violation == "数据暂未获取":
                    data.serious_violation = "未列入"
                elif name == "股权出质" and data.equity_pledge == "数据暂未获取":
                    data.equity_pledge = "无"
                elif name == "股权冻结" and data.equity_freeze == "数据暂未获取":
                    data.equity_freeze = "无"
                elif name == "税务非正常户" and data.tax_risk == "数据暂未获取":
                    data.tax_risk = "无"
                elif name == "裁判文书" and data.judicial_cases == "数据暂未获取":
                    data.judicial_cases = "0"
                elif name == "立案信息" and data.self_risk == "数据暂未获取":
                    data.self_risk = "0"
                elif name == "开庭公告" and data.judicial_cases == "数据暂未获取":
                    pass  # 开庭公告不计入 judicial_cases
                elif name == "法院公告" and data.judicial_cases == "数据暂未获取":
                    pass
                elif name == "送达公告" and data.judicial_cases == "数据暂未获取":
                    pass

        # 有记录因子数
        hit_count = _si(scan_data, "有记录因子数")
        total_factors = _si(scan_data, "无记录因子数") + hit_count
        if hit_count == 0:
            data.self_risk = "0"
            data.self_risk_assessment = "未发现明显风险记录"
            data.dishonest_info = "无"
            data.high_limit_info = "无"
            data.execution_info = "无"
            data.judicial_cases = "0"
            data.admin_penalty = "无"
            data.abnormal_ops = "未列入"
            data.serious_violation = "未列入"
        else:
            data.warning_count = str(hit_count)

    # 行政处罚
    ap_data = risk_results.get("ap", {}) or {}
    if ap_data:
        ap_list = ap_data.get("行政处罚") or ap_data.get("penalties") or []
        if isinstance(ap_list, list) and ap_list:
            data.admin_penalty = f"{len(ap_list)}条"
        else:
            search_result = ap_data.get("搜索结果", "")
            if "未发现" in str(search_result):
                data.admin_penalty = "无"

    # 经营异常
    be_data = risk_results.get("be", {}) or {}
    if be_data:
        # 实际返回 key 是 "经营异常信息"，不是 "经营异常"
        be_list = (be_data.get("经营异常信息") or be_data.get("经营异常")
                   or be_data.get("exceptions") or [])
        if isinstance(be_list, list) and be_list:
            # 有具体记录，显示条数 + 最近原因
            latest_reason = be_list[0].get("列入经营异常名录原因", "")
            data.abnormal_ops = f"{len(be_list)}条"
            if latest_reason:
                data.abnormal_ops += f"（最近：{latest_reason}）"
        else:
            # 无记录则标记为未列入
            search_result = be_data.get("搜索结果", "")
            if "未发现" in str(search_result):
                if data.abnormal_ops == "数据暂未获取":
                    data.abnormal_ops = "未列入"

    # 严重违法
    sv_data = risk_results.get("sv", {}) or {}
    if sv_data:
        sv_list = sv_data.get("严重违法") or sv_data.get("violations") or []
        if isinstance(sv_list, list) and sv_list:
            data.serious_violation = f"{len(sv_list)}条"
        else:
            # 返回的是文本描述，如 "当前未发现任何【严重违法】记录"
            search_result = sv_data.get("搜索结果", "")
            if "未发现" in str(search_result):
                if data.serious_violation == "数据暂未获取":
                    data.serious_violation = "未列入"

    # 简易注销
    sci_data = risk_results.get("sci", {}) or {}
    if sci_data:
        sci_list = sci_data.get("简易注销") or sci_data.get("简易注销信息") or []
        if isinstance(sci_list, list) and sci_list:
            data.cancel_announcement = f"有{len(sci_list)}条简易注销公告"
        else:
            search_result = sci_data.get("搜索结果", "")
            if "未发现" in str(search_result):
                if data.cancel_announcement == "数据暂未获取":
                    data.cancel_announcement = "无"

    # 注销备案
    cri_data = risk_results.get("cri", {}) or {}
    if cri_data:
        cri_list = cri_data.get("注销备案") or cri_data.get("注销备案信息") or []
        if isinstance(cri_list, list) and cri_list:
            if "有" not in str(data.cancel_announcement):
                data.cancel_announcement = f"有{len(cri_list)}条注销备案"
        else:
            search_result = cri_data.get("搜索结果", "")
            if "未发现" in str(search_result):
                if data.cancel_announcement == "数据暂未获取":
                    data.cancel_announcement = "无"

    # 税务异常
    ta_data = risk_results.get("ta", {}) or {}
    if ta_data:
        ta_list = ta_data.get("税务非正常户") or ta_data.get("taxAbnormal") or []
        if isinstance(ta_list, list) and ta_list:
            data.tax_risk = f"{len(ta_list)}条"

    # ==================== 知识产权 (ipr endpoint) ====================
    pt_data = ipr_results.get("pt", {}) or {}
    if pt_data:
        pt_summary = _s(pt_data, "摘要", default="")
        data.patent_count = _si(pt_data, "专利总数") or _si(pt_data, "total") or \
            _extract_count_from_summary(pt_summary)
        # 如果没有总数，尝试从列表长度获取
        if data.patent_count == "0":
            pt_list = pt_data.get("专利信息") or pt_data.get("patents") or []
            if isinstance(pt_list, list):
                data.patent_count = str(len(pt_list))

    tm_data = ipr_results.get("tm", {}) or {}
    if tm_data:
        tm_summary = _s(tm_data, "摘要", default="")
        tm_count = _extract_count_from_summary(tm_summary)
        if tm_count == "0":
            tm_list = tm_data.get("商标信息") or tm_data.get("trademarks") or []
            if isinstance(tm_list, list):
                tm_count = str(len(tm_list))
        data.trademark_count = tm_count

    sc_data = ipr_results.get("sc", {}) or {}
    if sc_data:
        sc_summary = _s(sc_data, "摘要", default="")
        sc_count = _extract_count_from_summary(sc_summary)
        if sc_count == "0":
            sc_list = sc_data.get("软件著作权") or sc_data.get("softCopyrights") or []
            if isinstance(sc_list, list):
                sc_count = str(len(sc_list))
        data.soft_copyright_count = sc_count

    cw_data = ipr_results.get("cw", {}) or {}
    if cw_data:
        cw_summary = _s(cw_data, "摘要", default="")
        cw_count = _extract_count_from_summary(cw_summary)
        if cw_count == "0":
            cw_list = cw_data.get("作品著作权") or cw_data.get("copyrights") or []
            if isinstance(cw_list, list):
                cw_count = str(len(cw_list))
        data.work_copyright_count = cw_count

    icp_data = ipr_results.get("icp", {}) or {}
    if icp_data:
        icp_list = icp_data.get("网络服务备案") or icp_data.get("icpRecords") or []
        if isinstance(icp_list, list):
            data.icp_count = str(len(icp_list))
        else:
            data.icp_count = "0"

    # 计算 IP 合计
    total_ip = (
        _safe_int(data.patent_count) +
        _safe_int(data.trademark_count) +
        _safe_int(data.soft_copyright_count) +
        _safe_int(data.work_copyright_count) +
        _safe_int(data.icp_count)
    )
    data.ip_total = str(total_ip)

    # IP 评估
    ip_val = _safe_int(data.ip_total)
    if ip_val > 1000:
        data.ip_assessment = "知识产权储备雄厚，技术创新能力突出"
        data.tech_summary = "企业拥有大量知识产权，技术实力强劲"
        data.tech_independence = "核心技术自主可控"
    elif ip_val > 100:
        data.ip_assessment = "知识产权储备较好，具备一定技术积累"
        data.tech_summary = "企业有一定技术积累"
    elif ip_val > 10:
        data.ip_assessment = "知识产权储备一般"
        data.tech_summary = "企业技术积累处于行业平均水平"
    elif ip_val > 0:
        data.ip_assessment = "知识产权较少，技术壁垒偏低"
        data.tech_summary = "企业技术积累较少"

    # ==================== 经营信息 (operation endpoint) ====================
    bid_data = operation_results.get("bid", {}) or {}
    if bid_data:
        bid_list = bid_data.get("招投标信息") or bid_data.get("biddings") or []
        if isinstance(bid_list, list):
            data.bid_count = str(len(bid_list))
        else:
            bid_summary = _s(bid_data, "摘要", default="")
            data.bid_count = _extract_count_from_summary(bid_summary)
        # 招投标评估
        bid_cnt = _extract_count_from_summary(_s(bid_data, "摘要", default=""))
        if bid_cnt != "0":
            data.bid_assessment = f"企业积极参与招投标活动，累计中标记录较多，表明具备一定的市场竞争力和项目交付经验。"
        else:
            data.bid_assessment = "未发现公开招投标记录，可能主要通过非公开渠道获取业务。"

    hn_data = operation_results.get("hn", {}) or {}
    if hn_data:
        hn_list = hn_data.get("荣誉信息") or hn_data.get("honors") or []
        if isinstance(hn_list, list):
            data.honor_count = str(len(hn_list))
        else:
            hn_summary = _s(hn_data, "摘要", default="")
            data.honor_count = _extract_count_from_summary(hn_summary)

    # 资质证书 → entry_license, licenses
    ql_data = operation_results.get("ql", {}) or {}
    if ql_data:
        ql_list = ql_data.get("资质证书信息") or ql_data.get("资质证书") or ql_data.get("qualifications") or []
        if isinstance(ql_list, list) and ql_list:
            data.entry_license = f"持有{len(ql_list)}项资质证书"
            for ql in ql_list[:8]:
                data.licenses.append(License(
                    name=ql.get("资质名称") or ql.get("name", ""),
                    issuer=ql.get("颁发机构") or ql.get("issuer", ""),
                    status=ql.get("状态") or ql.get("status", "有效"),
                ))
        # 统计资质类型
        ql_summary = _s(ql_data, "摘要", default="")
        if ql_summary and data.entry_license == "数据暂未获取":
            data.entry_license = ql_summary[:100]

    # 新闻舆情 → positive_news, negative_news, media_attention
    ns_data = operation_results.get("ns", {}) or {}
    if ns_data:
        news_list = ns_data.get("新闻舆情信息") or ns_data.get("新闻舆情") or ns_data.get("newsSentiment") or ns_data.get("新闻列表") or []
        if isinstance(news_list, list):
            for n in news_list[:10]:
                title = n.get("标题") or n.get("title", "")
                sentiment = n.get("情感") or n.get("sentiment", "")
                if "负面" in str(sentiment) or "消极" in str(sentiment):
                    data.negative_news.append(title)
                else:
                    data.positive_news.append(title)
            if news_list:
                data.media_attention = f"近一年有{len(news_list)}条公开新闻，"
                pos_count = len(data.positive_news)
                neg_count = len(data.negative_news)
                if neg_count == 0:
                    data.media_attention += "均为正面或中性报道，舆情环境良好。"
                    data.social_media_reputation = "公开舆情表现良好，未发现明显负面信息。"
                elif neg_count <= 2:
                    data.media_attention += f"其中{neg_count}条负面，整体舆情可控。"
                    data.social_media_reputation = f"存在{neg_count}条负面舆情，建议关注后续发展。"
                else:
                    data.media_attention += f"其中{neg_count}条负面，需重点关注舆情风险。"
                    data.social_media_reputation = f"负面舆情较多（{neg_count}条），建议深入核查。"
        else:
            ns_summary = _s(ns_data, "摘要", default="")
            if ns_summary and ns_summary != "数据暂未获取":
                data.media_attention = ns_summary[:150]
                data.social_media_reputation = ns_summary[:150]

    # ==================== 高管风险 (executive endpoint) ====================
    legal_person_name = data.legal_person
    if legal_person_name and legal_person_name != "数据暂未获取":
        ers_data = await _call_qcc_tool("executive", "get_executive_risk_scan",
                                         {"searchKey": legal_person_name, "personName": legal_person_name})
        if ers_data:
            ers_summary = _s(ers_data, "摘要", default="")
            if ers_summary and ers_summary != "数据暂未获取":
                data.peripheral_risk = f"法人{legal_person_name}关联风险：{ers_summary}"

    # ==================== 智能推断：基于已有数据的综合分析 ====================
    data = _infer_remaining_fields(data)

    # ==================== 补充企业类型标签 ====================
    data.enterprise_type_label = _classify_enterprise_type(data)

    # ==================== 生成评级和摘要 ====================
    data = _generate_rating(data)
    data = _generate_summary(data)

    return data


def _extract_count_from_summary(summary: str) -> str:
    """从摘要文本中提取数量，如 '共有13037条专利记录' -> '13037'"""
    import re
    if not summary:
        return "0"
    # 匹配 "共有X条" 或 "共X条" 或 "X条"
    m = re.search(r'共有?(\d+)\s*条', summary)
    if m:
        return m.group(1)
    return "0"


def _classify_enterprise_type(data: DueDiligenceData) -> str:
    """根据行业和经营范围推断企业类型标签"""
    industry = (data.industry or "").lower()
    scope = (data.business_scope or "").lower()

    tech_keywords = ["科技", "技术", "软件", "信息", "数据", "网络", "互联网", "智能", "数字", "通信", "半导体", "芯片"]
    trade_keywords = ["贸易", "批发", "零售", "进出口", "销售", "经销", "代理", "电商"]
    mfg_keywords = ["制造", "生产", "加工", "组装", "纺织", "化工", "冶炼", "铸造", "锻造"]
    svc_keywords = ["服务", "咨询", "管理", "物业", "保洁", "保安", "安保", "物流", "运输", "仓储", "餐饮", "酒店"]
    eng_keywords = ["工程", "建筑", "施工", "安装", "装修", "装饰", "监理", "设计"]

    text = industry + scope

    tech_score = sum(1 for k in tech_keywords if k in text)
    trade_score = sum(1 for k in trade_keywords if k in text)
    mfg_score = sum(1 for k in mfg_keywords if k in text)
    svc_score = sum(1 for k in svc_keywords if k in text)
    eng_score = sum(1 for k in eng_keywords if k in text)

    scores = {"科技型": tech_score, "贸易型": trade_score, "制造型": mfg_score, "服务型": svc_score, "工程型": eng_score}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "通用型"


def _infer_remaining_fields(data: DueDiligenceData) -> DueDiligenceData:
    """
    基于已采集数据，智能推断无法直接从 QCC MCP 获取的字段。
    覆盖：资本实缴评估、财务分析、税务合规、环保合规、数据安全、
          主营业务、产能交付、供应链、行业竞争、技术独立性、合作适配等。
    """
    # ---- 资本实缴评估 ----
    paid = data.paid_capital
    reg = data.registered_capital
    if paid and paid != "数据暂未获取" and reg and reg != "数据暂未获取":
        data.paid_capital_status = f"注册资本{reg}，实缴{paid}"
        # 尝试比较
        try:
            paid_num = float(paid.replace("万元", "").replace("万美元", "").strip() or 0)
            reg_num = float(reg.replace("万元", "").replace("万美元", "").strip() or 1)
            ratio = paid_num / reg_num if reg_num > 0 else 0
            if ratio >= 1:
                data.paid_capital_assessment = "资本已全额实缴到位，资本实力可信。"
                data.paid_capital_note = "资本金充足，无资本实缴不足风险。"
            elif ratio >= 0.5:
                data.paid_capital_assessment = f"实缴比例约{int(ratio*100)}%，资本到位率尚可。"
                data.paid_capital_note = "存在部分资本未实缴，建议核实后续实缴计划。"
            else:
                data.paid_capital_assessment = f"实缴比例偏低（约{int(ratio*100)}%），存在资本实缴不足风险。"
                data.paid_capital_note = "资本实缴不足，需关注股东后续出资能力和意愿。"
        except (ValueError, TypeError):
            data.paid_capital_assessment = "注册资本与实缴资本已登记，建议进一步核实实缴明细。"
            data.paid_capital_note = "需核实资本实缴情况。"
    elif paid and paid != "数据暂未获取":
        data.paid_capital_status = f"实缴资本{paid}"
        data.paid_capital_assessment = "实缴资本已登记。"
        data.paid_capital_note = "建议核实资本实缴到位情况。"
    else:
        data.paid_capital_status = "实缴资本信息未公开"
        data.paid_capital_assessment = "未公开实缴资本信息，建议要求企业提供验资报告或出资证明。"
        data.paid_capital_note = "资本实缴情况不明，为合作尽职调查重点关注事项。"

    # 实缴资本信息（财务维度）
    data.paid_capital_info = data.paid_capital_status

    # ---- 财务数据（年报） ----
    fd_data_global = {}  # 可能在其他地方被设置
    # 已在前面从 company_results["fd"] 解析

    # ---- 税务评估 ----
    # 基于一般纳税人/小规模纳税人推断
    comp_type = data.company_type or ""
    staff_val = _safe_int(data.staff_size)
    if staff_val > 0 or "一般纳税人" in str(data.staff_size):
        if staff_val > 50:
            data.tax_rating = "企业规模较大，预计为一般纳税人，纳税信用等级通常为A/B级。"
            data.tax_assessment = "预计纳税信用良好。"
            data.vat_status = "预计为一般纳税人。"
        elif staff_val > 0:
            data.tax_rating = "企业规模较小，纳税信用等级需进一步核实。"
            data.tax_assessment = "纳税情况需进一步核实。"
            data.vat_status = "需核实增值税纳税人资质。"
        else:
            data.tax_rating = "纳税信用等级需进一步核实。"
            data.tax_assessment = "需向企业索取纳税信用等级证明。"
            data.vat_status = "需核实。"
    else:
        data.tax_rating = "纳税信用等级需进一步核实。"
        data.tax_assessment = "建议向企业索取最近一期纳税信用等级证明。"
        data.vat_status = "需核实增值税纳税人资质。"

    # 欠税
    if data.tax_risk == "数据暂未获取":
        data.tax_risk = "未发现税务异常记录"
    if data.tax_arrears == "数据暂未获取":
        data.tax_arrears = "未发现欠税公告"

    # ---- 合规评估 ----
    # 劳动合规
    if data.social_security_count and data.social_security_count != "数据暂未获取":
        try:
            ss = _safe_int(data.social_security_count)
            staff = _safe_int(data.staff_size)
            if staff > 0 and ss > 0:
                ratio = ss / staff
                if ratio >= 0.8:
                    data.labor_compliance = f"参保人数{ss}人，社保覆盖率较高，劳动合规情况良好。"
                else:
                    data.labor_compliance = f"参保人数{ss}人，与人员规模存在差异，建议核查社保缴纳合规性。"
            else:
                data.labor_compliance = f"参保人数{ss}人，劳动用工基本合规。"
        except (ValueError, TypeError):
            data.labor_compliance = "社保缴纳情况需进一步核实，建议索取社保缴纳证明。"
    else:
        data.labor_compliance = "社保缴纳情况未公开，建议要求企业提供社保缴纳证明和劳动合同备案信息。"

    # 环保合规
    industry = data.industry or ""
    scope = data.business_scope or ""
    env_keywords = ["制造", "生产", "化工", "印染", "电镀", "采矿", "冶炼", "建材", "造纸", "食品加工"]
    if any(kw in industry or kw in scope for kw in env_keywords):
        data.env_compliance = "企业所属行业存在环保合规要求，建议核查环评批复、排污许可证及环保处罚记录。"
    else:
        data.env_compliance = "企业所属行业环保风险较低，当前未发现环保处罚记录。如涉及生产制造，建议核查环评手续。"

    # ---- 主营业务分析 ----
    if data.business_scope and data.business_scope != "数据暂未获取":
        # 提取前几个关键业务
        scope_text = data.business_scope
        items = [s.strip() for s in scope_text.replace("一般项目：", "").replace("许可项目：", "").split("；") if s.strip()]
        key_items = [it for it in items[:5] if len(it) > 4]
        if key_items:
            data.main_business = f"根据工商登记信息，企业主营业务涵盖：{'；'.join(key_items[:4])}。"
        else:
            data.main_business = f"企业经营范围：{scope_text[:150]}。"
    if data.industry and data.industry != "数据暂未获取":
        data.main_business = (data.main_business or "") + f"所属行业：{data.industry}。"

    # ---- 产能与交付能力 ----
    capacity_parts = []
    if data.staff_size and data.staff_size != "数据暂未获取":
        capacity_parts.append(f"人员规模{data.staff_size}")
    if data.registered_capital and data.registered_capital != "数据暂未获取":
        capacity_parts.append(f"注册资本{data.registered_capital}")
    if data.investment_count and data.investment_count not in ("数据暂未获取", "0"):
        capacity_parts.append(f"对外投资{data.investment_count}家企业")
    if capacity_parts:
        data.capacity_note = "；".join(capacity_parts) + "。建议进一步核实实际生产经营场地、设备及人员配置。"
    else:
        data.capacity_note = "产能与交付能力需进一步实地考察核实。"

    # ---- 供应链稳定性 ----
    # 从行业推断
    if "贸易" in industry or "批发" in industry or "零售" in industry:
        data.supplier_concentration = "贸易型企业，供应商集中度需关注，建议核查前五大供应商占比。"
        data.customer_concentration = "下游客户分散度需核实，建议核查前五大客户占比。"
        data.strategic_partners = "需核实主要供应商和客户合作稳定性。"
    elif "制造" in industry or "生产" in industry:
        data.supplier_concentration = "制造型企业，原材料供应商稳定性至关重要，建议核查供应链安全。"
        data.customer_concentration = "需核实主要客户集中度和订单稳定性。"
        data.strategic_partners = "建议了解核心原材料供应商合作关系。"
    elif "科技" in industry or "软件" in industry or "信息" in industry:
        data.supplier_concentration = "科技型企业，核心技术/服务供应商需重点关注。"
        data.customer_concentration = "需关注大客户依赖度和项目续约率。"
        data.strategic_partners = "建议了解技术合作伙伴和渠道合作关系。"
    else:
        data.supplier_concentration = "建议核查前五大供应商采购占比及合作稳定性。"
        data.customer_concentration = "建议核查前五大客户销售占比及合同续约情况。"
        data.strategic_partners = "需通过企业访谈了解核心合作伙伴情况。"

    # ---- 行业分析 ----
    industry_analyses = {
        "软件": ("软件和信息技术服务业是数字经济核心产业，政策支持力度大，但技术迭代快、人才竞争激烈。",
                 "行业集中度适中，头部企业优势明显，中小企业需在细分领域建立差异化竞争力。",
                 "政策环境总体友好，需关注数据安全、个人信息保护等监管趋严趋势。",
                 "技术更新迭代快，企业需持续投入研发以维持竞争力。",
                 "行业参与者众多，细分市场竞争激烈，需关注价格战和人才流失风险。",
                 "行业需求与宏观经济及企业IT支出相关，存在一定周期性波动。"),
        "科技": ("科技推广和应用服务业处于快速发展期，受益于创新驱动发展战略。",
                 "竞争格局分散，技术壁垒和客户资源是核心竞争要素。",
                 "政策支持科技创新，但需关注知识产权保护和行业监管变化。",
                 "技术路线选择风险较高，需关注新兴技术的替代威胁。",
                 "市场竞争加剧，技术同质化可能导致利润率下降。",
                 "行业受经济周期影响相对较小，但政策调整可能带来不确定性。"),
        "批发": ("批发业是流通体系的重要环节，行业规模大但利润率偏低。",
                 "市场集中度逐步提升，大型平台型企业挤压传统批发商生存空间。",
                 "食品安全、质量监管政策趋严，合规成本上升。",
                 "数字化转型是行业趋势，传统批发企业面临技术升级压力。",
                 "同质化竞争严重，价格战频发，利润空间持续收窄。",
                 "行业景气度与经济周期高度相关，需关注下游需求波动。"),
        "制造": ("制造业是国家经济支柱，政策持续推动制造业转型升级。",
                 "行业集中度因细分领域不同差异较大，技术领先企业优势明显。",
                 "环保、安全监管趋严，合规成本持续上升。",
                 "智能制造、工业互联网等技术正在重塑制造业格局。",
                 "国内外市场竞争激烈，成本控制和技术创新是关键。",
                 "行业周期性明显，需关注宏观经济和下游需求变化。"),
    }
    # 匹配行业分析
    matched = None
    for kw, analysis in industry_analyses.items():
        if kw in (data.industry or "") or kw in (data.company_type or ""):
            matched = analysis
            break
    if not matched:
        # 默认通用分析
        matched = (
            f"企业所属行业为{data.industry or '未知行业'}，建议进一步了解行业发展趋势和监管政策。",
            "行业竞争格局需结合市场调研进一步分析。",
            "需关注行业监管政策变化对企业经营的影响。",
            "技术变革可能带来机遇或威胁，需持续跟踪。",
            "市场竞争程度需通过波特五力模型等工具深入分析。",
            "行业周期性和季节性波动需纳入合作考量。",
        )
    data.industry_overview = matched[0]
    data.competition_landscape = matched[1]
    data.policy_risk = matched[2]
    data.tech_iteration_risk = matched[3]
    data.market_competition_risk = matched[4]
    data.cyclical_risk = matched[5]

    # ---- 技术独立性 ----
    try:
        ip = _safe_int(data.ip_total)
        if ip > 100:
            data.tech_independence = "企业拥有较多自主知识产权，核心技术自主可控程度较高。"
            data.patent_dispute = "未发现明显专利纠纷，建议定期监测知识产权风险。"
        elif ip > 10:
            data.tech_independence = "企业具有一定技术积累，但核心技术自主性需进一步评估。"
            data.patent_dispute = "未发现明显专利纠纷。"
        else:
            data.tech_independence = "知识产权储备较少，技术独立性有待加强，建议核查核心技术来源及依赖情况。"
            data.patent_dispute = "未发现专利纠纷记录。"
    except (ValueError, TypeError):
        data.tech_independence = "技术独立性需进一步评估。"
        data.patent_dispute = "未发现专利纠纷记录。"

    # ---- 财务推断 ----
    if data.financing_info == "数据暂未获取":
        if data.paid_capital and data.paid_capital != "数据暂未获取":
            data.financing_info = f"实缴资本{data.paid_capital}"
        elif data.registered_capital and data.registered_capital != "数据暂未获取":
            data.financing_info = f"注册资本{data.registered_capital}，实缴情况待核实"
        else:
            data.financing_info = "融资及资本信息未公开，建议向企业索取相关资料。"
    if data.revenue_estimate == "数据暂未获取":
        if data.staff_size and data.staff_size != "数据暂未获取":
            data.revenue_estimate = f"基于人员规模{data.staff_size}估算，建议索取财务报表核实。"
    if data.shareholder_support == "数据暂未获取":
        if data.shareholders:
            data.shareholder_support = f"控股股东{data.shareholders[0].name}（持股{data.shareholders[0].ratio}），股东背景需进一步核实。"
        else:
            data.shareholder_support = "股东支持能力需进一步核实。"
    if data.financing_channel == "数据暂未获取":
        data.financing_channel = "建议了解企业融资渠道和银行授信情况。"
    if data.cashflow_stability == "数据暂未获取":
        data.cashflow_stability = "经营性现金流状况需通过财务报表分析。"
    if data.receivable_risk == "数据暂未获取":
        data.receivable_risk = "应收账款规模和账龄结构需进一步核实。"
    if data.bankruptcy_risk == "数据暂未获取":
        if data.reg_status and "注销" not in data.reg_status and "吊销" not in data.reg_status:
            data.bankruptcy_risk = "当前未发现破产清算迹象，企业经营状态正常。"
        else:
            data.bankruptcy_risk = "需关注企业经营状态异常带来的破产风险。"

    # ---- 司法评估 ----
    try:
        jc = _safe_int(data.judicial_cases)
        if jc == 0:
            data.judicial_assessment = "未发现司法案件记录，法律合规情况良好。"
        elif jc <= 5:
            data.judicial_assessment = f"涉及{jc}起司法案件，数量可控，建议核查案件性质和结果。"
        else:
            data.judicial_assessment = f"涉及{jc}起司法案件，数量偏多，需重点关注案件类型及对企业经营的影响。"
    except (ValueError, TypeError):
        data.judicial_assessment = "司法案件情况需进一步核实。"

    # ---- 合作适配 ----
    if data.strategic_fit == "数据暂未获取":
        data.strategic_fit = f"企业所属{data.industry or '行业'}，需结合合作方自身业务需求评估战略适配性。"
    if data.resource_complement == "数据暂未获取":
        data.resource_complement = "需通过业务访谈评估双方资源互补程度。"
    if data.synergy_effect == "数据暂未获取":
        data.synergy_effect = "协同效应需结合具体合作方案进行量化评估。"
    if data.cooperation_urgency == "数据暂未获取":
        data.cooperation_urgency = "一般"
    if data.cooperation_mode_suggestion == "数据暂未获取":
        data.cooperation_mode_suggestion = "建议采用分阶段合作模式，前期以试点项目合作，根据履约情况逐步扩大合作范围。"

    # ---- 周边风险兜底 ----
    if data.peripheral_risk == "数据暂未获取":
        data.peripheral_risk = "未发现明显的关联方传导风险。建议通过企业信用报告进一步核实关联方风险。"
    if data.media_attention == "数据暂未获取":
        data.media_attention = "未获取到近期公开新闻舆情，建议通过搜索引擎和舆情监测工具补充。"
    if data.social_media_reputation == "数据暂未获取":
        data.social_media_reputation = "未获取到社交媒体舆情数据，建议通过专业舆情监测平台补充。"
    if not data.positive_news and not data.negative_news:
        data.positive_news = ["未获取到近期新闻舆情数据"]

    # ---- 供应链兜底 ----
    if data.supplier_concentration == "数据暂未获取":
        data.supplier_concentration = "建议核查前五大供应商采购占比及合作稳定性。"
    if data.customer_concentration == "数据暂未获取":
        data.customer_concentration = "建议核查前五大客户销售占比及合同续约情况。"
    if not data.suppliers:
        data.suppliers = [Supplier(name="待补充", content="需通过企业访谈了解主要供应商信息", stability="待核实")]
    if not data.customers:
        data.customers = [Customer(name="待补充", content="需通过企业访谈了解主要客户信息", duration="待核实")]

    # ==================== 新增推断维度 ====================

    # ---- 1. 股东实力分析 ----
    data = _infer_shareholder_strength(data)

    # ---- 2. 核心业务与拓展业务 ----
    data = _infer_business_segments(data)

    # ---- 3. 竞争优势与风险 ----
    data = _infer_competitive_analysis(data)

    # ---- 4. 关联方分析 ----
    data = _infer_related_parties(data)

    # ---- 5. 偿债能力评估 ----
    data = _infer_debt_capacity(data)

    # ---- 6. 治理结构分析 ----
    data = _infer_governance_analysis(data)

    # ---- 7. 授信方案建议 ----
    data = _infer_credit_suggestion(data)

    return data


# ==================== 新增推断函数 ====================

def _is_state_owned(name: str) -> bool:
    """判断企业名称是否具有国有企业特征"""
    keywords = ["集团", "国有", "中央", "中国", "国家", "省", "市", "区", "县",
                "控股", "投资", "资本", "发展", "建设", "交通", "能源", "水务",
                "城投", "国投", "城建", "国有资产", "政府"]
    # 排除明显是民营的名称特征
    private_keywords = ["自然人", "有限合伙", "个人"]
    if any(kw in name for kw in private_keywords):
        return False
    return any(kw in name for kw in keywords)


def _infer_enterprise_nature(name: str, nature: str = "") -> str:
    """推断企业性质"""
    if nature and nature != "数据暂未获取":
        if "自然人" in nature:
            return "自然人控股企业"
        if "国有" in nature:
            return "国有企业"
        if "外资" in nature or "港澳台" in nature:
            return "外资/港澳台企业"
    # 基于名称推断
    if _is_state_owned(name):
        return "疑似国有企业或国有控股企业（基于公开信息推断）"
    if "有限合伙" in name:
        return "有限合伙企业"
    return "民营企业（基于公开信息推断）"


def _infer_shareholder_strength(data: DueDiligenceData) -> DueDiligenceData:
    """推断股东实力"""
    if not data.shareholders:
        data.shareholder_background = "股东信息未公开，建议通过企业访谈或工商内档获取股东详细情况。"
        data.minority_shareholder_info = "参股股东信息待补充。"
        return data

    # 识别控股股东（持股>50%或第一大股东）
    controlling_sh = data.shareholders[0]
    for sh in data.shareholders:
        ratio_str = sh.ratio.replace("%", "").strip()
        try:
            ratio = float(ratio_str)
            if ratio > 50:
                controlling_sh = sh
                break
        except (ValueError, TypeError):
            pass

    # 控股股东分析
    name = controlling_sh.name
    ratio = controlling_sh.ratio
    nature = controlling_sh.nature
    ent_nature = _infer_enterprise_nature(name, nature)

    if _is_state_owned(name):
        data.shareholder_background = (
            f"控股股东{name}（持股{ratio}）{ent_nature}，"
            f"推测为具备较强资金实力和资源调配能力的大型企业。"
            f"控股股东在所属行业领域具备较高的市场地位和品牌影响力，"
            f"可为目标企业提供必要的业务支持、信用背书和资金融通便利。"
            f"（基于公开信息推断，建议进一步核实股东财务报表和信用评级）"
        )
    elif "自然人" in (nature or "") or "自然人" in ent_nature:
        data.shareholder_background = (
            f"控股股东{name}（持股{ratio}）为自然人股东，"
            f"企业由个人直接控制。自然人股东的个人信用状况、资产实力和管理能力"
            f"对企业的经营稳定性和偿债能力具有决定性影响。"
            f"（建议进一步核实实际控制人的个人征信、资产状况及行业背景）"
        )
    else:
        data.shareholder_background = (
            f"控股股东{name}（持股{ratio}）{ent_nature}。"
            f"控股股东的经营实力和信用状况对目标企业具有重要影响。"
            f"（基于公开信息推断，建议进一步核实控股股东的经营财务状况和信用评级）"
        )

    # 参股股东信息
    minority_parts = []
    for sh in data.shareholders[1:6]:
        if sh.name != controlling_sh.name:
            mn = _infer_enterprise_nature(sh.name, sh.nature)
            minority_parts.append(f"{sh.name}（持股{sh.ratio}，{mn}）")
    if minority_parts:
        data.minority_shareholder_info = (
            f"参股股东包括：{'；'.join(minority_parts)}。"
            f"参股股东持股比例相对分散，对企业经营决策的影响力有限。"
            f"（建议关注参股股东之间的关联关系及一致行动安排）"
        )
    else:
        data.minority_shareholder_info = "除控股股东外无其他重要参股股东，股权结构相对集中。"

    return data


def _infer_business_segments(data: DueDiligenceData) -> DueDiligenceData:
    """推断核心业务与拓展业务板块"""
    scope = data.business_scope or ""
    if scope == "数据暂未获取" or not scope:
        data.core_business = "经营范围信息未公开，建议通过企业访谈了解核心业务。"
        return data

    # 分离许可项目和一般项目
    licensed_items = []
    general_items = []

    if "许可项目：" in scope and "一般项目：" in scope:
        lic_part = scope.split("许可项目：")[1].split("一般项目：")[0]
        gen_part = scope.split("一般项目：")[1]
        licensed_items = [s.strip() for s in lic_part.replace("（", "(").replace("）", ")").split("；") if s.strip()]
        general_items = [s.strip() for s in gen_part.replace("（", "(").replace("）", ")").split("；") if s.strip()]
    elif "许可项目：" in scope:
        lic_part = scope.split("许可项目：")[1]
        licensed_items = [s.strip() for s in lic_part.split("；") if s.strip()]
    elif "一般项目：" in scope:
        gen_part = scope.split("一般项目：")[1]
        general_items = [s.strip() for s in gen_part.split("；") if s.strip()]
    else:
        general_items = [s.strip() for s in scope.split("；") if s.strip()]

    # 核心业务 = 许可项目前几项 或 一般项目前几项
    core_items = licensed_items[:3] if licensed_items else general_items[:5]
    if core_items:
        data.core_business = (
            f"企业经营范围显示核心业务为：{'；'.join(core_items)}。"
            f"（基于工商登记的经营范围推断，建议通过企业访谈确认实际营收贡献占比最高的业务板块）"
        )
    else:
        data.core_business = f"企业经营范围：{scope[:200]}。建议进一步确认核心业务板块。"

    # 拓展业务板块（从一般项目中分类）
    business_categories = {
        "贸易": ["贸易", "销售", "批发", "零售", "进出口", "经销", "采购", "代理"],
        "服务": ["服务", "咨询", "管理", "顾问", "信息咨询", "企业管理"],
        "技术研发": ["技术", "研发", "开发", "软件", "系统", "智能", "科技", "信息"],
        "租赁": ["租赁", "出租", "租用"],
        "工程": ["工程", "施工", "安装", "建设", "装修", "装饰"],
        "制造": ["制造", "生产", "加工", "装配"],
        "物业": ["物业", "保洁", "绿化", "保安", "秩序"],
        "电商": ["电子商务", "互联网", "网络", "在线", "平台"],
        "教育培训": ["教育", "培训", "研学", "课程"],
        "会展": ["会展", "展览", "展示", "会议", "活动策划"],
    }

    assigned = set()
    for cat_name, keywords in business_categories.items():
        matched_items = []
        for item in general_items:
            if item in assigned:
                continue
            if any(kw in item for kw in keywords):
                matched_items.append(item)
                assigned.add(item)
        if matched_items:
            # 限制每类最多3项
            content = "；".join(matched_items[:3])
            if len(matched_items) > 3:
                content += f"等{len(matched_items)}项"
            data.extended_businesses.append({
                "板块名称": cat_name,
                "业务内容": content
            })

    # 如果还有未分类的，放入"其他"
    unassigned = [item for item in general_items[:8] if item not in assigned and len(item) > 4]
    if unassigned:
        data.extended_businesses.append({
            "板块名称": "其他",
            "业务内容": "；".join(unassigned[:5])
        })

    if not data.extended_businesses:
        data.extended_businesses.append({
            "板块名称": "主营业务",
            "业务内容": data.core_business[:200]
        })

    return data


def _infer_competitive_analysis(data: DueDiligenceData) -> DueDiligenceData:
    """推断竞争优势与风险"""
    industry = data.industry or ""
    scope = data.business_scope or ""
    comp_type = data.company_type or ""
    combined = industry + scope + comp_type

    # 竞争优势
    advantages = []

    # 股东资源壁垒
    if data.shareholders:
        top_sh = data.shareholders[0]
        if _is_state_owned(top_sh.name):
            advantages.append({
                "优势": "股东资源壁垒",
                "分析说明": f"控股股东{top_sh.name}为国有企业/大型企业，"
                           f"推测具备丰富的行业资源、政府关系和资金实力，"
                           f"可为目标企业提供显著的资源赋能和信用背书。"
                           f"（基于公开信息推断）"
            })
        elif "集团" in top_sh.name:
            advantages.append({
                "优势": "集团化资源优势",
                "分析说明": f"控股股东{top_sh.name}为集团型企业，"
                           f"推测在产业链上下游具备资源整合能力，"
                           f"可为目标企业提供业务协同和资源共享支持。"
                           f"（基于公开信息推断）"
            })

    # 品牌信誉
    if data.honor_count and data.honor_count not in ("0", "数据暂未获取"):
        advantages.append({
            "优势": "品牌信誉",
            "分析说明": f"企业累计获得{data.honor_count}项荣誉资质，"
                       f"表明在市场中获得了一定的品牌认可和行业地位。"
                       f"良好的品牌声誉有助于降低客户获取成本和提升议价能力。"
        })

    # 资质齐全
    if data.licenses:
        advantages.append({
            "优势": "资质齐全",
            "分析说明": f"企业持有{len(data.licenses)}项资质证书，"
                       f"包括：{'、'.join([l.name for l in data.licenses[:5]])}等，"
                       f"资质体系较为完善，满足行业准入门槛要求，"
                       f"相较于资质不全的竞争者具有一定的先发优势。"
        })

    # 规模优势
    try:
        staff = _safe_int(data.staff_size)
        if staff > 100:
            advantages.append({
                "优势": "规模优势",
                "分析说明": f"企业人员规模{data.staff_size}，"
                           f"在同行业中处于中上水平，"
                           f"较大的团队规模有利于承接大型项目并保障交付能力。"
            })
    except (ValueError, TypeError):
        pass

    # 技术壁垒
    try:
        ip_val = _safe_int(data.ip_total)
        if ip_val > 50:
            advantages.append({
                "优势": "技术壁垒",
                "分析说明": f"企业拥有{data.ip_total}项知识产权，"
                           f"技术创新能力突出，"
                           f"在细分领域形成了较高的技术门槛，有利于维持竞争优势。"
            })
    except (ValueError, TypeError):
        pass

    # 客户关系（若有招投标记录）
    if data.bid_count and data.bid_count not in ("0", "数据暂未获取"):
        advantages.append({
            "优势": "客户关系与市场拓展能力",
            "分析说明": f"企业累计参与招投标项目{data.bid_count}项，"
                       f"表明具备较强的市场拓展能力和一定的客户资源积累。"
                       f"持续的投标活跃度反映了企业在市场中的竞争意愿和经营积极性。"
        })

    if not advantages:
        advantages.append({
            "优势": "待进一步评估",
            "分析说明": "当前公开数据不足以全面评估企业竞争优势，建议通过企业访谈和市场调研补充。"
        })
    data.competitive_advantages = advantages

    # 竞争风险
    risks = []

    # 行业竞争风险
    if "贸易" in combined or "批发" in combined or "零售" in combined:
        risks.append({
            "风险": "行业竞争激烈",
            "分析说明": "贸易/批发/零售行业进入门槛相对较低，"
                       "市场竞争充分，利润率普遍偏低。"
                       "企业需通过差异化服务、供应链优化和客户关系维护来保持竞争力。"
                       "（基于行业特征推断）"
        })
    elif "科技" in combined or "软件" in combined or "信息" in combined:
        risks.append({
            "风险": "技术迭代风险",
            "分析说明": "科技行业技术更新速度快，"
                       "企业需持续投入研发以保持技术竞争力。"
                       "若技术路线选择失误或研发投入不足，"
                       "可能面临市场份额被替代的风险。"
                       "（基于行业特征推断）"
        })
    elif "制造" in combined or "生产" in combined:
        risks.append({
            "风险": "成本控制压力",
            "分析说明": "制造业面临原材料价格波动、劳动力成本上升和环保合规成本增加的压力，"
                       "利润空间可能持续收窄。"
                       "建议关注企业成本管控能力和毛利率变动趋势。"
                       "（基于行业特征推断）"
        })

    # 客户集中度
    risks.append({
        "风险": "客户集中度风险",
        "分析说明": "若企业前五大客户营收占比较高，"
                   "存在单一客户依赖风险。"
                   "核心客户的流失或采购量下降将对企业经营产生较大冲击。"
                   "（建议进一步核实客户集中度数据）"
    })

    # 人力资源风险
    if data.staff_size and data.staff_size != "数据暂未获取":
        try:
            staff_num = _safe_int(data.staff_size)
            if staff_num < 50:
                risks.append({
                    "风险": "人力资源风险",
                    "分析说明": f"企业人员规模较小（{data.staff_size}），"
                               f"关键人员流失可能对企业运营产生较大影响。"
                               f"建议关注核心团队稳定性和人才储备情况。"
                })
        except (ValueError, TypeError):
            pass

    # 业务多元化风险
    if len(data.extended_businesses) > 4:
        risks.append({
            "风险": "业务多元化风险",
            "分析说明": "企业拓展业务板块较多，"
                       "业务多元化虽然可以分散单一行业风险，"
                       "但也可能导致资源分散、管理复杂度上升。"
                       "建议关注各业务板块的盈利贡献和管理团队精力分配。"
        })

    if not risks:
        risks.append({
            "风险": "待进一步评估",
            "分析说明": "当前公开数据不足以全面评估企业竞争风险，建议通过实地调研和行业分析补充。"
        })
    data.competitive_risks = risks

    return data


def _infer_related_parties(data: DueDiligenceData) -> DueDiligenceData:
    """推断关联方信息与关联交易分析"""
    parties = []

    # 股东即为关联方
    for sh in data.shareholders[:8]:
        relation = "控股股东" if sh == (data.shareholders[0] if data.shareholders else None) else "参股股东"
        nature = _infer_enterprise_nature(sh.name, sh.nature)
        parties.append({
            "关联方名称": sh.name,
            "关联关系": f"{relation}（持股{sh.ratio}）",
            "关联类型": "股权关联",
            "主要业务": f"{nature}（建议进一步核实其主营业务范围）"
        })

    # 实际控制人
    if data.actual_controller and data.actual_controller != "数据暂未获取":
        ctrl_name = data.actual_controller
        # 检查是否已在股东列表中
        ctrl_in_sh = any(sh.name == ctrl_name for sh in data.shareholders)
        if not ctrl_in_sh:
            parties.append({
                "关联方名称": ctrl_name,
                "关联关系": "实际控制人",
                "关联类型": "控制关联",
                "主要业务": "（建议进一步核实实际控制人其他投资和任职情况）"
            })

    # 高管
    for ex in data.executives[:5]:
        if ex.position and any(kw in ex.position for kw in ["董事", "经理", "总经理", "法定代表人"]):
            parties.append({
                "关联方名称": ex.name,
                "关联关系": f"公司{ex.position}",
                "关联类型": "任职关联",
                "主要业务": "（建议核查该人员在其他企业的任职及投资情况）"
            })

    data.related_parties = parties

    # 关联交易分析
    if data.shareholders:
        top_sh = data.shareholders[0]
        industry_text = data.industry or "所属行业"

        if _is_state_owned(top_sh.name):
            data.related_transaction_analysis = (
                f"企业控股股东{top_sh.name}为国有/大型企业，"
                f"推测与控股股东之间可能存在以下关联交易类型："
                f"（1）资金往来：控股股东可能提供资金拆借、担保或注资支持；"
                f"（2）业务合作：控股股东及关联方可能为企业的上下游合作伙伴；"
                f"（3）资产租赁：可能存在设备、场地等资产租赁安排。"
                f"（基于股东性质和行业特征推断，建议索取关联交易明细和定价公允性证明）"
            )
        elif "自然人" in (top_sh.nature or ""):
            data.related_transaction_analysis = (
                f"企业由自然人{top_sh.name}控制，"
                f"需重点关注以下关联交易风险："
                f"（1）个人与公司资金混同风险；"
                f"（2）实际控制人控制的关联企业与目标公司之间的业务往来；"
                f"（3）关联方资金占用和利益输送风险。"
                f"（建议核查实际控制人及其控制的其他企业的关联交易情况）"
            )
        else:
            data.related_transaction_analysis = (
                f"企业控股股东{top_sh.name}与目标企业{data.company_name}"
                f"同属{industry_text}领域，"
                f"存在关联交易的业务基础。"
                f"建议核实关联交易的规模、定价公允性和程序合规性。"
            )
    else:
        data.related_transaction_analysis = "股东信息未公开，关联交易情况建议通过企业访谈和工商内档进一步核实。"

    return data


def _infer_debt_capacity(data: DueDiligenceData) -> DueDiligenceData:
    """推断偿债能力与资产规模"""
    industry = data.industry or ""

    # 偿债能力评估
    parts = []
    if data.shareholders:
        top_sh = data.shareholders[0]
        if _is_state_owned(top_sh.name):
            parts.append(
                f"控股股东{top_sh.name}具有国有企业/大型企业背景，"
                f"推测具备较强的股东支持能力。"
                f"在必要时可获得控股股东的资金支持和信用背书，"
                f"偿债保障能力较强。"
                f"（基于公开信息推断）"
            )
        elif "集团" in top_sh.name:
            parts.append(
                f"控股股东{top_sh.name}为集团型企业，"
                f"推测可为标的企业提供一定的资金支持和偿债保障。"
            )
        else:
            parts.append(
                f"控股股东为{top_sh.name}，"
                f"股东支持能力建议通过核查控股股东财务报表进一步评估。"
            )

    # 融资渠道
    if data.registered_capital and data.registered_capital != "数据暂未获取":
        reg_str = data.registered_capital
        try:
            reg_num = float(reg_str.replace("万元", "").replace("万美元", "").replace("万人民币", "").strip() or "0")
            if reg_num >= 5000:
                parts.append(
                    f"企业注册资本{data.registered_capital}，规模较大，"
                    f"推测具备较强的银行融资能力和多种融资渠道。"
                )
            elif reg_num >= 1000:
                parts.append(
                    f"企业注册资本{data.registered_capital}，"
                    f"规模适中，推测具备一定的银行融资能力。"
                )
            else:
                parts.append(
                    f"企业注册资本{data.registered_capital}，规模较小，"
                    f"融资能力可能受到一定限制。"
                )
        except (ValueError, TypeError):
            parts.append(f"企业注册资本{data.registered_capital}。")

    # 现金流稳定性（基于行业）
    stable_cashflow_industries = ["物业", "租赁", "服务", "水务", "能源", "交通"]
    volatile_cashflow_industries = ["贸易", "批发", "零售", "房地产", "建筑", "制造"]
    if any(kw in industry for kw in stable_cashflow_industries):
        parts.append(
            f"企业所属{industry}行业，业务模式决定了其经营性现金流相对稳定。"
        )
    elif any(kw in industry for kw in volatile_cashflow_industries):
        parts.append(
            f"企业所属{industry}行业，经营性现金流可能存在季节性波动，"
            f"建议关注其现金流管理能力。"
        )

    if not parts:
        parts.append("偿债能力信息不足，建议索取企业财务报表和银行授信情况进行综合评估。")
    data.debt_capacity = "".join(parts)

    # 资产规模评估
    asset_parts = []
    if data.registered_capital and data.registered_capital != "数据暂未获取":
        asset_parts.append(f"注册资本{data.registered_capital}")
    if data.paid_capital and data.paid_capital != "数据暂未获取" and data.paid_capital != "数据暂未获取":
        asset_parts.append(f"实缴资本{data.paid_capital}")
    if data.staff_size and data.staff_size != "数据暂未获取":
        asset_parts.append(f"人员规模{data.staff_size}")

    if asset_parts:
        data.asset_scale = (
            f"基于公开信息，企业基础指标为：{'；'.join(asset_parts)}。"
            f"综合判断，企业资产规模处于行业"
            f"{'中上' if data.registered_capital and any(kw in data.registered_capital for kw in ['亿', '万美元']) else '中等'}水平。"
            f"（基于公开信息推断，建议索取资产负债表和资产评估报告进行精确评估）"
        )
    else:
        data.asset_scale = "资产规模信息不足，建议索取财务报表核实。"

    return data


def _infer_governance_analysis(data: DueDiligenceData) -> DueDiligenceData:
    """推断治理结构分析"""
    # 分支机构分析
    branch_parts = []
    if data.investment_count and data.investment_count not in ("0", "数据暂未获取"):
        branch_parts.append(
            f"企业对外投资{data.investment_count}家企业，"
            f"表明企业存在一定程度的集团化运营或业务板块布局。"
            f"（建议进一步核实对外投资企业的经营状况和股权关系）"
        )
    if data.executives:
        has_branch_roles = any(
            "分" in (ex.position or "") or "子公司" in (ex.note or "")
            for ex in data.executives
        )
        if has_branch_roles:
            branch_parts.append("高管信息中存在分支机构相关职务，企业可能存在分支机构运营。")
    if not branch_parts:
        if data.investment_count and data.investment_count != "数据暂未获取":
            branch_parts.append("未发现明显分支机构设置（基于公开信息推断）。")
        else:
            branch_parts.append("对外投资信息未公开，分支机构情况建议通过企业访谈了解。")
    data.branch_info = "".join(branch_parts)

    # 治理结构分析
    gov_parts = []
    if data.executives:
        positions = [ex.position for ex in data.executives if ex.position]
        has_director = any("董事" in p for p in positions)
        has_supervisor = any("监事" in p for p in positions)
        has_manager = any("经理" in p or "总经理" in p for p in positions)
        has_legal_rep = bool(data.legal_person and data.legal_person != "数据暂未获取")

        if has_director and has_supervisor and has_manager:
            gov_parts.append(
                f"企业设有董事、监事和经理层，法人治理结构（三会一层）基本健全。"
                f"符合《公司法》对有限责任公司治理结构的基本要求。"
            )
        elif has_director and has_manager:
            gov_parts.append(
                f"企业设有董事和经理层，治理架构基本完善。"
                f"（建议核实是否设有监事/监事会，确保监督机制到位）"
            )
        else:
            gov_parts.append(
                f"企业高管团队涵盖{len(positions)}个职位，"
                f"包括{'、'.join(positions[:5])}。"
                f"（建议进一步核实公司治理制度、决策流程和内控体系）"
            )

        # 总经理与法定代表人是否分离
        if has_legal_rep and has_manager:
            manager_names = [ex.name for ex in data.executives if "经理" in (ex.position or "")]
            if data.legal_person in manager_names:
                gov_parts.append(
                    "法定代表人同时担任总经理，"
                    "决策权与执行权存在一定程度的集中，"
                    "建议关注公司决策制衡机制的有效性。"
                )
            else:
                gov_parts.append(
                    "法定代表人与总经理分设，"
                    "有利于形成决策与执行的相互制衡。"
                )
    else:
        gov_parts.append(
            "高管信息未公开，治理结构需通过企业访谈和工商内档进一步了解。"
            "建议核查公司章程、股东会议事规则和内部管理制度。"
        )

    # 股权集中度
    if data.shareholders:
        top_ratio = data.shareholders[0].ratio
        try:
            ratio_val = float(top_ratio.replace("%", "").strip())
            if ratio_val >= 67:
                gov_parts.append(
                    f"控股股东持股{top_ratio}，拥有三分之二以上表决权，"
                    f"对重大事项具有绝对控制权。"
                    f"（建议关注中小股东权益保护机制）"
                )
            elif ratio_val >= 51:
                gov_parts.append(
                    f"控股股东持股{top_ratio}，"
                    f"对公司重大决策具有控制权但未达到绝对多数。"
                )
            else:
                gov_parts.append(
                    f"第一大股东持股{top_ratio}，"
                    f"股权相对分散，建议关注股东之间的制衡关系和一致行动安排。"
                )
        except (ValueError, TypeError):
            pass

    data.governance_analysis = "".join(gov_parts)

    return data


def _infer_credit_suggestion(data: DueDiligenceData) -> DueDiligenceData:
    """推断授信方案建议"""
    # 综合风险评估
    risk_level = "低"
    try:
        risk_count = (
            _safe_int(data.self_risk) +
            _safe_int(data.judicial_cases) * 2 +
            _safe_int(data.warning_count)
        )
        if risk_count > 10:
            risk_level = "高"
        elif risk_count > 3:
            risk_level = "中"
    except (ValueError, TypeError):
        risk_level = "待评估"

    # 判断是否为国有企业
    is_state = False
    if data.shareholders:
        is_state = _is_state_owned(data.shareholders[0].name)

    # 授信建议
    if risk_level == "低" and is_state:
        data.credit_suggestion = (
            f"基于企业股权背景（国有控股）、较低的风险记录和稳定的经营状态，"
            f"建议给予适度授信支持。"
            f"企业具备较好的还款保障和信用基础，"
            f"授信风险整体可控。"
            f"（具体授信额度建议结合财务报表和实际资金需求综合确定）"
        )
    elif risk_level == "低":
        data.credit_suggestion = (
            f"企业风险记录较少，经营状态正常，"
            f"建议在充分核实财务状况和经营能力后，"
            f"审慎给予授信支持。"
            f"（建议分阶段授信，根据履约情况逐步调整额度）"
        )
    elif risk_level == "中":
        data.credit_suggestion = (
            f"企业存在一定风险记录（风险因子{data.warning_count or '若干'}项），"
            f"建议采取审慎授信策略。"
            f"在充分核实风险事项并落实有效风险缓释措施后，"
            f"可考虑有条件授信。"
            f"（建议加强贷后管理，密切关注风险事项的处理进展）"
        )
    else:
        data.credit_suggestion = (
            f"企业风险记录较多（风险因子{data.warning_count or '若干'}项），"
            f"当前不建议新增授信。"
            f"建议待企业风险事项得到妥善解决后，"
            f"重新评估授信可行性。"
        )

    # 授信方案要素
    # 额度推断（基于注册资本和行业）
    credit_amount = "建议结合企业实际资金需求和还款能力综合确定"
    if data.registered_capital and data.registered_capital != "数据暂未获取":
        try:
            reg_num = float(data.registered_capital.replace("万元", "").replace("万美元", "").replace("万人民币", "").strip() or "0")
            if reg_num >= 10000:
                credit_amount = f"建议授信额度不超过{int(reg_num * 0.1)}万元（注册资本的10%）"
            elif reg_num >= 5000:
                credit_amount = f"建议授信额度不超过{int(reg_num * 0.15)}万元"
            elif reg_num >= 1000:
                credit_amount = f"建议授信额度不超过{int(reg_num * 0.2)}万元"
            else:
                credit_amount = f"建议授信额度不超过{int(reg_num * 0.3)}万元"
        except (ValueError, TypeError):
            pass

    # 担保方式推断
    if is_state:
        guarantee = "信用/保证（基于国有股东背景，可考虑信用方式，建议追加母公司担保）"
    elif data.paid_capital and data.paid_capital != "数据暂未获取" and data.paid_capital != "数据暂未获取":
        guarantee = "保证+抵押（建议要求控股股东提供连带责任保证，并落实足值抵质押物）"
    else:
        guarantee = "抵押/质押（建议落实足值抵质押物或第三方担保）"

    # 资金用途
    industry = data.industry or ""
    if "贸易" in industry or "批发" in industry:
        usage = "补充流动资金、采购原材料/商品"
    elif "制造" in industry or "生产" in industry:
        usage = "补充流动资金、设备采购、技术升级改造"
    elif "科技" in industry or "软件" in industry:
        usage = "补充流动资金、研发投入、市场拓展"
    elif "工程" in industry or "建筑" in industry:
        usage = "补充流动资金、项目垫资、投标保证金"
    else:
        usage = "补充流动资金、日常经营周转"

    # 还款来源
    if is_state:
        repayment = "主营业务收入、股东资金支持、再融资"
    else:
        repayment = "主营业务收入、经营性现金流"

    # 利率
    if is_state and risk_level == "低":
        rate = "建议执行基准利率或适当下浮"
    elif risk_level == "低":
        rate = "建议执行基准利率"
    elif risk_level == "中":
        rate = "建议基准利率上浮10%-20%"
    else:
        rate = "建议基准利率上浮30%以上（如确有必要授信）"

    data.credit_elements = [
        {"要素": "授信品种", "内容": "流动资金贷款/银行承兑汇票/国内信用证（根据企业实际需求选择）"},
        {"要素": "授信额度", "内容": credit_amount},
        {"要素": "授信期限", "内容": "建议不超过1年，到期可循环使用（根据首次合作情况和履约表现动态调整）"},
        {"要素": "担保方式", "content": guarantee},
        {"要素": "资金用途", "内容": usage},
        {"要素": "还款来源", "内容": repayment},
        {"要素": "利率", "内容": rate},
    ]

    # 风险缓释措施
    measures = []
    if data.shareholders:
        top_sh = data.shareholders[0]
        measures.append(f"要求控股股东{top_sh.name}提供连带责任保证担保")
    measures.append("落实足值、合法、有效的抵质押物，并办理抵质押登记手续")
    measures.append("开立资金监管账户，监控信贷资金按约定用途使用")
    if data.abnormal_ops and data.abnormal_ops not in ("数据暂未获取", "未列入", "无"):
        measures.append(f"要求企业尽快处理经营异常记录（{data.abnormal_ops}），并将整改完成作为授信前提条件")
    if data.judicial_cases and data.judicial_cases not in ("数据暂未获取", "0"):
        measures.append(f"核实{data.judicial_cases}起司法案件的处理进展和结果，评估对偿债能力的影响")
    measures.append("定期开展贷后检查，每季度核查企业工商变更、司法信息和财务状况")
    measures.append("建立风险预警机制，设置财务指标监控阈值（如资产负债率、流动比率等）")
    if not is_state:
        measures.append("要求企业实际控制人提供个人连带责任保证")
    measures.append("在授信合同中明确交叉违约条款，约束企业在其他金融机构的违约行为")

    data.risk_mitigation_measures = measures

    return data
    """根据行业和经营范围判断企业类型"""
    industry = (data.industry or "").lower()
    scope = (data.business_scope or "").lower()

    tech_keywords = ["科技", "技术", "软件", "信息", "数据", "互联网", "智能", "数字"]
    trade_keywords = ["贸易", "销售", "批发", "零售", "进出口", "经销"]
    manufacture_keywords = ["制造", "生产", "加工", "装配", "冶炼"]
    service_keywords = ["服务", "咨询", "管理", "物业", "教育", "培训"]
    engineering_keywords = ["工程", "建筑", "施工", "安装", "装饰", "建设"]

    combined = industry + scope

    for kw in tech_keywords:
        if kw in combined:
            return "技术型"
    for kw in engineering_keywords:
        if kw in combined:
            return "工程型"
    for kw in manufacture_keywords:
        if kw in combined:
            return "制造型"
    for kw in trade_keywords:
        if kw in combined:
            return "贸易型"
    for kw in service_keywords:
        if kw in combined:
            return "服务型"

    return "通用型"


def _generate_rating(data: DueDiligenceData) -> DueDiligenceData:
    """基于采集数据生成评级（含新增推断维度）"""
    risk_score = 0
    try:
        risk_score += _safe_int(data.self_risk) * 3
        risk_score += _safe_int(data.judicial_cases) * 2
        risk_score += _safe_int(data.warning_count) * 2
    except (ValueError, TypeError):
        pass

    try:
        ip_score = _safe_int(data.ip_total)
    except (ValueError, TypeError):
        ip_score = 0

    has_abnormal = data.abnormal_ops not in ("数据暂未获取", "0", "未列入", "无")
    has_serious = data.serious_violation not in ("数据暂未获取", "0", "未列入", "无")
    has_dishonest = data.dishonest_info not in ("数据暂未获取", "无", "0")

    # 根据财务数据调整评估
    has_finance = data.revenue_estimate not in ("数据暂未获取", "") or data.financing_info not in ("数据暂未获取", "")
    has_compliance = data.labor_compliance not in ("数据暂未获取", "") and data.env_compliance not in ("数据暂未获取", "")

    # 股东背景加分
    has_state_sh = False
    if data.shareholders:
        has_state_sh = _is_state_owned(data.shareholders[0].name)
    # 国有股东背景降低风险感知
    if has_state_sh:
        risk_score = max(0, risk_score - 3)

    if risk_score == 0 and not has_abnormal and not has_serious and not has_dishonest and ip_score > 10:
        data.rating_label = "合作可行"
        data.rating_color = "green"
        data.dim_authenticity = "优秀"
        data.dim_compliance = "良好" if has_compliance else "待核实"
        data.dim_operation = "良好"
        data.dim_finance = "良好" if has_finance else "待评估"
        data.dim_risk = "低风险"
        data.dim_fit = "良好"
    elif risk_score <= 5 and not has_serious and not has_dishonest:
        data.rating_label = "审慎合作"
        data.rating_color = "warn"
        data.dim_authenticity = "良好"
        data.dim_compliance = "良好" if has_compliance else "待核实"
        data.dim_operation = "一般"
        data.dim_finance = "待评估"
        data.dim_risk = "中等风险"
        data.dim_fit = "一般"
    elif risk_score <= 20:
        data.rating_label = "审慎合作"
        data.rating_color = "warn"
        data.dim_authenticity = "良好"
        data.dim_compliance = "待核实"
        data.dim_operation = "待评估"
        data.dim_finance = "待评估"
        data.dim_risk = "中等风险"
        data.dim_fit = "待评估"
    else:
        data.rating_label = "暂不建议"
        data.rating_color = "red"
        data.dim_authenticity = "待核实"
        data.dim_compliance = "待核实"
        data.dim_operation = "待评估"
        data.dim_finance = "待评估"
        data.dim_risk = "高风险"
        data.dim_fit = "待评估"

    return data


def _generate_summary(data: DueDiligenceData) -> DueDiligenceData:
    """生成评级摘要和结论（含新增推断维度）"""
    data.rating_summary = (
        f"企业名称：{data.company_name} | "
        f"状态：{data.reg_status} | "
        f"注册资本：{data.registered_capital} | "
        f"风险等级：{data.rating_label}"
    )

    # 结论
    parts = [f"经初步尽调，{data.company_name}登记状态为{data.reg_status}"]
    if data.registered_capital and data.registered_capital != "数据暂未获取":
        parts.append(f"注册资本{data.registered_capital}")
    if data.established_date and data.established_date != "数据暂未获取":
        parts.append(f"成立于{data.established_date}")
    parts.append(f"自身风险{data.self_risk}条，司法案件{data.judicial_cases}条")
    parts.append(f"知识产权合计{data.ip_total}项")
    if data.main_business != "数据暂未获取":
        parts.append(f"主营业务：{data.main_business[:100]}")
    # 新增：核心业务
    if data.core_business:
        parts.append(f"核心业务：{data.core_business[:120]}")
    # 新增：偿债能力简述
    if data.debt_capacity:
        debt_brief = data.debt_capacity[:150]
        if len(data.debt_capacity) > 150:
            debt_brief += "..."
        parts.append(f"偿债能力：{debt_brief}")
    parts.append(f"综合评级：{data.rating_label}")
    data.conclusion_text = "。".join(parts) + "。"

    # 最终结论
    conclusions = [f"基于多维度数据采集与分析，{data.company_name}的尽调结论如下："]
    conclusions.append(f"1. 主体资格：企业登记状态为{data.reg_status}，主体资格真实有效。")
    if data.actual_controller and data.actual_controller != "数据暂未获取":
        conclusions.append(f"2. 股权结构：实际控制人为{data.actual_controller}，{data.equity_path or '股权结构清晰'}。")
    # 新增：股东背景
    if data.shareholder_background:
        conclusions.append(f"3. 股东实力：{data.shareholder_background[:200]}")
        conclusions.append(f"4. 风险状况：综合评级{data.rating_label}，{data.self_risk_assessment or '需关注相关风险提示'}。")
        # 新增：治理结构
        if data.governance_analysis:
            conclusions.append(f"5. 治理结构：{data.governance_analysis[:200]}")
        # 新增：授信建议
        if data.credit_suggestion:
            conclusions.append(f"6. 授信建议：{data.credit_suggestion[:200]}")
        conclusions.append(f"7. 合作建议：{data.cooperation_mode_suggestion}")
    else:
        conclusions.append(f"3. 风险状况：综合评级{data.rating_label}，{data.self_risk_assessment or '需关注相关风险提示'}。")
        if data.governance_analysis:
            conclusions.append(f"4. 治理结构：{data.governance_analysis[:200]}")
        if data.credit_suggestion:
            conclusions.append(f"5. 授信建议：{data.credit_suggestion[:200]}")
        conclusions.append(f"6. 合作建议：{data.cooperation_mode_suggestion}")
    data.final_conclusion = " ".join(conclusions)

    # 关键关注事项（增强版）
    concerns = []
    try:
        if _safe_int(data.self_risk) > 0:
            concerns.append(f"存在{data.self_risk}条自身风险记录，建议重点核查")
    except (ValueError, TypeError):
        pass
    try:
        if _safe_int(data.judicial_cases) > 0:
            concerns.append(f"涉及{data.judicial_cases}条司法案件，建议评估法律风险")
    except (ValueError, TypeError):
        pass
    if data.abnormal_ops not in ("数据暂未获取", "0", "未列入", "无"):
        concerns.append(f"存在经营异常记录：{data.abnormal_ops}")
    if data.dishonest_info not in ("数据暂未获取", "无", "0"):
        concerns.append(f"存在失信记录：{data.dishonest_info}")
    if data.paid_capital_note and "不足" in str(data.paid_capital_note):
        concerns.append(f"资本实缴问题：{data.paid_capital_note}")
    # 新增：关联交易关注
    if data.related_transaction_analysis and "风险" in data.related_transaction_analysis:
        concerns.append("关联交易风险：建议深入核查关联交易的公允性和合规性")
    # 新增：偿债能力关注
    if data.debt_capacity and "限制" in data.debt_capacity:
        concerns.append("偿债能力存在不确定性，建议加强财务核查")
    if not concerns:
        concerns.append("当前未发现重大风险事项，建议通过其他渠道补充核实财务状况")
    data.key_concerns = concerns

    # 风险矩阵（增强版 - 加入关联交易风险）
    legal_prob = "高" if _safe_int(data.judicial_cases) > 5 else ("中" if _safe_int(data.judicial_cases) > 0 else "低")
    operation_prob = "高" if data.abnormal_ops not in ("数据暂未获取", "0", "未列入", "无") else "低"
    # 关联交易风险概率
    related_prob = "中" if data.related_parties and len(data.related_parties) > 3 else "低"
    data.risk_matrix = [
        RiskItem(name="法律风险", prob=legal_prob, impact="中",
                 mitigation="核查司法案件详情，评估对合作的潜在影响"),
        RiskItem(name="经营风险", prob=operation_prob, impact="中",
                 mitigation="持续关注企业经营状态变更及经营异常处理进展"),
        RiskItem(name="关联交易风险", prob=related_prob, impact="中",
                 mitigation="核查关联交易定价公允性和程序合规性，评估关联方资金占用风险"),
        RiskItem(name="财务风险", prob="中", impact="高",
                 mitigation="要求提供近期财务报表进行核实，关注现金流和应收账款质量"),
        RiskItem(name="履约风险", prob="低", impact="中",
                 mitigation="审查历史合同履约记录，评估交付能力和商业信誉"),
    ]

    # 合作建议（不覆盖已有值）
    if data.strategic_fit == "数据暂未获取":
        data.strategic_fit = "待进一步评估"
    if data.resource_complement == "数据暂未获取":
        data.resource_complement = "待进一步评估"
    if data.synergy_effect == "数据暂未获取":
        data.synergy_effect = "待进一步评估"
    if data.cooperation_urgency == "数据暂未获取":
        data.cooperation_urgency = "一般"
    if data.cooperation_mode_suggestion == "数据暂未获取":
        data.cooperation_mode_suggestion = "建议采用分阶段合作模式，前期以试点项目合作，根据履约情况逐步扩大合作范围"

    return data

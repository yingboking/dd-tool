# 企业合作尽职调查工具

> SOE-to-Private Enterprise Cooperation Due Diligence Tool

面向国企与民企合作场景的一站式尽调平台，输入企业名称即可自动生成专业尽职调查报告（.docx 格式），覆盖工商信息、股权穿透、风险排查、财务分析、行业竞争等 11 大维度。

## 功能特性

- **企业搜索** — 模糊匹配 + 工商信息自动补全，支持多种企业类型
- **多维度数据采集** — 通过企查查 MCP 接口采集 20+ 数据源（工商、风险、知识产权、经营、高管）
- **智能数据推断** — QCC 数据不足时，基于行业规则和已有数据生成合理的分析结论
- **企业类型自适应** — 支持通用型、科技型、贸易型、制造型、服务型、工程型 6 种企业画像
- **专业报告生成** — 11 章结构化 docx 报告，含封面、目录、数据表格、分析框、尽调意见
- **Web 前端** — Vue 3 单页应用，实时进度展示，一键下载报告

## 报告结构（11 章）

| 章节 | 内容 |
|------|------|
| 一、尽调概要 | 基本信息 + 结论摘要 + 六维度评级 |
| 二、企业主体资格与工商信息 | 工商登记、经营范围（许可/一般）、经营状态验证、资质许可 |
| 三、股权结构与实际控制人 | 股权表、穿透路径、实控人画像、股东实力分析 |
| 四、公司治理与组织架构 | 主要人员、治理分析、分支机构、合规审查 |
| 五、经营情况分析 | 核心业务、拓展业务板块、招投标、产能交付 |
| 六、财务状况分析 | 财务指标推断、股东财务实力、偿债能力评估 |
| 七、信用与风险分析 | 司法风险、行政处罚、经营风险、关联风险 |
| 八、行业与竞争分析 | 行业概况、竞争优势、主要风险 |
| 九、关联方与关联交易 | 关联方列表、关联交易分析 |
| 十、授信方案建议 | 授信建议、方案要素、风险缓释措施 |
| 十一、综合结论 | 核心优势、主要不足、最终评级 |

## 技术架构

```
dd-tool/
├── backend/                        # FastAPI 后端
│   └── app/
│       ├── main.py                 # API 入口（搜索、尽调、下载）
│       └── services/
│           └── data_collector.py   # 数据采集 + 智能推断引擎
├── frontend/
│   └── index.html                  # Vue 3 单页前端
├── report-templates/
│   ├── package.json                # Node.js 依赖（docx 库）
│   └── report_template_engine.js   # docx 报告模板引擎
└── output/                         # 生成的报告文件
```

### 数据流

```
用户输入企业名称
    ↓
QCC MCP 搜索（get_company_by_query）
    ↓
多端点并行采集（company / risk / ipr / operation / executive）
    ↓
智能推断引擎（_infer_remaining_fields）
    ↓
报告模板引擎（docx-js）
    ↓
输出 .docx 报告
```

### 数据采集端点

| 端点 | 采集内容 |
|------|---------|
| `company` | 工商登记、股东、主要人员、实际控制人、变更记录、年报、对外投资 |
| `risk` | 风险扫描、行政处罚、经营异常、严重违法、税务异常、注销公告 |
| `ipr` | 专利、商标、软件著作权、作品著作权、网站备案 |
| `operation` | 招投标、行政许可、融资记录、新闻舆情 |
| `executive` | 高管任职、高管风险扫描 |

## 快速开始

### 环境要求

- Python 3.11+
- Node.js 22+
- 企查查 MCP 服务积分（[充值入口](https://agent.qcc.com/)）

### 安装

```bash
# 克隆仓库
git clone <repo-url>
cd dd-tool

# 安装 Python 依赖
pip3 install fastapi uvicorn aiohttp pydantic

# 安装 Node.js 依赖（报告模板引擎）
cd report-templates && npm install && cd ..
```

### 配置

```bash
# 设置企查查 MCP Token
export QCC_TOKEN="your_qcc_mcp_token"
```

### 启动

```bash
cd backend
python3.11 -m uvicorn app.main:app --host 0.0.0.0 --port 8765
```

浏览器打开 `http://localhost:8765` 即可使用。

## API 接口

### 企业搜索

```
POST /api/company/search
Body: { "keyword": "企业名称" }
```

### 开始尽调

```
POST /api/dd/start
Body: { "company_name": "企业名称", "enterprise_type": "tech" }
```

enterprise_type 可选值：`general` / `tech` / `trade` / `manufacture` / `service` / `engineering`

### 查询尽调进度

```
GET /api/dd/{task_id}/status
```

### 下载报告

```
GET /api/dd/{task_id}/download
```

## 报告生成（CLI 模式）

也可以直接通过命令行生成报告：

```bash
cd report-templates
node report_template_engine.js --data data.json --output report.docx --type tech
```

## 注意事项

1. **QCC 积分**：数据采集依赖企查查 MCP 服务，积分不足时仅能生成基于推断的"兜底报告"
2. **推断数据标注**：所有推断生成的数据均标注了数据来源（QCC MCP / 智能推断 / 兜底数据）
3. **报告仅供内部参考**：生成的尽调报告基于公开信息，不可替代专业法务和财务尽调

## License

MIT

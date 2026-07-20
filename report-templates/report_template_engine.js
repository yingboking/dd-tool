/**
 * 企业合作尽职调查 - 报告模板引擎
 * 基于 docx-js 生成专业排版的 .docx 报告
 * 参照"山东济钢保安服务有限公司_授信尽调底稿"结构
 * 共11章：尽调概要 → 工商信息 → 股权结构 → 公司治理 → 经营分析 → 财务状况 →
 *         风险排查 → 行业竞争 → 关联方与关联交易 → 授信方案建议 → 综合结论
 */

const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, HeadingLevel, BorderStyle, WidthType,
  ShadingType, PageBreak, PageNumber, TableOfContents
} = require("docx");

// ==================== 常量 ====================
const PAGE_W = 11906; // A4
const PAGE_H = 16838;
const CONTENT_W = 9360;
const MARGIN = 1270;

// ==================== 样式工厂 ====================
const B = (s, c) => ({ style: BorderStyle.SINGLE, size: s || 1, color: c || "333333" });
const borders = (c) => ({ top: B(1, c), bottom: B(1, c), left: B(1, c), right: B(1, c) });
const noBorders = { top: B(0), bottom: B(0), left: B(0), right: B(0) };
const cm = { top: 60, bottom: 60, left: 100, right: 100 };

const SHD = {
  header: { fill: "1F4E79", type: ShadingType.CLEAR },
  subHeader: { fill: "D6E4F0", type: ShadingType.CLEAR },
  light: { fill: "F2F7FB", type: ShadingType.CLEAR },
  warn: { fill: "FFF2CC", type: ShadingType.CLEAR },
  green: { fill: "E2EFDA", type: ShadingType.CLEAR },
  red: { fill: "FCE4D6", type: ShadingType.CLEAR },
  blue: { fill: "E8F0FE", type: ShadingType.CLEAR },
  yellow: { fill: "FFF8E1", type: ShadingType.CLEAR },
  orange: { fill: "FFF3E0", type: ShadingType.CLEAR },
};

// ==================== 基础组件 ====================
function T(text, opts = {}) {
  return new TextRun({
    text: text || "",
    size: opts.size || 20,
    font: opts.font || "SimSun",
    color: opts.color || "333333",
    bold: opts.bold,
    italics: opts.italics,
  });
}

function TH(text) {
  return new TextRun({ text, size: 20, font: "SimHei", color: "FFFFFF", bold: true });
}

function empty() { return new Paragraph({ spacing: { before: 80, after: 80 }, children: [] }); }

function h1(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    spacing: { before: 360, after: 200 },
    children: [new TextRun({ text, bold: true, size: 28, font: "SimHei", color: "1F4E79" })]
  });
}

function h2(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_2,
    spacing: { before: 280, after: 160 },
    children: [new TextRun({ text, bold: true, size: 24, font: "SimHei", color: "2E75B6" })]
  });
}

function h3(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_3,
    spacing: { before: 200, after: 120 },
    children: [new TextRun({ text, bold: true, size: 22, font: "SimHei", color: "333333" })]
  });
}

function para(text, opts = {}) {
  return new Paragraph({
    spacing: { before: 80, after: 80, line: 360 },
    indent: opts.indent !== false ? { firstLine: 480 } : undefined,
    alignment: opts.align || AlignmentType.LEFT,
    children: [new TextRun({ text, size: 21, font: "SimSun", color: opts.color || "333333", bold: opts.bold })]
  });
}

function opinion(text, rating) {
  const colors = { positive: "006100", negative: "CC0000", neutral: "1F4E79" };
  return new Paragraph({
    spacing: { before: 160, after: 120, line: 360 },
    children: [
      new TextRun({ text: "■ 尽调意见：", bold: true, size: 21, font: "SimHei", color: colors[rating] || "1F4E79" }),
      new TextRun({ text, size: 21, font: "SimSun", color: "333333" }),
    ]
  });
}

function pageBr() { return new Paragraph({ children: [new PageBreak()] }); }

// ==================== 表格构建器 ====================
function headerCell(text, width) {
  return new TableCell({
    borders: borders(), width: { size: width, type: WidthType.DXA },
    shading: SHD.header, margins: cm, verticalAlign: "center",
    children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [TH(text)] })]
  });
}

function labelCell(text, width, shading) {
  return new TableCell({
    borders: borders(), width: { size: width, type: WidthType.DXA },
    shading: shading || SHD.light, margins: cm, verticalAlign: "center",
    children: [new Paragraph({ children: [T(text, { bold: true })] })]
  });
}

function val(text, width, opts = {}) {
  return new TableCell({
    borders: borders(), width: { size: width, type: WidthType.DXA },
    margins: cm, verticalAlign: "center",
    children: [new Paragraph({
      alignment: opts.center ? AlignmentType.CENTER : AlignmentType.LEFT,
      children: [T(text || "—", { color: opts.color, bold: opts.bold, font: opts.font })]
    })]
  });
}

function infoRow(label, value, lw = 2400, vw = 6960) {
  return new TableRow({ children: [labelCell(label, lw), val(value, vw)] });
}

function fullRow(text, width, shading, opts = {}) {
  return new TableRow({
    children: [new TableCell({
      borders: borders(), width: { size: width, type: WidthType.DXA },
      shading: shading, margins: cm, verticalAlign: "center",
      children: [new Paragraph({
        alignment: opts.center ? AlignmentType.CENTER : AlignmentType.LEFT,
        children: [T(text, { bold: opts.bold !== false, font: opts.font || "SimHei", color: opts.color })]
      })]
    })]
  });
}

function makeTable(headers, rows, colWidths, totalW) {
  return new Table({
    width: { size: totalW || CONTENT_W, type: WidthType.DXA },
    columnWidths: colWidths,
    rows: [new TableRow({ children: headers.map((h, i) => headerCell(h, colWidths[i])) }), ...rows]
  });
}

// ==================== 新增组件：大框和优劣势框 ====================
function bigBox(title, content, color) {
  // color: 'blue'/'green'/'yellow'/'orange'/'red'
  const shadeMap = { blue: SHD.blue, green: SHD.green, yellow: SHD.yellow, orange: SHD.orange, red: SHD.red };
  const borderColor = { blue: "1F4E79", green: "006100", yellow: "996600", orange: "E65100", red: "CC0000" };
  const titleColor = { blue: "1F4E79", green: "006100", yellow: "996600", orange: "E65100", red: "CC0000" };

  const shading = shadeMap[color] || SHD.blue;
  const bColor = borderColor[color] || "1F4E79";
  const tColor = titleColor[color] || "1F4E79";

  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [9360],
    rows: [new TableRow({ children: [new TableCell({
      borders: { top: B(3, bColor), bottom: B(3, bColor), left: B(1, bColor), right: B(1, bColor) },
      width: { size: CONTENT_W, type: WidthType.DXA }, shading: shading, margins: { top: 120, bottom: 120, left: 200, right: 200 },
      children: [
        new Paragraph({ spacing: { before: 40, after: 100 },
          children: [T(title, { bold: true, size: 22, font: "SimHei", color: tColor })]
        }),
        ...(Array.isArray(content) ? content : [new Paragraph({
          spacing: { before: 40, after: 40, line: 340 },
          children: [T(content, { size: 20, font: "SimSun" })]
        })]),
      ]
    })]})]
  });
}

function advantageBox(items, type) {
  // type: 'positive' (绿色) / 'negative' (黄色/橙色)
  const isPos = type === 'positive';
  const color = isPos ? "green" : "orange";
  const title = isPos ? "核心优势" : "主要不足";
  const content = items && items.length > 0
    ? items.map((item, i) => new Paragraph({
        spacing: { before: 40, after: 40, line: 340 },
        children: [T(`${i + 1}. ${item}`, { size: 20, font: "SimSun" })]
      }))
    : [new Paragraph({ spacing: { before: 40, after: 40 }, children: [T("暂无数据", { size: 20 })] })];
  return bigBox(title, content, color);
}

// ==================== 新增：目录页 ====================
function tocPage() {
  const tocItems = [
    ["一、尽调概要", ""],
    ["二、企业主体资格与工商信息", ""],
    ["三、股权结构与实际控制人", ""],
    ["四、公司治理与组织架构", ""],
    ["五、经营情况分析", ""],
    ["六、财务状况分析", ""],
    ["七、信用与风险分析", ""],
    ["八、行业与竞争分析", ""],
    ["九、关联方与关联交易", ""],
    ["十、授信方案建议", ""],
    ["十一、综合结论", ""],
  ];

  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 600, after: 400 },
      children: [new TextRun({ text: "目    录", bold: true, size: 36, font: "SimHei", color: "1F4E79" })]
    }),
    empty(), empty(),
    new Table({
      width: { size: 6000, type: WidthType.DXA }, columnWidths: [4500, 1500],
      rows: tocItems.map(item => new TableRow({ children: [
        new TableCell({
          borders: { top: B(0), bottom: B(1, "CCCCCC"), left: B(0), right: B(0) },
          width: { size: 4500, type: WidthType.DXA }, margins: { top: 60, bottom: 60, left: 200, right: 100 },
          children: [new Paragraph({ children: [T(item[0], { size: 22, font: "SimSun" })] })]
        }),
        new TableCell({
          borders: { top: B(0), bottom: B(1, "CCCCCC"), left: B(0), right: B(0) },
          width: { size: 1500, type: WidthType.DXA }, margins: { top: 60, bottom: 60, left: 100, right: 100 },
          children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [T(item[1] || " ", { size: 20, color: "999999" })] })]
        }),
      ]}))
    }),
    empty(), empty(),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200 },
      children: [new TextRun({ text: "（本报告共十一章，页码由文档系统自动生成）", size: 18, font: "SimSun", color: "999999", italics: true })]
    }),
    pageBr(),
  ];
}

// ==================== 章节生成器 ====================
const sections = {};

// ---- 封面 ----
sections.cover = (data) => [
  empty(), empty(), empty(), empty(),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 600, after: 100 },
    children: [new TextRun({ text: "企 业 合 作 尽 职 调 查 报 告", bold: true, size: 44, font: "SimHei", color: "1F4E79" })]
  }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200, after: 600 },
    children: [new TextRun({ text: "Corporate Cooperation Due Diligence Report", size: 22, font: "Arial", color: "999999", italics: true })]
  }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 400, after: 80 },
    border: { top: { style: BorderStyle.SINGLE, size: 6, color: "1F4E79", space: 8 } }, children: []
  }),
  empty(), empty(),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200, after: 80 },
    children: [new TextRun({ text: `被调查企业：${data.company_name || "待填写"}`, bold: true, size: 28, font: "SimHei", color: "333333" })]
  }),
  empty(), empty(),
  new Table({
    width: { size: 6000, type: WidthType.DXA }, columnWidths: [2000, 4000],
    rows: [
      new TableRow({ children: [
        new TableCell({ borders: noBorders, width: { size: 2000, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [T("尽调日期：", { bold: true, size: 22, font: "SimHei", color: "555555" })] })]
        }),
        new TableCell({ borders: noBorders, width: { size: 4000, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ children: [T(data.report_date || new Date().toISOString().slice(0,10), { size: 22, color: "555555" })] })]
        }),
      ]}),
      new TableRow({ children: [
        new TableCell({ borders: noBorders, width: { size: 2000, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [T("尽调类型：", { bold: true, size: 22, font: "SimHei", color: "555555" })] })]
        }),
        new TableCell({ borders: noBorders, width: { size: 4000, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ children: [T("企业合作尽职调查", { size: 22, color: "555555" })] })]
        }),
      ]}),
      new TableRow({ children: [
        new TableCell({ borders: noBorders, width: { size: 2000, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [T("企业类型：", { bold: true, size: 22, font: "SimHei", color: "555555" })] })]
        }),
        new TableCell({ borders: noBorders, width: { size: 4000, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ children: [T(data.enterprise_type_label || "通用型", { size: 22, color: "555555" })] })]
        }),
      ]}),
      new TableRow({ children: [
        new TableCell({ borders: noBorders, width: { size: 2000, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [T("文档密级：", { bold: true, size: 22, font: "SimHei", color: "555555" })] })]
        }),
        new TableCell({ borders: noBorders, width: { size: 4000, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ children: [T("机密", { size: 22, color: "CC0000", bold: true })] })]
        }),
      ]}),
    ]
  }),
  empty(), empty(), empty(), empty(), empty(),
  new Paragraph({ alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: "（本报告仅供内部合作决策使用，未经授权不得外传）", size: 18, font: "SimSun", color: "999999", italics: true })]
  }),
];

// ==================== 第一章：尽调概要 ====================
sections.chapter1 = (data) => [
  h1("一、尽调概要"),

  h2("1.1 尽调基本信息"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [2400, 2280, 2400, 2280],
    rows: [
      new TableRow({ children: [labelCell("尽调对象", 2400), val(data.company_name, 2280), labelCell("英文名称", 2400), val(data.english_name || "—", 2280)] }),
      new TableRow({ children: [labelCell("统一社会信用代码", 2400), val(data.credit_code, 2280), labelCell("法定代表人", 2400), val(data.legal_person, 2280)] }),
      new TableRow({ children: [labelCell("注册资本", 2400), val(data.registered_capital + (data.paid_capital ? `（实缴${data.paid_capital}）` : ""), 2280), labelCell("成立日期", 2400), val(data.established_date, 2280)] }),
      new TableRow({ children: [labelCell("所属行业", 2400), val(data.industry, 2280), labelCell("企业类型", 2400), val(data.company_type, 2280)] }),
      new TableRow({ children: [labelCell("纳税人资质", 2400), val(data.vat_status || "—", 2280), labelCell("登记状态", 2400), val(data.reg_status || "存续", 2280, { color: "006100" })] }),
      new TableRow({ children: [labelCell("数据截止日", 2400), val(data.report_date || "—", 2280), labelCell("企业规模", 2400), val(data.staff_size || "—", 2280)] }),
    ]
  }),
  empty(),

  h2("1.2 尽调结论摘要"),
  bigBox(
    `综合评级：${data.rating_label || "待评估"}`,
    [
      new Paragraph({ spacing: { before: 40, after: 60 },
        children: [T(data.rating_summary || "综合评级待定", { bold: true, size: 22, font: "SimHei", color: data.rating_color === "green" ? "006100" : "996600" })]
      }),
      new Paragraph({ spacing: { before: 40, after: 40, line: 340 },
        children: [T(data.conclusion_text || "", { size: 20, font: "SimSun" })]
      }),
    ],
    data.rating_color === "green" ? "green" : "yellow"
  ),
  empty(),

  h2("1.3 六维度评估"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [1560, 1560, 1560, 1560, 1560, 1560],
    rows: [
      new TableRow({ children: ["股东背景", "经营稳定性", "盈利能力", "信用记录", "偿债能力", "成长性"].map(t => headerCell(t, 1560)) }),
      new TableRow({ children: [
        val(data.dim_shareholder || data.dim_authenticity || "—", 1560, { center: true, bold: true, color: "1F4E79" }),
        val(data.dim_stability || data.dim_operation || "—", 1560, { center: true, bold: true, color: "006100" }),
        val(data.dim_profitability || data.dim_finance || "—", 1560, { center: true, bold: true, color: "CC0000" }),
        val(data.dim_credit || data.dim_risk || "—", 1560, { center: true, bold: true, color: "006100" }),
        val(data.dim_debt_capacity || data.dim_fit || "—", 1560, { center: true, bold: true, color: "996600" }),
        val(data.dim_growth || "—", 1560, { center: true, bold: true, color: "1F4E79" }),
      ]})
    ]
  }),
  empty(),
  opinion("尽调概要基于多维度数据采集与分析，综合评估结果如上。建议在合作决策中重点关注风险提示事项。", "neutral"),
  pageBr(),
];

// ==================== 第二章：企业主体资格与工商信息 ====================
sections.chapter2 = (data) => [
  h1("二、企业主体资格与工商信息"),

  h2("2.1 工商登记信息"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [2400, 6960],
    rows: [
      infoRow("企业名称", data.company_name),
      infoRow("英文名称", data.english_name || "—"),
      infoRow("统一社会信用代码", data.credit_code),
      infoRow("法定代表人", data.legal_person),
      infoRow("注册资本", `${data.registered_capital}（实缴资本${data.paid_capital || "待核实"}万元）`),
      infoRow("成立日期", data.established_date),
      infoRow("营业期限", data.business_term || "至无固定期限"),
      infoRow("核准日期", data.approval_date || "—"),
      infoRow("登记机关", data.reg_authority),
      infoRow("注册地址", data.reg_address),
      infoRow("纳税人资质", data.vat_status || "—"),
      infoRow("人员规模", `${data.staff_size || "—"}（来源于最新年度报告信息）`),
      infoRow("企业类型", data.company_type),
      infoRow("曾用名", data.former_name || "无"),
      infoRow("登记状态", data.reg_status || "存续"),
    ]
  }),
  empty(),

  h2("2.2 经营范围"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [9360],
    rows: [
      fullRow("许可项目", CONTENT_W, SHD.warn),
      new TableRow({ children: [new TableCell({
        borders: borders(), width: { size: CONTENT_W, type: WidthType.DXA }, margins: cm,
        children: [new Paragraph({
          spacing: { before: 40, after: 40, line: 340 },
          children: [T(data.licensed_items || data.licensed_business_items || "许可项目信息暂未获取", { size: 20, font: "SimSun" })]
        })]
      })]}),
    ]
  }),
  empty(),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [9360],
    rows: [
      fullRow("一般项目", CONTENT_W, SHD.green),
      new TableRow({ children: [new TableCell({
        borders: borders(), width: { size: CONTENT_W, type: WidthType.DXA }, margins: cm,
        children: [new Paragraph({
          spacing: { before: 40, after: 40, line: 340 },
          children: [T(data.general_items || data.general_business_items || data.business_scope || "一般项目信息暂未获取", { size: 20, font: "SimSun" })]
        })]
      })]}),
    ]
  }),
  empty(),

  h2("2.3 经营状态验证"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 3120, 3120],
    rows: [
      new TableRow({ children: [headerCell("验证项目", 3120), headerCell("验证结果", 3120), headerCell("状态", 3120)] }),
      new TableRow({ children: [val("年报公示情况", 3120, { bold: true }), val(data.annual_reports || "正常公示", 3120), val("✓ 正常", 3120, { center: true, color: "006100", bold: true })] }),
      new TableRow({ children: [val("经营异常名录", 3120, { bold: true }), val(data.abnormal_ops || "未列入", 3120), val("✓ 正常", 3120, { center: true, color: "006100", bold: true })] }),
      new TableRow({ children: [val("严重违法失信", 3120, { bold: true }), val(data.serious_violation || "未列入", 3120), val("✓ 正常", 3120, { center: true, color: "006100", bold: true })] }),
      new TableRow({ children: [val("简易注销公告", 3120, { bold: true }), val(data.cancel_announcement || "无", 3120), val("✓ 正常", 3120, { center: true, color: "006100", bold: true })] }),
      new TableRow({ children: [val("参保人数（最新年报）", 3120, { bold: true }), val(data.social_security_count || data.staff_size || "—", 3120), val(data.social_security_count ? "✓ 正常" : "⚠ 待核实", 3120, { center: true, color: data.social_security_count ? "006100" : "996600", bold: true })] }),
    ]
  }),
  empty(),

  h2("2.4 资质许可核查"),
  data.licenses && data.licenses.length > 0
    ? makeTable(["资质/许可名称", "颁发机关", "有效期/状态"], (data.licenses || []).map(l =>
        new TableRow({ children: [val(l.name, 3120, { bold: true }), val(l.issuer, 3120), val(l.status, 3120, { color: "006100" })] })
      ), [3120, 3120, 3120])
    : para("未发现特殊行业资质许可信息，或相关信息暂未获取。"),
  empty(),

  h2("2.5 经营场所核实建议"),
  para(`注册地址：${data.reg_address || "待核实"}`),
  para("建议实地走访核实实际经营场所与注册地址是否一致，确认企业经营活动的真实存在性。"),
  empty(),

  opinion("企业工商登记信息完整，经营状态正常。建议在合作前实地核实经营场所，确保企业真实存在并正常运营。", "neutral"),
  pageBr(),
];

// ==================== 第三章：股权结构与实际控制人 ====================
sections.chapter3 = (data) => [
  h1("三、股权结构与实际控制人"),

  h2("3.1 股权结构"),
  data.shareholders && data.shareholders.length > 0
    ? makeTable(
        ["序号", "股东名称", "持股比例", "认缴出资额", "股东背景", "认缴出资日期"],
        (data.shareholders || []).map((s, i) =>
          new TableRow({ children: [
            val(String(i + 1), 400, { center: true }),
            val(s.name, 1800, { bold: true }),
            val(s.ratio, 1000, { center: true, bold: true, color: parseFloat(s.ratio) > 30 ? "1F4E79" : "333333" }),
            val(s.amount || "—", 1200, { center: true }),
            val(s.background || s.nature || "—", 2000),
            val(s.pay_date || "—", 1560),
          ]})
        ),
        [400, 1800, 1000, 1200, 2000, 1560]
      )
    : para("股东信息暂未获取。"),
  empty(),

  h2("3.2 股权穿透"),
  bigBox(
    "股权穿透分析",
    [
      new Paragraph({ spacing: { before: 40, after: 40 },
        children: [T("股权穿透路径：", { bold: true, font: "SimHei" })]
      }),
      new Paragraph({ spacing: { before: 20, after: 60 },
        children: [T(data.equity_path || "暂无数据", { color: "555555", size: 20 })]
      }),
      new Paragraph({ spacing: { before: 40, after: 40 },
        children: [T(`实际控制人：${data.actual_controller || "待确认"}`, { bold: true, font: "SimHei", color: "CC0000" })]
      }),
      new Paragraph({ spacing: { before: 20, after: 40 },
        children: [T(`企业性质：${data.equity_nature || "待确认"}`, { bold: true, font: "SimHei", color: "1F4E79" })]
      }),
    ],
    "blue"
  ),
  empty(),

  h2("3.3 股东实力分析"),
  h3("3.3.1 控股股东详细分析"),
  para(data.shareholder_background || `控股股东为${data.actual_controller || "待确认"}，建议通过第三方渠道进一步了解其经营状况、信用记录及行业经验。控股股东的财务实力和行业地位是评估企业偿债能力和合作风险的关键因素。`),
  empty(),

  h3("3.3.2 参股股东分析"),
  para(data.minority_shareholder_info || "参股股东信息暂未获取完整，建议通过企业信用报告了解参股股东的背景、信用状况及与控股股东的关联关系。"),
  empty(),

  h2("3.4 股权风险分析"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 3120, 3120],
    rows: [
      new TableRow({ children: [headerCell("风险项", 3120), headerCell("状态", 3120), headerCell("说明", 3120)] }),
      new TableRow({ children: [val("股权冻结", 3120, { bold: true }), val(data.equity_freeze || "未发现", 3120, { center: true, color: "006100" }), val("—", 3120)] }),
      new TableRow({ children: [val("股权质押", 3120, { bold: true }), val(data.equity_pledge || "未发现", 3120, { center: true, color: "006100" }), val("—", 3120)] }),
      new TableRow({ children: [val("资本实缴不足", 3120, { bold: true }), val(data.paid_capital_status || "待核实", 3120, { center: true, color: data.paid_capital_status === "足额" ? "006100" : "996600" }), val(data.paid_capital_note || "—", 3120)] }),
    ]
  }),
  empty(),

  opinion("股权结构" + (data.actual_controller && data.actual_controller !== "数据暂未获取" ? "清晰，实际控制人明确。" : "待进一步核实。") + (data.paid_capital_status !== "足额" ? "需关注资本实缴不足的风险，建议在合作协议中设置相应保护条款。" : "资本结构基本健康。"), data.paid_capital_status === "足额" ? "positive" : "neutral"),
  pageBr(),
];

// ==================== 第四章：公司治理与组织架构 ====================
sections.chapter4 = (data) => [
  h1("四、公司治理与组织架构"),

  h2("4.1 主要人员"),
  data.executives && data.executives.length > 0
    ? makeTable(
        ["序号", "姓名", "职务", "备注"],
        (data.executives || []).map((e, i) =>
          new TableRow({ children: [val(String(i+1), 500, { center: true }), val(e.name, 1200, { bold: true }), val(e.position, 2500), val(e.note || "—", 5160)] })
        ),
        [500, 1200, 2500, 5160]
      )
    : para("主要人员信息暂未获取。"),
  empty(),

  h2("4.2 治理分析"),
  para(data.governance_analysis || data.executive_summary || "治理架构信息暂未获取完整。建议通过访谈了解公司董事会、监事会设置及实际运作情况，评估治理规范性和决策机制的合理性。"),
  empty(),

  h2("4.3 分支机构与对外投资"),
  para(data.branch_info || data.capacity_note || "分支机构与对外投资信息暂未获取。建议通过企业信用报告核实企业分支机构设立情况和对外投资布局。"),
  empty(),

  h2("4.4 合规性审查"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 3120, 3120],
    rows: [
      new TableRow({ children: [headerCell("审查项目", 3120), headerCell("审查结果", 3120), headerCell("风险提示", 3120)] }),
      new TableRow({ children: [val("劳动合规（社保/合同）", 3120, { bold: true }), val(data.labor_compliance || "待核实", 3120), val(data.labor_risk || "—", 3120)] }),
      new TableRow({ children: [val("税务合规（纳税等级）", 3120, { bold: true }), val(data.tax_rating || "待核实", 3120), val(data.tax_risk || "—", 3120)] }),
      new TableRow({ children: [val("环保合规", 3120, { bold: true }), val(data.env_compliance || "待核实", 3120), val(data.env_risk || "—", 3120)] }),
      new TableRow({ children: [val("行业准入资质", 3120, { bold: true }), val(data.entry_license || "待核实", 3120), val(data.entry_risk || "—", 3120)] }),
      new TableRow({ children: [val("数据安全/隐私合规", 3120, { bold: true }), val(data.data_compliance || "待核实", 3120), val(data.data_risk || "—", 3120)] }),
    ]
  }),
  empty(),

  opinion("公司治理架构基本健全，合规性审查未发现重大风险。建议在合作前核实劳动用工、税务等关键合规事项的具体情况。", "neutral"),
  pageBr(),
];

// ==================== 第五章：经营情况分析 ====================
sections.chapter5 = (data) => [
  h1("五、经营情况分析"),

  h2("5.1 主营业务概况"),
  para(data.core_business || `公司成立于${data.established_date || "待核实"}，主要从事${data.industry || "待核实"}领域相关业务。${data.main_business || ""}`),
  empty(),

  h3("(1) 核心业务"),
  para(data.core_business || data.main_business || "核心业务信息暂未获取。建议通过企业访谈了解主营业务构成、收入占比及增长趋势。"),
  empty(),

  h3("(2) 拓展业务"),
  data.extended_businesses && data.extended_businesses.length > 0
    ? makeTable(
        ["序号", "业务板块", "业务内容"],
        (data.extended_businesses || []).map((eb, i) =>
          new TableRow({ children: [
            val(String(i + 1), 500, { center: true }),
            val(eb["板块名称"] || eb.name || "—", 2000, { bold: true }),
            val(eb["业务内容"] || eb.content || "—", 6860),
          ]})
        ),
        [500, 2000, 6860]
      )
    : para("拓展业务信息暂未获取。建议通过企业访谈了解多元化经营布局和新业务发展情况。"),
  empty(),

  h2("5.2 业务规模与市场地位"),
  data.bidding_list && data.bidding_list.length > 0
    ? makeTable(
        ["序号", "项目名称", "中标金额", "中标日期"],
        (data.bidding_list || []).map((b, i) =>
          new TableRow({ children: [
            val(String(i + 1), 500, { center: true }),
            val(b.name || b["项目名称"] || "—", 4000),
            val(b.amount || b["中标金额"] || "—", 2000, { center: true }),
            val(b.date || b["中标日期"] || "—", 1860, { center: true }),
          ]})
        ),
        [500, 4000, 2000, 1860]
      )
    : para("招投标信息暂未获取。建议通过公开渠道查询企业招投标记录，评估其市场竞争力和项目交付经验。"),
  empty(),

  h2("5.3 产能与交付能力"),
  para(data.capacity_note || "产能与交付能力信息暂未获取。建议通过实地考察、客户访谈等方式评估其生产/服务能力和履约记录。"),
  empty(),

  opinion("企业经营业务定位清晰，核心业务与拓展业务具有一定的协同性。建议通过实地走访和客户访谈进一步验证业务规模和交付能力。", "neutral"),
  pageBr(),
];

// ==================== 第六章：财务状况分析 ====================
sections.chapter6 = (data) => [
  h1("六、财务状况分析"),

  h2("6.1 财务数据概览（基于公开信息）"),
  para("注：该企业为非上市企业，未公开披露详细财务报表。以下分析基于公开可获取的间接信息进行判断。"),
  empty(),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 3120, 3120],
    rows: [
      new TableRow({ children: [headerCell("财务指标", 3120), headerCell("判断依据", 3120), headerCell("评估结论", 3120)] }),
      new TableRow({ children: [val("注册资本实缴", 3120, { bold: true }), val(data.paid_capital_info || "—", 3120), val(data.paid_capital_assessment || "—", 3120)] }),
      new TableRow({ children: [val("纳税信用等级", 3120, { bold: true }), val(data.tax_rating || "—", 3120), val(data.tax_assessment || "—", 3120)] }),
      new TableRow({ children: [val("增值税资质", 3120, { bold: true }), val(data.vat_status || "—", 3120), val(data.vat_assessment || "—", 3120)] }),
      new TableRow({ children: [val("社保缴纳人数", 3120, { bold: true }), val(data.social_security_count || "—", 3120), val(data.social_assessment || "—", 3120)] }),
      new TableRow({ children: [val("融资情况", 3120, { bold: true }), val(data.financing_info || "—", 3120), val(data.financing_assessment || "—", 3120)] }),
    ]
  }),
  empty(),

  h2("6.2 股东财务实力（间接判断）"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 3120, 3120],
    rows: [
      new TableRow({ children: [headerCell("评估指标", 3120), headerCell("推断数据/判断依据", 3120), headerCell("评估结论", 3120)] }),
      new TableRow({ children: [val("控股股东营收规模", 3120, { bold: true }), val(data.shareholder_revenue || "待核实", 3120), val(data.shareholder_revenue_assessment || "—", 3120)] }),
      new TableRow({ children: [val("控股股东利润水平", 3120, { bold: true }), val(data.shareholder_profit || "待核实", 3120), val(data.shareholder_profit_assessment || "—", 3120)] }),
      new TableRow({ children: [val("控股股东资产规模", 3120, { bold: true }), val(data.shareholder_assets || "待核实", 3120), val(data.shareholder_assets_assessment || "—", 3120)] }),
      new TableRow({ children: [val("控股股东信用评级", 3120, { bold: true }), val(data.shareholder_credit || "待核实", 3120), val(data.shareholder_credit_assessment || "—", 3120)] }),
    ]
  }),
  empty(),

  h2("6.3 偿债能力评估"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 6240],
    rows: [
      new TableRow({ children: [labelCell("评估维度", 3120, SHD.warn), val("分析说明", 6240, SHD.warn)] }),
      new TableRow({ children: [val("股东支持能力", 3120, { bold: true }), val(data.shareholder_support || "—", 6240)] }),
      new TableRow({ children: [val("资产规模", 3120, { bold: true }), val(data.asset_scale || data.paid_capital_info || "—", 6240)] }),
      new TableRow({ children: [val("现金流稳定性", 3120, { bold: true }), val(data.cashflow_stability || "—", 6240)] }),
      new TableRow({ children: [val("融资渠道", 3120, { bold: true }), val(data.financing_channel || "—", 6240)] }),
      new TableRow({ children: [val("应收账款风险", 3120, { bold: true }), val(data.receivable_risk || "—", 6240)] }),
    ]
  }),
  empty(),

  h2("6.4 财务风险预警"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 6240],
    rows: [
      infoRow("被执行信息", data.execution_info || "未发现"),
      infoRow("欠税记录", data.tax_arrears || "未发现"),
      infoRow("破产重整风险", data.bankruptcy_risk || "未发现"),
      infoRow("对外担保", data.guarantee_info || "未发现"),
    ]
  }),
  empty(),

  opinion("企业财务数据不透明，建议在合作前要求企业提供近三年审计报告或财务报表，以核实真实财务状况。同时关注股东财务实力和偿债能力的评估结果。", "neutral"),
  pageBr(),
];

// ==================== 第七章：信用与风险分析 ====================
sections.chapter7 = (data) => [
  h1("七、信用与风险分析"),

  h2("7.1 风险概览"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [2340, 2340, 2340, 2340],
    rows: [
      new TableRow({ children: [headerCell("风险类别", 2340), headerCell("数量/状态", 2340), headerCell("评估", 2340), headerCell("说明", 2340)] }),
      new TableRow({ children: [val("自身风险", 2340, { bold: true }), val(data.self_risk || "0条", 2340, { center: true }), val(data.self_risk_assessment || "—", 2340), val("—", 2340)] }),
      new TableRow({ children: [val("周边风险", 2340, { bold: true }), val(data.peripheral_risk_count || "—", 2340, { center: true }), val(data.peripheral_assessment || "—", 2340), val("—", 2340)] }),
      new TableRow({ children: [val("历史风险", 2340, { bold: true }), val(data.historical_risk || "—", 2340, { center: true }), val(data.historical_assessment || "—", 2340), val("—", 2340)] }),
      new TableRow({ children: [val("预警提醒", 2340, { bold: true }), val(data.warning_count || "—", 2340, { center: true }), val(data.warning_assessment || "—", 2340), val("—", 2340)] }),
      new TableRow({ children: [val("涉诉关系", 2340, { bold: true }), val(data.lawsuit_relation || "—", 2340, { center: true }), val(data.lawsuit_assessment || "—", 2340), val("—", 2340)] }),
      new TableRow({ children: [val("债务/债权", 2340, { bold: true }), val(data.debt_credit || "—", 2340, { center: true }), val(data.debt_assessment || "—", 2340), val("—", 2340)] }),
      new TableRow({ children: [val("经营纠纷提示", 2340, { bold: true }), val(data.dispute_info || "—", 2340, { center: true }), val(data.dispute_assessment || "—", 2340), val("—", 2340)] }),
    ]
  }),
  empty(),

  h2("7.2 司法信息"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 3120, 3120],
    rows: [
      new TableRow({ children: [headerCell("风险类别", 3120), headerCell("数量/状态", 3120), headerCell("评估", 3120)] }),
      new TableRow({ children: [val("司法案件", 3120, { bold: true }), val(data.judicial_cases || "0条", 3120, { center: true }), val(data.judicial_assessment || "—", 3120)] }),
      new TableRow({ children: [val("失信被执行人", 3120, { bold: true }), val(data.dishonest_info || "未发现", 3120, { center: true, color: "006100" }), val("正常", 3120, { color: "006100" })] }),
      new TableRow({ children: [val("限制高消费", 3120, { bold: true }), val(data.high_limit_info || "未发现", 3120, { center: true, color: "006100" }), val("正常", 3120, { color: "006100" })] }),
      new TableRow({ children: [val("股权冻结", 3120, { bold: true }), val(data.equity_freeze_info || "未发现", 3120, { center: true, color: "006100" }), val("正常", 3120, { color: "006100" })] }),
    ]
  }),
  empty(),

  h2("7.3 风险分析"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [4680, 4680],
    rows: [new TableRow({ children: [
      new TableCell({
        borders: { top: B(3, "006100"), bottom: B(1, "006100"), left: B(1, "006100"), right: B(1, "006100") },
        width: { size: 4680, type: WidthType.DXA }, shading: SHD.green, margins: { top: 100, bottom: 100, left: 150, right: 150 },
        children: [
          new Paragraph({ spacing: { before: 40, after: 80 },
            children: [T("主要优势", { bold: true, size: 20, font: "SimHei", color: "006100" })]
          }),
          new Paragraph({ spacing: { before: 40, after: 40, line: 340 },
            children: [T(data.risk_strengths || data.self_risk_assessment || "未发现明显风险记录", { size: 19, font: "SimSun" })]
          }),
        ]
      }),
      new TableCell({
        borders: { top: B(3, "CC0000"), bottom: B(1, "CC0000"), left: B(1, "CC0000"), right: B(1, "CC0000") },
        width: { size: 4680, type: WidthType.DXA }, shading: SHD.red, margins: { top: 100, bottom: 100, left: 150, right: 150 },
        children: [
          new Paragraph({ spacing: { before: 40, after: 80 },
            children: [T("关注事项", { bold: true, size: 20, font: "SimHei", color: "CC0000" })]
          }),
          new Paragraph({ spacing: { before: 40, after: 40, line: 340 },
            children: [T(data.risk_concerns || "需持续关注司法和经营风险动态", { size: 19, font: "SimSun" })]
          }),
        ]
      }),
    ]})]
  }),
  empty(),

  h2("7.4 行政处罚"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 6240],
    rows: [
      infoRow("行政处罚记录", data.admin_penalty || "未发现"),
      infoRow("环保处罚", data.env_penalty || "未发现"),
      infoRow("税务处罚", data.tax_penalty || "未发现"),
      infoRow("安全生产处罚", data.safety_penalty || "未发现"),
    ]
  }),
  empty(),

  h2("7.5 经营风险"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 6240],
    rows: [
      infoRow("经营异常记录", data.abnormal_ops || "未列入"),
      infoRow("清算信息", data.liquidation_info || "无"),
      infoRow("动产抵押", data.chattel_mortgage || "未发现"),
      infoRow("土地抵押", data.land_mortgage || "未发现"),
    ]
  }),
  empty(),

  opinion("企业整体风险水平" + (data.self_risk && parseInt(data.self_risk) > 0 ? "需重点关注，存在自身风险记录。建议详细核查每条风险的具体内容和影响程度。" : "可控，无重大司法和行政处罚记录。建议持续跟踪风险变化。"), data.self_risk && parseInt(data.self_risk) > 0 ? "negative" : "positive"),
  pageBr(),
];

// ==================== 第八章：行业与竞争分析 ====================
sections.chapter8 = (data) => [
  h1("八、行业与竞争分析"),

  h2("8.1 行业概况"),
  para(data.industry_overview || "行业信息暂未获取。建议结合行业研究报告评估目标行业的市场规模、增长趋势和政策环境。"),
  empty(),

  h2("8.2 竞争优势分析"),
  data.competitive_advantages && data.competitive_advantages.length > 0
    ? makeTable(
        ["竞争优势", "分析说明"],
        (data.competitive_advantages || []).map(ca =>
          new TableRow({ children: [
            val(ca["竞争优势"] || ca.advantage || "—", 3120, { bold: true }),
            val(ca["分析说明"] || ca.analysis || "—", 6240),
          ]})
        ),
        [3120, 6240]
      )
    : para("竞争优势信息暂未获取。建议通过市场调研和竞争对手分析，识别企业在行业中的差异化优势和核心竞争力。"),
  empty(),

  h2("8.3 主要风险"),
  data.competitive_risks && data.competitive_risks.length > 0
    ? makeTable(
        ["风险因素", "分析说明"],
        (data.competitive_risks || []).map(cr =>
          new TableRow({ children: [
            val(cr["风险因素"] || cr.risk || "—", 3120, { bold: true }),
            val(cr["分析说明"] || cr.analysis || "—", 6240),
          ]})
        ),
        [3120, 6240]
      )
    : para("行业风险信息暂未获取。建议结合行业研究报告和宏观政策分析，识别行业面临的主要风险因素。"),
  empty(),

  h2("8.4 行业风险汇总"),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [2400, 6960],
    rows: [
      new TableRow({ children: [headerCell("风险因素", 2400), headerCell("分析说明", 6960)] }),
      new TableRow({ children: [val("政策风险", 2400, { bold: true }), val(data.policy_risk || "—", 6960)] }),
      new TableRow({ children: [val("技术迭代风险", 2400, { bold: true }), val(data.tech_iteration_risk || "—", 6960)] }),
      new TableRow({ children: [val("市场竞争风险", 2400, { bold: true }), val(data.market_competition_risk || "—", 6960)] }),
      new TableRow({ children: [val("周期性波动", 2400, { bold: true }), val(data.cyclical_risk || "—", 6960)] }),
    ]
  }),
  empty(),

  opinion("行业分析是评估合作可持续性的重要维度。企业所处行业竞争格局和发展趋势将直接影响其未来经营表现，建议结合第三方行业研究报告进行深入分析。", "neutral"),
  pageBr(),
];

// ==================== 第九章：关联方与关联交易 ====================
sections.chapter9 = (data) => [
  h1("九、关联方与关联交易"),

  h2("9.1 主要关联方"),
  data.related_parties && data.related_parties.length > 0
    ? makeTable(
        ["关联方名称", "关联关系", "关联类型", "主要业务"],
        (data.related_parties || []).map(rp =>
          new TableRow({ children: [
            val(rp["关联方名称"] || rp.name || "—", 2000, { bold: true }),
            val(rp["关联关系"] || rp.relation || "—", 2000),
            val(rp["关联类型"] || rp.type || "—", 2000),
            val(rp["主要业务"] || rp.business || "—", 3360),
          ]})
        ),
        [2000, 2000, 2000, 3360]
      )
    : para("关联方信息暂未获取。建议通过企业信用报告和股东穿透分析，识别主要关联方及其与企业之间的业务和资金往来关系。"),
  empty(),

  h2("9.2 关联交易分析"),
  para(data.related_transaction_analysis || "关联交易信息暂未获取。建议核查企业关联交易规模、定价公允性及对独立经营能力的影响。重点关注："),
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [9360],
    rows: [
      new TableRow({ children: [val("1. 关联交易规模及占营业收入比重", CONTENT_W, { bold: false })] }),
      new TableRow({ children: [val("2. 关联交易的定价机制是否公允", CONTENT_W, { bold: false })] }),
      new TableRow({ children: [val("3. 关联方资金占用及担保情况", CONTENT_W, { bold: false })] }),
      new TableRow({ children: [val("4. 关联交易对企业独立经营能力的影响", CONTENT_W, { bold: false })] }),
      new TableRow({ children: [val("5. 是否存在通过关联交易进行利益输送的风险", CONTENT_W, { bold: false })] }),
    ]
  }),
  empty(),

  opinion("关联方与关联交易是评估企业独立性和经营真实性的关键维度。建议在合作前深入核查关联交易的合理性、公允性及潜在风险传导路径。", "neutral"),
  pageBr(),
];

// ==================== 第十章：授信方案建议 ====================
sections.chapter10 = (data) => [
  h1("十、授信方案建议"),

  h2("10.1 授信建议"),
  para(data.credit_suggestion || "基于尽职调查结果，建议根据企业实际情况和合作需求，制定合理的授信方案。综合考虑企业主体资质、经营能力、财务状况和风险水平等因素，审慎确定授信额度和条件。"),
  empty(),

  h2("10.2 授信方案要素"),
  data.credit_elements && data.credit_elements.length > 0
    ? new Table({
        width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 6240],
        rows: [
          new TableRow({ children: [headerCell("授信要素", 3120), headerCell("建议方案", 6240)] }),
          ...(data.credit_elements || []).map(ce => new TableRow({ children: [
            val(ce["授信要素"] || ce.element || "—", 3120, { bold: true }),
            val(ce["建议方案"] || ce.suggestion || "—", 6240),
          ]}))
        ]
      })
    : new Table({
        width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [3120, 6240],
        rows: [
          new TableRow({ children: [headerCell("授信要素", 3120), headerCell("建议方案", 6240)] }),
          new TableRow({ children: [val("授信额度", 3120, { bold: true }), val("待根据尽调结果和业务需求确定", 6240)] }),
          new TableRow({ children: [val("授信期限", 3120, { bold: true }), val("建议1年，到期复审", 6240)] }),
          new TableRow({ children: [val("担保方式", 3120, { bold: true }), val("建议信用+保证组合担保", 6240)] }),
          new TableRow({ children: [val("还款方式", 3120, { bold: true }), val("按季度付息，到期还本", 6240)] }),
          new TableRow({ children: [val("资金用途", 3120, { bold: true }), val("限定用于主营业务经营周转", 6240)] }),
          new TableRow({ children: [val("利率水平", 3120, { bold: true }), val("参考同期LPR适当上浮", 6240)] }),
        ]
      }),
  empty(),

  h2("10.3 风险缓释措施"),
  data.risk_mitigation_measures && data.risk_mitigation_measures.length > 0
    ? new Table({
        width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [9360],
        rows: (data.risk_mitigation_measures || []).map((m, i) =>
          new TableRow({ children: [val(`${i + 1}. ${m}`, CONTENT_W, { bold: false })] })
        )
      })
    : new Table({
        width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [9360],
        rows: [
          new TableRow({ children: [val("1. 要求企业提供近三年审计报告或财务报表，核实真实财务状况", CONTENT_W, { bold: false })] }),
          new TableRow({ children: [val("2. 在合作协议中设置合理的付款条件、违约责任和退出机制", CONTENT_W, { bold: false })] }),
          new TableRow({ children: [val("3. 设立定期回访和风险监控机制，及时发现和预警潜在风险", CONTENT_W, { bold: false })] }),
          new TableRow({ children: [val("4. 根据企业履约表现，分阶段释放授信额度", CONTENT_W, { bold: false })] }),
          new TableRow({ children: [val("5. 要求实际控制人或主要股东提供个人连带责任保证", CONTENT_W, { bold: false })] }),
        ]
      }),
  empty(),

  opinion("授信方案建议基于当前尽调结果制定，建议在实际操作中根据进一步获取的企业信息和合作谈判情况进行动态调整。授信期间应持续监控企业风险变化。", "neutral"),
  pageBr(),
];

// ==================== 第十一章：综合结论 ====================
sections.chapter11 = (data) => [
  h1("十一、综合结论"),

  empty(),
  // 综合评估标题框
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [9360],
    rows: [new TableRow({ children: [new TableCell({
      borders: { top: B(3, "1F4E79"), bottom: B(1, "1F4E79"), left: B(1, "1F4E79"), right: B(1, "1F4E79") },
      width: { size: CONTENT_W, type: WidthType.DXA },
      shading: SHD.header, margins: cm,
      children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "合 作 可 行 性 综 合 评 估", bold: true, size: 26, font: "SimHei", color: "FFFFFF" })] })]
    })]})]
  }),
  empty(),

  // 核心优势（绿色大框）
  advantageBox(
    data.core_strengths || [
      "企业工商登记信息完整，经营状态正常，主体资格真实有效",
      "股权结构清晰，实际控制人明确",
      "未发现严重失信、重大行政处罚等负面记录",
      "企业具有一定的经营基础和行业经验",
    ],
    "positive"
  ),
  empty(),

  // 主要不足（黄色大框）
  advantageBox(
    data.core_weaknesses || [
      "企业财务数据未公开，真实财务状况难以准确评估",
      "部分合规事项（劳动用工、税务等）需进一步核实",
      "关联方和关联交易信息不透明，存在潜在关联风险",
      "建议通过实地走访、客户访谈等方式补充验证",
    ],
    "negative"
  ),
  empty(),

  // 最终评级框
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [9360],
    rows: [new TableRow({ children: [new TableCell({
      borders: {
        top: B(4, data.rating_color === "green" ? "006100" : "996600"),
        bottom: B(4, data.rating_color === "green" ? "006100" : "996600"),
        left: B(1, data.rating_color === "green" ? "006100" : "996600"),
        right: B(1, data.rating_color === "green" ? "006100" : "996600"),
      },
      width: { size: CONTENT_W, type: WidthType.DXA }, margins: { top: 150, bottom: 150, left: 200, right: 200 },
      shading: data.rating_color === "green" ? SHD.green : SHD.warn,
      children: [
        new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 80, after: 80 },
          children: [T(data.rating_label || "待评级", { bold: true, size: 28, font: "SimHei", color: data.rating_color === "green" ? "006100" : "996600" })]
        }),
        new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 40, after: 80 },
          children: [T(data.final_conclusion || "建议在充分核实企业信息、落实风险缓释措施的基础上，审慎推进合作。", { size: 22 })]
        }),
      ]
    })]})]
  }),
  empty(), empty(),

  // 签章区（增加审批人）
  new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [4680, 4680],
    rows: [
      new TableRow({ children: [
        new TableCell({ borders: noBorders, width: { size: 4680, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ children: [T("尽调人：_______________", { size: 22 })] })]
        }),
        new TableCell({ borders: noBorders, width: { size: 4680, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [T("日期：_______________", { size: 22 })] })]
        }),
      ]}),
      new TableRow({ children: [
        new TableCell({ borders: noBorders, width: { size: 4680, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ spacing: { before: 200 }, children: [T("复核人：_______________", { size: 22 })] })]
        }),
        new TableCell({ borders: noBorders, width: { size: 4680, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ spacing: { before: 200 }, alignment: AlignmentType.RIGHT, children: [T("日期：_______________", { size: 22 })] })]
        }),
      ]}),
      new TableRow({ children: [
        new TableCell({ borders: noBorders, width: { size: 4680, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ spacing: { before: 200 }, children: [T("审批人：_______________", { size: 22 })] })]
        }),
        new TableCell({ borders: noBorders, width: { size: 4680, type: WidthType.DXA }, margins: cm,
          children: [new Paragraph({ spacing: { before: 200 }, alignment: AlignmentType.RIGHT, children: [T("日期：_______________", { size: 22 })] })]
        }),
      ]}),
    ]
  }),
  empty(), empty(),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "— 本报告完毕 —", size: 18, font: "SimSun", color: "999999", italics: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200 },
    children: [new TextRun({ text: "免责声明：本尽调报告基于公开渠道获取的信息编制，仅供参考。报告中的数据和判断可能存在局限性，建议结合企业提供的内部资料和实地考察进行综合判断。", size: 16, font: "SimSun", color: "999999" })]
  }),
];

// ==================== 模板引擎主入口 ====================
function generateReport(data, enterpriseType = "general") {
  // 企业类型标签映射
  const typeLabels = { general: "通用型", tech: "科技型", trade: "贸易型", manufacture: "制造型", service: "服务型", engineering: "工程型" };
  data.enterprise_type_label = typeLabels[enterpriseType] || "通用型";

  // 根据企业类型调整章节
  const typeConfig = {
    tech: { highlight: [8], skip: [] },
    trade: { highlight: [6], skip: [] },
    manufacture: { highlight: [5, 6], skip: [] },
    service: { highlight: [5, 10], skip: [] },
    engineering: { highlight: [2, 7], skip: [] },
    general: { highlight: [], skip: [] },
  };

  const config = typeConfig[enterpriseType] || typeConfig.general;

  // 构建章节列表（11章）
  const chapterFuncs = [
    sections.chapter1,  // 1. 尽调概要
    sections.chapter2,  // 2. 企业主体资格与工商信息
    sections.chapter3,  // 3. 股权结构与实际控制人
    sections.chapter4,  // 4. 公司治理与组织架构
    sections.chapter5,  // 5. 经营情况分析
    sections.chapter6,  // 6. 财务状况分析
    sections.chapter7,  // 7. 信用与风险分析
    sections.chapter8,  // 8. 行业与竞争分析
    sections.chapter9,  // 9. 关联方与关联交易
    sections.chapter10, // 10. 授信方案建议
    sections.chapter11, // 11. 综合结论
  ];

  // 生成内容
  const allChildren = [];
  // 封面
  allChildren.push(...sections.cover(data));
  // 目录页（封面后）
  allChildren.push(...tocPage());
  // 各章节
  chapterFuncs.forEach((fn, idx) => {
    const chapterNum = idx + 1;
    if (!config.skip.includes(chapterNum)) {
      allChildren.push(...fn(data));
    }
  });

  // 构建文档
  const doc = new Document({
    styles: { default: { document: { run: { font: "SimSun", size: 21 } } } },
    sections: [{
      properties: {
        page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: MARGIN, right: MARGIN, bottom: MARGIN, left: MARGIN } }
      },
      headers: {
        default: new Header({
          children: [new Paragraph({
            alignment: AlignmentType.RIGHT,
            border: { bottom: { style: BorderStyle.SINGLE, size: 2, color: "1F4E79", space: 4 } },
            children: [new TextRun({ text: `${data.company_name || ""} — 企业合作尽职调查报告`, size: 16, font: "SimHei", color: "1F4E79" })]
          })]
        })
      },
      footers: {
        default: new Footer({
          children: [new Paragraph({
            alignment: AlignmentType.CENTER,
            border: { top: { style: BorderStyle.SINGLE, size: 1, color: "CCCCCC", space: 4 } },
            children: [
              new TextRun({ text: "机密文件 · 仅供内部使用 · ", size: 16, font: "SimSun", color: "999999" }),
              new TextRun({ children: [PageNumber.CURRENT], size: 16, font: "SimSun", color: "999999" }),
            ]
          })]
        })
      },
      children: allChildren,
    }]
  });

  return Packer.toBuffer(doc);
}

// ==================== CLI 入口 ====================
if (require.main === module) {
  const args = require("minimist")(process.argv.slice(2));
  const dataFile = args.data;
  const outputFile = args.output || "/workspace/dd-tool/output/report.docx";
  const templateType = args.template || args.type || "general";

  if (!dataFile) {
    console.error("Usage: node report_template_engine.js --data <data.json> --output <output.docx> [--type general|tech|trade|manufacture|service|engineering]");
    process.exit(1);
  }

  const data = JSON.parse(fs.readFileSync(dataFile, "utf-8"));

  generateReport(data, templateType).then(buffer => {
    fs.writeFileSync(outputFile, buffer);
    console.log(JSON.stringify({ status: "success", output: outputFile, size: buffer.length }));
  }).catch(err => {
    console.error(JSON.stringify({ status: "error", message: err.message }));
    process.exit(1);
  });
}

module.exports = { generateReport, sections };

"""
企业合作尽调工具 - FastAPI 后端应用
"""

import json
import logging
import os
import subprocess
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.services.data_collector import collect_due_diligence_data, search_company, DueDiligenceData

# ==================== 配置 ====================

OUTPUT_DIR = Path("/workspace/dd-tool/output")
FRONTEND_DIR = Path("/workspace/dd-tool/frontend")
REPORT_ENGINE = "/workspace/dd-tool/report-templates/report_template_engine.js"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ==================== FastAPI App ====================

app = FastAPI(title="企业合作尽调工具", version="1.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== 内存存储 ====================

# task_id -> {status, progress, company_name, json_path, docx_path, created_at, error}
task_store: Dict[str, dict] = {}


# ==================== 请求/响应模型 ====================

class CompanySearchRequest(BaseModel):
    keyword: str = Field(..., description="企业名称关键词", min_length=1)

class DDStartRequest(BaseModel):
    company_name: str = Field(..., description="企业名称", min_length=1)
    enterprise_type: str = Field(default="general", description="企业类型: general/tech/trade/manufacture/service/engineering")


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    progress: int
    company_name: str
    message: str = ""
    data_completeness: float = 0.0
    created_at: str = ""
    report_data: Optional[dict] = None


# ==================== 路由 ====================

@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0",
        "tasks_count": len(task_store),
    }


@app.post("/api/company/search")
async def company_search(req: CompanySearchRequest):
    """企业搜索 - 根据关键词返回匹配企业列表"""
    if not req.keyword.strip():
        raise HTTPException(status_code=400, detail="关键词不能为空")

    try:
        companies = await search_company(req.keyword.strip())
        return {
            "success": True,
            "keyword": req.keyword,
            "count": len(companies),
            "companies": companies,
        }
    except Exception as e:
        logger.error(f"企业搜索失败: {e}")
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")


@app.post("/api/dd/start")
async def dd_start(req: DDStartRequest):
    """启动尽调 - 采集数据 -> 写JSON -> 调用报告引擎 -> 返回task_id"""
    task_id = str(uuid.uuid4())
    company_name = req.company_name.strip()

    if not company_name:
        raise HTTPException(status_code=400, detail="企业名称不能为空")

    # 初始化任务状态
    task_store[task_id] = {
        "task_id": task_id,
        "status": "processing",
        "progress": 0,
        "company_name": company_name,
        "enterprise_type": req.enterprise_type,
        "json_path": None,
        "docx_path": None,
        "created_at": datetime.now().isoformat(),
        "error": None,
        "data_completeness": 0.0,
    }

    try:
        # 步骤1: 数据采集 (进度 0->60)
        task_store[task_id]["progress"] = 10
        logger.info(f"[{task_id}] 开始数据采集: {company_name}")

        dd_data: DueDiligenceData = await collect_due_diligence_data(company_name)
        task_store[task_id]["progress"] = 60
        task_store[task_id]["data_completeness"] = dd_data.data_completeness

        # 步骤2: 写入JSON文件
        task_store[task_id]["progress"] = 70
        json_path = OUTPUT_DIR / f"{task_id}.json"
        data_dict = dd_data.model_dump()
        # 自定义序列化以保留所有字段（包括空字符串）
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data_dict, f, ensure_ascii=False, indent=2)
        task_store[task_id]["json_path"] = str(json_path)

        # 步骤3: 调用Node.js报告引擎 (进度 70->95)
        task_store[task_id]["progress"] = 75
        output_path = OUTPUT_DIR / f"{task_id}.docx"
        logger.info(f"[{task_id}] 调用报告引擎: {REPORT_ENGINE}")

        result = subprocess.run(
            [
                "node", REPORT_ENGINE,
                "--data", str(json_path),
                "--output", str(output_path),
                "--type", req.enterprise_type,
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            error_msg = result.stderr or "报告引擎执行失败"
            logger.error(f"[{task_id}] 报告引擎错误: {error_msg}")
            task_store[task_id]["status"] = "failed"
            task_store[task_id]["error"] = error_msg
            task_store[task_id]["progress"] = 100
            raise HTTPException(status_code=500, detail=f"报告生成失败: {error_msg}")

        task_store[task_id]["docx_path"] = str(output_path)
        task_store[task_id]["progress"] = 100
        task_store[task_id]["status"] = "completed"
        # 存储报告摘要数据供前端展示
        task_store[task_id]["report_data"] = {
            "company_name": dd_data.company_name,
            "credit_code": dd_data.credit_code,
            "legal_person": dd_data.legal_person,
            "registered_capital": dd_data.registered_capital,
            "paid_capital": dd_data.paid_capital,
            "established_date": dd_data.established_date,
            "reg_status": dd_data.reg_status,
            "company_type": dd_data.company_type,
            "industry": dd_data.industry,
            "staff_size": dd_data.staff_size,
            "reg_authority": dd_data.reg_authority,
            "business_scope": dd_data.business_scope[:200] if dd_data.business_scope else "",
            "rating_label": dd_data.rating_label,
            "rating_color": dd_data.rating_color,
            "rating_summary": dd_data.rating_summary,
            "conclusion_text": dd_data.conclusion_text,
            "data_completeness": dd_data.data_completeness,
            "ip_total": dd_data.ip_total,
            "self_risk": dd_data.self_risk,
            "judicial_cases": dd_data.judicial_cases,
        }
        logger.info(f"[{task_id}] 尽调报告生成完成: {output_path}")

        return {
            "success": True,
            "task_id": task_id,
            "status": "completed",
            "message": "尽调报告已生成",
            "data_completeness": dd_data.data_completeness,
        }

    except HTTPException:
        raise
    except subprocess.TimeoutExpired:
        task_store[task_id]["status"] = "failed"
        task_store[task_id]["error"] = "报告引擎执行超时"
        task_store[task_id]["progress"] = 100
        raise HTTPException(status_code=500, detail="报告引擎执行超时，请稍后重试")
    except Exception as e:
        logger.error(f"[{task_id}] 尽调失败: {e}")
        task_store[task_id]["status"] = "failed"
        task_store[task_id]["error"] = str(e)
        task_store[task_id]["progress"] = 100
        raise HTTPException(status_code=500, detail=f"尽调失败: {str(e)}")


@app.get("/api/dd/{task_id}/status")
async def dd_status(task_id: str):
    """查询尽调任务进度"""
    task = task_store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    return TaskStatusResponse(
        task_id=task["task_id"],
        status=task["status"],
        progress=task["progress"],
        company_name=task["company_name"],
        message=task.get("error") or "",
        data_completeness=task.get("data_completeness", 0.0),
        created_at=task.get("created_at", ""),
        report_data=task.get("report_data"),
    )


@app.get("/api/dd/{task_id}/download")
async def dd_download(task_id: str):
    """下载尽调报告 .docx"""
    task = task_store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task["status"] != "completed":
        raise HTTPException(status_code=400, detail="报告尚未生成完成")

    docx_path = task.get("docx_path")
    if not docx_path or not os.path.exists(docx_path):
        raise HTTPException(status_code=404, detail="报告文件不存在")

    company_name = task["company_name"]
    filename = f"尽调报告_{company_name}_{datetime.now().strftime('%Y%m%d')}.docx"

    return FileResponse(
        path=docx_path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


# ==================== 前端静态文件 ====================

@app.get("/")
async def serve_frontend():
    """前端SPA入口"""
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))
    return HTMLResponse(content="""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>企业合作尽调工具</title>
    <style>
        body { font-family: 'Microsoft YaHei', sans-serif; margin: 0; padding: 40px; background: #f5f7fa; color: #333; }
        .container { max-width: 800px; margin: 0 auto; }
        h1 { color: #1F4E79; text-align: center; }
        .card { background: #fff; border-radius: 8px; padding: 24px; margin: 20px 0; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
        label { display: block; margin-bottom: 8px; font-weight: bold; }
        input, select { width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 4px; font-size: 14px; box-sizing: border-box; }
        button { padding: 10px 24px; background: #1F4E79; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 14px; }
        button:hover { background: #2E75B6; }
        button:disabled { background: #ccc; cursor: not-allowed; }
        .progress-bar { height: 8px; background: #eee; border-radius: 4px; margin: 10px 0; overflow: hidden; }
        .progress-fill { height: 100%; background: #2E75B6; transition: width 0.3s; border-radius: 4px; }
        .status-text { font-size: 13px; color: #666; }
        .result { margin-top: 16px; }
        .error { color: #CC0000; }
        .download-btn { display: inline-block; padding: 10px 24px; background: #006100; color: #fff; text-decoration: none; border-radius: 4px; margin-top: 10px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>企业合作尽职调查工具</h1>
        <div class="card">
            <label>企业名称</label>
            <input type="text" id="companyName" placeholder="请输入企业全称" />
            <label style="margin-top:12px;">企业类型</label>
            <select id="enterpriseType">
                <option value="general">通用型</option>
                <option value="tech">科技型</option>
                <option value="trade">贸易型</option>
                <option value="manufacture">制造型</option>
                <option value="service">服务型</option>
                <option value="engineering">工程型</option>
            </select>
            <button id="startBtn" style="margin-top:16px;" onclick="startDD()">开始尽调</button>
            <div id="progressArea" style="display:none; margin-top:16px;">
                <div class="progress-bar"><div class="progress-fill" id="progressFill" style="width:0%"></div></div>
                <div class="status-text" id="statusText"></div>
                <div class="result" id="resultArea"></div>
            </div>
        </div>
    </div>
    <script>
        async function startDD() {
            const name = document.getElementById('companyName').value.trim();
            if (!name) { alert('请输入企业名称'); return; }
            const type = document.getElementById('enterpriseType').value;
            document.getElementById('startBtn').disabled = true;
            document.getElementById('progressArea').style.display = 'block';
            document.getElementById('statusText').textContent = '正在启动尽调...';
            document.getElementById('resultArea').innerHTML = '';
            try {
                const resp = await fetch('/api/dd/start', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({company_name: name, enterprise_type: type})
                });
                const data = await resp.json();
                if (!resp.ok) { throw new Error(data.detail || '请求失败'); }
                pollStatus(data.task_id);
            } catch(e) {
                document.getElementById('statusText').innerHTML = '<span class="error">错误: ' + e.message + '</span>';
                document.getElementById('startBtn').disabled = false;
            }
        }
        async function pollStatus(taskId) {
            const interval = setInterval(async () => {
                try {
                    const resp = await fetch('/api/dd/' + taskId + '/status');
                    const data = await resp.json();
                    document.getElementById('progressFill').style.width = data.progress + '%';
                    document.getElementById('statusText').textContent =
                        '进度: ' + data.progress + '% | 状态: ' + data.status +
                        ' | 数据完整度: ' + Math.round(data.data_completeness * 100) + '%';
                    if (data.status === 'completed') {
                        clearInterval(interval);
                        document.getElementById('resultArea').innerHTML =
                            '<a class="download-btn" href="/api/dd/' + taskId + '/download">下载尽调报告</a>';
                        document.getElementById('startBtn').disabled = false;
                    } else if (data.status === 'failed') {
                        clearInterval(interval);
                        document.getElementById('statusText').innerHTML =
                            '<span class="error">尽调失败: ' + (data.message || '未知错误') + '</span>';
                        document.getElementById('startBtn').disabled = false;
                    }
                } catch(e) {
                    clearInterval(interval);
                    document.getElementById('startBtn').disabled = false;
                }
            }, 1000);
        }
    </script>
</body>
</html>
""")


# 如果存在前端静态资源目录，挂载静态文件
if FRONTEND_DIR.exists() and any(FRONTEND_DIR.iterdir()):
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


# ==================== 启动入口 ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )

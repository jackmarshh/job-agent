"""FastAPI 入口。"""
import json
import os

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import config, parser, tools
from .agent import analyze, run_agent
from .schemas import AnalyzeRequest, ChatRequest

app = FastAPI(title="面试助手 Agent")


@app.get("/api/place/suggest")
def api_place_suggest(keywords: str):
    if not keywords.strip():
        return {"tips": []}
    try:
        return tools.place_suggest(keywords.strip())
    except Exception as e:
        raise HTTPException(500, detail=f"地址联想失败: {e}")


@app.post("/api/parse/resume")
async def api_parse_resume(file: UploadFile = File(...)):
    content = await file.read()
    try:
        text = parser.parse_resume(file.filename or "", content)
        return {"text": text}
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    except Exception as e:
        raise HTTPException(500, detail=f"解析失败: {e}")


@app.post("/api/analyze")
def api_analyze(req: AnalyzeRequest):
    missing = config.missing_keys()
    if missing:
        raise HTTPException(500, detail=f"缺少环境变量: {', '.join(missing)}")
    if not req.company.strip() or not req.jd.strip() or not req.resume.strip():
        raise HTTPException(400, detail="公司名称、职位 JD、简历均不能为空")
    try:
        return analyze(
            req.company.strip(),
            req.position.strip(),
            req.jd.strip(),
            req.resume.strip(),
            req.expected_salary.strip(),
            req.home_address.strip(),
            req.company_address.strip(),
        )
    except Exception as e:
        raise HTTPException(500, detail=f"分析失败: {e}")


@app.post("/api/agent/chat")
def api_agent_chat(req: ChatRequest):
    missing = config.missing_keys()
    if missing:
        raise HTTPException(500, detail=f"缺少环境变量: {', '.join(missing)}")
    if not req.message.strip():
        raise HTTPException(400, detail="消息不能为空")

    def gen():
        try:
            for event in run_agent(req.message.strip(), req.context, req.history, req.last_report):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


# 静态前端（必须在 API 路由之后挂载，避免吞掉 /api）
frontend_dir = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
if os.path.isdir(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

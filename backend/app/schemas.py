"""请求/响应数据模型。"""
from pydantic import BaseModel


class AnalyzeRequest(BaseModel):
    company: str
    position: str = ""
    jd: str
    resume: str
    expected_salary: str = ""
    home_address: str = ""
    company_address: str = ""


class ChatRequest(BaseModel):
    message: str
    context: dict = {}
    history: list[dict] = []
    last_report: dict | None = None

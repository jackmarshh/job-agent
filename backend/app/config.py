"""配置加载：从 .env 读取各外部服务的 Key。"""
import os
from pathlib import Path

from dotenv import load_dotenv

# 显式指向 backend/.env，避免工作目录不一致导致加载失败
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_ENV_PATH)

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
AMAP_KEY = os.getenv("AMAP_KEY", "")


def missing_keys() -> list[str]:
    """返回缺失的必需 Key。"""
    missing = []
    if not DEEPSEEK_API_KEY:
        missing.append("DEEPSEEK_API_KEY")
    if not TAVILY_API_KEY:
        missing.append("TAVILY_API_KEY")
    if not AMAP_KEY:
        missing.append("AMAP_KEY")
    return missing

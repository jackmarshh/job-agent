"""简历/文件解析：支持 PDF / DOCX / TXT / MD / 图片（OCR）。"""
import io

from docx import Document
from pypdf import PdfReader

_ocr_engine = None
_IMAGE_EXTS = {"png", "jpg", "jpeg", "bmp", "webp", "tif", "tiff"}


def _get_ocr():
    """惰性初始化 RapidOCR 引擎（首次调用时加载模型）。"""
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR

        _ocr_engine = RapidOCR()
    return _ocr_engine


def _parse_pdf(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    parts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            parts.append(text)
    return "\n".join(parts)


def _parse_docx(content: bytes) -> str:
    doc = Document(io.BytesIO(content))
    parts = []
    for p in doc.paragraphs:
        if p.text.strip():
            parts.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _parse_text(content: bytes) -> str:
    return content.decode("utf-8", errors="ignore")


def _parse_image(content: bytes) -> str:
    """OCR 识别图片（截图），按阅读顺序返回文本。"""
    import numpy as np
    from PIL import Image

    img = Image.open(io.BytesIO(content)).convert("RGB")
    result, _ = _get_ocr()(np.asarray(img))
    if not result:
        raise ValueError("未能从图片中识别到文字（图片可能不清晰或文字过小）")
    items = []
    for box, text, _score in result:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        items.append((min(ys), min(xs), text))
    items.sort(key=lambda t: (t[0], t[1]))
    return "\n".join(t[2] for t in items)


def parse_resume(filename: str, content: bytes) -> str:
    """根据扩展名解析文件，返回纯文本。支持 pdf / docx / txt / md / 图片。"""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "pdf":
        text = _parse_pdf(content)
    elif ext == "docx":
        text = _parse_docx(content)
    elif ext in ("txt", "md", "markdown"):
        text = _parse_text(content)
    elif ext in _IMAGE_EXTS:
        text = _parse_image(content)
    else:
        raise ValueError(f"不支持的文件格式：{ext}（支持 pdf / docx / txt / md / 图片）")
    if not text.strip():
        raise ValueError("未能从文件中提取到文本（可能是扫描件、加密文件或图片不清晰）")
    return text.strip()

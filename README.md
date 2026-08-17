# 面试助手 Agent

对话式岗位可行性分析助手。输入目标公司、职位 JD 和你的简历，Agent 会自动联网搜索公司背景与薪资水平、计算通勤、评估岗位匹配度，最终生成一份可行性分析报告。

## 功能特性

- **对话式交互**：自然语言描述需求，支持多轮追问与自由聊天（流式输出）
- **ReAct 自主推理**：LLM 自主决定调用哪些工具、调用几次，并在界面展示「思考 → 工具调用 → 结果」的完整执行轨迹
- **可行性报告**：综合结论 + 评分，覆盖公司背景、岗位匹配度、薪资、通勤四个维度
- **联网搜索**：基于 Tavily 查询公司背景、薪资行情
- **通勤计算**：基于高德地图计算驾车 / 公共交通时长，地址支持输入联想
- **文件解析**：JD 与简历支持上传 PDF / DOCX / TXT / MD，以及图片截图 OCR（中英文识别）
- **意图识别**：自动区分「分析岗位」与「闲聊 / 追问」，闲聊时不会重复触发分析

## 技术栈

- 后端：Python + FastAPI + Uvicorn（SSE 流式）
- 大模型：DeepSeek（OpenAI 兼容接口）
- 联网搜索：Tavily Search API
- 地图：高德地图 Web 服务（地理编码 / 通勤 / 输入提示）
- OCR：RapidOCR（onnxruntime）
- 前端：原生 HTML / CSS / JavaScript

## 目录结构

```
job-agent/
├── backend/
│   ├── app/
│   │   ├── main.py      # FastAPI 入口与路由
│   │   ├── agent.py     # ReAct 循环、意图分流、自由聊天
│   │   ├── tools.py     # 联网搜索 / 通勤计算工具
│   │   ├── llm.py       # DeepSeek 客户端封装（含流式）
│   │   ├── parser.py    # 文件与图片 OCR 解析
│   │   ├── prompts.py   # 各类提示词
│   │   ├── config.py    # 环境变量加载
│   │   └── schemas.py   # 请求 / 响应模型
│   ├── .env.example     # 环境变量样例
│   └── requirements.txt
└── frontend/
    ├── index.html       # 对话界面 + 资料面板
    ├── app.js           # SSE 解析与交互逻辑
    └── style.css        # 样式
```

## 快速开始

### 1. 安装依赖

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# 国内可加镜像：pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入以下密钥：

| 变量 | 说明 |
| --- | --- |
| `DEEPSEEK_API_KEY` | DeepSeek API Key |
| `DEEPSEEK_BASE_URL` | 接口地址，默认 `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | 模型名，默认 `deepseek-chat` |
| `TAVILY_API_KEY` | Tavily 搜索 API Key |
| `AMAP_KEY` | 高德地图 Web 服务 Key |

### 3. 启动

```bash
uvicorn app.main:app --reload
```

打开浏览器访问 http://localhost:8000 即可。

## 使用说明

1. 在左侧「资料面板」填写公司、职位、JD、简历、期望薪资、居住地址、公司地址（可提前填好，也可直接在对话里补充）。
2. JD 和简历支持粘贴文本，或点击「上传文件/截图」上传 PDF / DOCX / TXT / MD / 图片。
3. 在聊天框输入，例如「帮我分析字节跳动的 Go 后端岗位」，Agent 会开始自主推理并生成报告。
4. 报告生成后，可以继续追问（如薪资、通勤、匹配度细节），也可以自由聊天。

## API 概览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/api/agent/chat` | 对话接口，SSE 流式返回 |
| `POST` | `/api/analyze` | 同步分析接口 |
| `POST` | `/api/parse/resume` | 上传文件 / 图片，返回解析文本 |
| `GET` | `/api/place/suggest` | 地址输入联想 |

## License

MIT

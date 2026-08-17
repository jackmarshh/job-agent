"""面试助手 Agent：编排数据采集、匹配度分析、报告生成。"""
import json

from . import llm, prompts, tools


def _extract_position(position: str, jd: str) -> str:
    """职位名为空时，用 JD 首行做兜底。"""
    if position and position.strip():
        return position.strip()
    first_line = jd.strip().split("\n")[0]
    return first_line[:50]


def _format_search(data: dict) -> str:
    if not data:
        return "无数据"
    lines = [f"查询：{data.get('query', '')}"]
    if data.get("answer"):
        lines.append(f"摘要：{data['answer']}")
    for r in data.get("results", []):
        lines.append(f"- {r['title']}：{r['content']}（{r['url']}）")
    return "\n".join(lines)


def _analyze_match(company: str, position: str, jd: str, resume: str) -> dict:
    messages = [
        {"role": "system", "content": prompts.MATCH_SYSTEM},
        {
            "role": "user",
            "content": f"公司：{company}\n职位：{position}\n\n【职位 JD】\n{jd}\n\n【候选人简历】\n{resume}",
        },
    ]
    return llm.chat_json(messages)


def _synthesize(
    company: str,
    position: str,
    expected_salary: str,
    company_info: dict,
    salary_info: dict,
    commute: dict | None,
    match: dict,
) -> dict:
    user = f"""请综合以下信息，生成岗位可行性分析报告。

公司名称：{company}
职位：{position}
候选人期望薪资：{expected_salary or "未提供"}

【公司背景搜索】
{_format_search(company_info)}

【薪资搜索】
{_format_search(salary_info)}

【通勤信息】
{json.dumps(commute, ensure_ascii=False) if commute else "未提供住址，跳过通勤分析"}

【岗位匹配度分析】
{json.dumps(match, ensure_ascii=False)}
"""
    messages = [
        {"role": "system", "content": prompts.REPORT_SYSTEM},
        {"role": "user", "content": user},
    ]
    return llm.chat_json(messages)


def analyze(
    company: str,
    position: str,
    jd: str,
    resume: str,
    expected_salary: str = "",
    home_address: str = "",
    company_address: str = "",
) -> dict:
    """主流程：采集外部数据 -> 匹配度分析 -> 报告汇总。"""
    position = _extract_position(position, jd)

    # 1. 采集外部数据
    company_info = tools.search_web(f"{company} 公司简介 融资 规模 主营业务")
    salary_info = tools.search_web(f"{company} {position} 薪资 待遇 水平")
    commute_dest = company_address.strip() or company
    commute = tools.get_commute(home_address, commute_dest) if home_address.strip() else None

    # 2. 匹配度分析
    match = _analyze_match(company, position, jd, resume)

    # 3. 报告汇总
    return _synthesize(company, position, expected_salary, company_info, salary_info, commute, match)


_PARAM_KEYS = (
    "company",
    "position",
    "jd",
    "resume",
    "expected_salary",
    "home_address",
    "company_address",
)


def extract_params(message: str, context: dict | None = None) -> dict:
    """从用户消息 + 表单上下文抽取分析参数，返回含 missing 和 reply 的字典。"""
    context = context or {}
    messages = [
        {"role": "system", "content": prompts.EXTRACT_SYSTEM},
        {
            "role": "user",
            "content": json.dumps(
                {"message": message, "context": context}, ensure_ascii=False
            ),
        },
    ]
    try:
        info = llm.chat_json(messages)
    except Exception:
        info = {}

    merged = {k: "" for k in _PARAM_KEYS}
    for k in _PARAM_KEYS:
        from_ctx = (context.get(k) or "").strip()
        from_msg = (info.get(k) or "").strip()
        merged[k] = from_msg or from_ctx

    merged["missing"] = [k for k in ("company", "jd", "resume") if not merged[k]]
    merged["reply"] = info.get("reply") or ""
    return merged


def _brief_search(data: dict) -> str:
    if not data:
        return "未获取到结果"
    answer = (data.get("answer") or "").strip()
    if answer:
        return answer[:200]
    n = len(data.get("results", []))
    return f"获取到 {n} 条结果" if n else "未获取到结果"


def run_agent(message: str, context: dict | None = None):
    """Agent 主循环：解析意图 -> 逐步执行 -> 输出报告。生成器逐条产出事件。"""
    context = context or {}
    yield {"type": "message", "content": "收到，我先理解一下你的需求…"}

    info = extract_params(message, context)
    missing = info.get("missing") or []

    if missing:
        reply = info.get("reply") or f"还需要补充：{'、'.join(missing)}"
        yield {"type": "ask", "content": reply, "missing": missing}
        yield {"type": "done"}
        return

    company = info["company"].strip()
    position = _extract_position(info["position"], info["jd"])
    jd = info["jd"].strip()
    resume = info["resume"].strip()
    expected_salary = (info.get("expected_salary") or "").strip()
    home_address = (info.get("home_address") or "").strip()
    company_address = (info.get("company_address") or "").strip()

    yield {"type": "message", "content": f"好的，目标：{company}（{position}）。开始执行分析。"}

    # 1. 公司背景
    yield {"type": "step", "name": "搜索公司背景", "thought": "先了解公司规模、融资、主营业务和口碑。"}
    yield {"type": "tool", "name": "联网搜索", "args": f"{company} 公司简介 融资 规模 主营业务"}
    company_info = tools.search_web(f"{company} 公司简介 融资 规模 主营业务")
    yield {"type": "tool_result", "summary": _brief_search(company_info)}

    # 2. 薪资
    yield {"type": "step", "name": "搜索薪资水平", "thought": "查询该岗位的市场薪资，便于和期望对比。"}
    yield {"type": "tool", "name": "联网搜索", "args": f"{company} {position} 薪资 待遇 水平"}
    salary_info = tools.search_web(f"{company} {position} 薪资 待遇 水平")
    yield {"type": "tool_result", "summary": _brief_search(salary_info)}

    # 3. 通勤
    commute = None
    if home_address:
        dest = company_address or company
        yield {"type": "step", "name": "计算通勤", "thought": f"计算从「{home_address}」到「{dest}」的通勤时长。"}
        yield {"type": "tool", "name": "高德地图", "args": f"{home_address} -> {dest}"}
        commute = tools.get_commute(home_address, dest)
        summary = "；".join(
            f"{r['mode']} {r['duration']}（{r['distance']}）"
            for r in (commute or {}).get("routes", [])
        )
        yield {"type": "tool_result", "summary": summary or (commute or {}).get("error", "未获取到通勤")}
    else:
        yield {"type": "message", "content": "未提供居住地址，跳过通勤分析。"}

    # 4. 匹配度
    yield {"type": "step", "name": "分析岗位匹配度", "thought": "对比 JD 与简历，评估技能匹配与差距。"}
    yield {"type": "tool", "name": "LLM 分析", "args": "岗位匹配度评估"}
    match = _analyze_match(company, position, jd, resume)
    yield {"type": "tool_result", "summary": f"匹配度 {match.get('match_score', '—')} 分"}

    # 5. 报告
    yield {"type": "step", "name": "生成可行性报告", "thought": "综合所有信息，给出最终结论。"}
    report = _synthesize(company, position, expected_salary, company_info, salary_info, commute, match)
    yield {"type": "report", "data": report}
    yield {"type": "done"}


_REACT_MAX_ROUNDS = 6


def _brief_observation(action: str, data: dict) -> str:
    if action == "search_web":
        return _brief_search(data)
    if action == "get_commute":
        routes = (data or {}).get("routes") or []
        if routes:
            return "；".join(f"{r['mode']} {r['duration']}（{r['distance']}）" for r in routes)
        return (data or {}).get("error", "未获取到通勤")
    return ""


def run_react_agent(message: str, context: dict | None = None):
    """真正的 ReAct 循环：LLM 自主决定调用工具，逐步收集信息并输出报告。"""
    context = context or {}
    yield {"type": "message", "content": "收到，我先理解一下你的需求…"}

    info = extract_params(message, context)
    missing = info.get("missing") or []
    if missing:
        reply = info.get("reply") or f"还需要补充：{'、'.join(missing)}"
        yield {"type": "ask", "content": reply, "missing": missing}
        yield {"type": "done"}
        return

    company = info["company"].strip()
    position = _extract_position(info["position"], info["jd"])
    jd = info["jd"].strip()
    resume = info["resume"].strip()
    expected_salary = (info.get("expected_salary") or "").strip()
    home_address = (info.get("home_address") or "").strip()
    company_address = (info.get("company_address") or "").strip()

    user_prompt = f"""请分析以下岗位的可行性。

公司：{company}
职位：{position}
候选人期望薪资：{expected_salary or "未提供"}
居住地址：{home_address or "未提供"}
公司地址：{company_address or "未提供"}

【职位 JD】
{jd}

【候选人简历】
{resume}
"""
    messages = [
        {"role": "system", "content": prompts.REACT_SYSTEM},
        {"role": "user", "content": user_prompt},
    ]

    yield {"type": "message", "content": f"好的，目标：{company}（{position}）。开始自主推理分析。"}

    for _ in range(_REACT_MAX_ROUNDS):
        try:
            resp = llm.chat_json(messages)
        except Exception as e:
            yield {"type": "error", "content": f"模型调用失败: {e}"}
            yield {"type": "done"}
            return

        thought = resp.get("thought", "")
        yield {"type": "thought", "content": thought}

        if "final_answer" in resp:
            yield {"type": "report", "data": resp["final_answer"]}
            yield {"type": "done"}
            return

        action = resp.get("action")
        action_input = resp.get("action_input") or {}
        if not action:
            yield {"type": "error", "content": "模型未给出有效动作"}
            yield {"type": "done"}
            return

        yield {"type": "tool", "name": action, "args": json.dumps(action_input, ensure_ascii=False)}
        try:
            observation = tools.call_tool(action, action_input)
        except Exception as e:
            observation = {"error": str(e)}
        yield {"type": "tool_result", "summary": _brief_observation(action, observation) or "完成"}

        messages.append({"role": "assistant", "content": json.dumps(resp, ensure_ascii=False)})
        messages.append(
            {
                "role": "user",
                "content": f"工具 {action} 的返回结果：\n{json.dumps(observation, ensure_ascii=False)}",
            }
        )

    yield {"type": "error", "content": "达到最大推理轮次，仍未生成报告"}
    yield {"type": "done"}


def _detect_intent(message: str, history: list[dict] | None, last_report: dict | None) -> str:
    """判断用户意图：analyze（分析岗位）还是 chat（闲聊/追问）。"""
    has_report = bool(last_report)
    messages = [
        {"role": "system", "content": prompts.INTENT_SYSTEM},
        {
            "role": "user",
            "content": json.dumps(
                {"message": message, "has_last_report": has_report}, ensure_ascii=False
            ),
        },
    ]
    try:
        intent = (llm.chat_json(messages).get("intent") or "").strip().lower()
    except Exception:
        intent = ""
    return intent if intent in ("analyze", "chat") else ("chat" if has_report else "analyze")


def run_chat(
    message: str,
    context: dict | None = None,
    history: list[dict] | None = None,
    last_report: dict | None = None,
):
    """自由聊天/追问：基于历史对话与上一份报告自然地回答。"""
    context = context or {}
    messages = [{"role": "system", "content": prompts.CHAT_SYSTEM}]

    if last_report:
        summary = {
            "conclusion": last_report.get("conclusion"),
            "overall_score": last_report.get("overall_score"),
            "summary": last_report.get("summary"),
            "company_info": last_report.get("company_info"),
            "match": last_report.get("match"),
            "salary": last_report.get("salary"),
            "commute": last_report.get("commute"),
        }
        messages.append(
            {"role": "user", "content": "【上一份岗位分析报告】\n" + json.dumps(summary, ensure_ascii=False)}
        )
        messages.append({"role": "assistant", "content": "好的，我已了解这份报告。"})

    for h in (history or [])[-8:]:
        role = h.get("role")
        content = (h.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:400]})

    messages.append({"role": "user", "content": message})

    yield {"type": "chat_start"}
    full = ""
    try:
        for delta in llm.chat_stream(messages):
            full += delta
            yield {"type": "chat_delta", "content": delta}
    except Exception as e:
        full = f"抱歉，出错了：{e}"
        yield {"type": "chat_delta", "content": full}

    yield {"type": "chat_end", "content": full}
    yield {"type": "done"}


def run_agent(
    message: str,
    context: dict | None = None,
    history: list[dict] | None = None,
    last_report: dict | None = None,
):
    """顶层路由：先识别意图，闲聊/追问走自由聊天，分析岗位走 ReAct。"""
    context = context or {}
    history = history or []

    intent = _detect_intent(message, history, last_report)
    if intent == "chat":
        yield from run_chat(message, context, history, last_report)
    else:
        yield from run_react_agent(message, context)

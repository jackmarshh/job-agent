"""外部数据工具：Tavily 联网搜索 + 高德地图通勤计算。"""
import httpx

from . import config


def search_web(query: str, max_results: int = 5) -> dict:
    """调用 Tavily 搜索，返回摘要与结果列表。"""
    resp = httpx.post(
        "https://api.tavily.com/search",
        json={
            "api_key": config.TAVILY_API_KEY,
            "query": query,
            "max_results": max_results,
            "search_depth": "basic",
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    results = [
        {
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "content": (item.get("content") or "")[:800],
        }
        for item in data.get("results", [])
    ]
    return {"query": query, "answer": data.get("answer", ""), "results": results}


def place_suggest(keywords: str, city: str = "") -> dict:
    """高德输入提示：根据关键词返回地址联想列表。"""
    resp = httpx.get(
        "https://restapi.amap.com/v3/assistant/inputtips",
        params={"keywords": keywords, "key": config.AMAP_KEY, "city": city},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    tips = [
        {
            "name": t.get("name", ""),
            "district": t.get("district", ""),
            "address": t.get("address", ""),
            "location": t.get("location", ""),
        }
        for t in data.get("tips", [])
    ]
    return {"tips": tips}


def _geocode(address: str) -> tuple[float, float] | None:
    """地址转经纬度。"""
    resp = httpx.get(
        "https://restapi.amap.com/v3/geocode/geo",
        params={"address": address, "key": config.AMAP_KEY},
        timeout=15,
    )
    resp.raise_for_status()
    geocodes = (resp.json().get("geocodes") or [])
    if not geocodes:
        return None
    lng, lat = geocodes[0].get("location", "").split(",")
    return float(lng), float(lat)


def _format_duration(seconds: int) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}小时{m}分钟" if h else f"{m}分钟"


def get_commute(origin: str, destination: str) -> dict:
    """计算两点之间的驾车与公共交通通勤时长。"""
    origin_loc = _geocode(origin)
    dest_loc = _geocode(destination)
    if not origin_loc or not dest_loc:
        return {"error": "地址解析失败，请检查住址和公司地址"}

    result = {"origin": origin, "destination": destination, "routes": []}
    origin_str = f"{origin_loc[0]},{origin_loc[1]}"
    dest_str = f"{dest_loc[0]},{dest_loc[1]}"

    # 驾车
    try:
        driving = httpx.get(
            "https://restapi.amap.com/v3/direction/driving",
            params={
                "origin": origin_str,
                "destination": dest_str,
                "key": config.AMAP_KEY,
                "extensions": "base",
            },
            timeout=15,
        ).json()
        if driving.get("status") == "1":
            path = driving["route"]["paths"][0]
            result["routes"].append({
                "mode": "驾车",
                "duration": _format_duration(path["duration"]),
                "distance": f"{int(path['distance']) / 1000:.1f}公里",
            })
    except Exception:
        pass

    # 公共交通
    try:
        transit = httpx.get(
            "https://restapi.amap.com/v3/direction/transit/integrated",
            params={
                "origin": origin_str,
                "destination": dest_str,
                "key": config.AMAP_KEY,
            },
            timeout=15,
        ).json()
        if transit.get("status") == "1":
            path = transit["route"]["transits"][0]
            result["routes"].append({
                "mode": "公共交通",
                "duration": _format_duration(path["duration"]),
                "distance": f"{int(path.get('distance', 0)) / 1000:.1f}公里",
            })
    except Exception:
        pass

    if not result["routes"]:
        result["error"] = "未能获取通勤路线"
    return result


def call_tool(name: str, args: dict) -> dict:
    """根据工具名分发调用（供 ReAct Agent 使用）。"""
    if name == "search_web":
        return search_web((args.get("query") or "").strip())
    if name == "get_commute":
        return get_commute(
            (args.get("origin") or "").strip(),
            (args.get("destination") or "").strip(),
        )
    return {"error": f"未知工具：{name}"}

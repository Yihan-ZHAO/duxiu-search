#!/usr/bin/env python3
"""读秀一键检索：解析入口 → 连接或启动专用 Chrome → 提交一次检索 → 抽取结果 → 输出 JSON（含知识卡片）。

只做一次检索，不翻页、不重试、不下载；不读取、不保存任何账号、密码或 Cookie。
退出码：0 成功（含无结果），3 需要用户登录，4 被读秀拦截或要求验证码，1 其他错误。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from cdp_lite import WS  # noqa: E402
from format_card import render_card, validate  # noqa: E402
from resolve_duxiu_entry import ResolveError, resolve  # noqa: E402

DEFAULT_PORT = 9334
DEFAULT_PROFILE = Path(os.environ.get("USERPROFILE") or str(Path.home())) / ".workbuddy" / "duxiu-chrome"
CHROME_CANDIDATES = [
    os.environ.get("CHROME_PATH", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
BLOCK_WORDS = ("验证码的次数过多", "异常访问", "请稍后再试")
CONTROL_WORDS = {
    "借阅", "文献传递", "收藏", "试读", "下载", "阅读", "购买", "版权", "更多", "收起",
    "展开", "分享", "加入", "书签", "引用", "导出", "笔记", "查看", "免费", "在线试读", "馆藏",
}

SNAPSHOT_JS = (
    "JSON.stringify({href: location.href, title: document.title, ready: document.readyState, "
    "text: (document.body ? document.body.innerText : '').slice(0, 3000)})"
)

EXTRACT_JS = r"""(function(){
  function clean(s){return (s||'').replace(/\s+/g,' ').trim();}
  var body = document.body ? document.body.innerText : '';
  var out = {href: location.href, title: document.title, total: 0, items: [],
    noResult: /(没有找到|未找到|无结果|没有相关|抱歉)/.test(body.slice(0,3000)),
    head: clean(body).slice(0,400)};
  var links=[].slice.call(document.querySelectorAll('a[href]'));
  var seen={};
  for (var i=0;i<links.length;i++){
    var a=links[i], h=a.href||'';
    if(!/(dxNumber=|dxid=|bookDetail|duxiu\.com\/[^"']*book)/i.test(h)) continue;
    if(/\.(jpg|jpeg|png|gif|css|js|pdf)(\?|$)/i.test(h)) continue;
    var m=h.match(/[?&](?:dxNumber|dxid|DXID)=([^&#]+)/);
    var key=m?m[1]:h;
    if(seen[key]) continue;
    var title=clean(a.innerText||a.getAttribute('title')||'');
    if(title.length<2) continue;
    var box=a;
    for(var d=0; d<4 && box.parentElement; d++){
      var p=box.parentElement;
      if(clean(p.innerText||'').length>1500) break;
      box=p;
    }
    seen[key]=1; out.total++;
    if(out.items.length<12){
      out.items.push({title:title.slice(0,150), link:h, text:clean(box.innerText||'').slice(0,600)});
    }
  }
  return JSON.stringify(out);
})()"""


class RunError(RuntimeError):
    """主流程错误，消息直接面向用户。"""


def _http_json(port: int, path: str, method: str = "GET", timeout: float = 8) -> dict:
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def chrome_version(port: int) -> dict | None:
    try:
        return _http_json(port, "/json/version", timeout=3)
    except Exception:
        return None


def find_chrome() -> str | None:
    for candidate in CHROME_CANDIDATES:
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def ensure_chrome(port: int, profile: Path) -> dict:
    ver = chrome_version(port)
    if ver:
        return {"launched": False, "browser": ver.get("Browser", "")}
    exe = find_chrome()
    if not exe:
        raise RunError("没找到 Chrome 或 Edge 浏览器，无法打开读秀检索窗口。")
    profile.mkdir(parents=True, exist_ok=True)
    args = [
        exe,
        f"--user-data-dir={profile}",
        f"--remote-debugging-port={port}",
        "--remote-allow-origins=*",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1280,900",
        "about:blank",
    ]
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    end = time.time() + 30
    while time.time() < end:
        time.sleep(0.4)
        ver = chrome_version(port)
        if ver:
            return {"launched": True, "browser": ver.get("Browser", "")}
    raise RunError("Chrome 窗口没有打开调试端口；如果专用 Chrome 已经开着，请先关掉它再重试。")


def get_page(port: int) -> dict:
    pages = [t for t in _http_json(port, "/json/list") if t.get("type") == "page"]
    if pages:
        return pages[0]
    return _http_json(port, "/json/new?" + urllib.parse.quote("about:blank", safe=""), method="PUT", timeout=10)


def eval_js(ws: WS, expr: str, timeout: float = 12):
    res = ws.call("Runtime.evaluate", {"expression": expr, "returnByValue": True}, timeout=timeout)
    if res.get("exceptionDetails"):
        raise RuntimeError("页面脚本执行失败")
    return res.get("result", {}).get("value")


def snap(ws: WS) -> dict:
    raw = eval_js(ws, SNAPSHOT_JS)
    if not raw:
        return {"href": "", "title": "", "ready": "", "text": ""}
    return json.loads(raw)


def navigate(ws: WS, url: str) -> None:
    ws.call("Page.enable")
    ws.call("Page.navigate", {"url": url})


def wait_loaded(ws: WS, timeout: float) -> dict:
    end = time.time() + timeout
    last: dict = {}
    stable = 0
    while time.time() < end:
        time.sleep(0.4)
        try:
            s = snap(ws)
        except Exception:
            continue
        if not s.get("href") or s["href"] == "about:blank":
            continue
        last = s
        if s.get("ready") == "complete":
            stable += 1
            if stable >= 2:
                return s
        else:
            stable = 0
    return last


def is_blocked(s: dict) -> bool:
    text = s.get("text") or ""
    return any(word in text for word in BLOCK_WORDS)


def classify(s: dict) -> str:
    href = (s.get("href") or "").lower()
    title = s.get("title") or ""
    if is_blocked(s):
        return "blocked"
    if "verify" in href or "验证码" in title:
        return "captcha"
    if "antispider" in href:
        return "blocked"
    if "sso/login" in href or "账号登录" in title or "统一身份认证" in title:
        return "needs_login"
    if "duxiu.com" in href and "/login" in href:
        return "duxiu_login"
    return "page"


def grab(text: str, label_re: str) -> str:
    m = re.search(r"(?:" + label_re + r")\s*[：:]\s*", text)
    if not m:
        return ""
    rest = text[m.end():]
    nxt = re.search(
        r"\s*(?:作\s*者|出\s*版\s*社|出版日期|出版时间|出版年|页\s*数|ISBN|分\s*类\s*号|索\s*书\s*号|定\s*价|摘\s*要|简\s*介)\s*[：:]",
        rest,
    )
    val = rest[: nxt.start()] if nxt else rest
    val = val.strip().strip("|·").strip()[:40]
    parts = val.split()
    return parts[0][:40] if parts else ""


def derive_snippet(text: str, title: str) -> str:
    t = text.replace(title, " ")
    t = re.sub(
        r"(?:作\s*者|出\s*版\s*社|出版日期|出版时间|出版年|页\s*数|ISBN|分\s*类\s*号|索\s*书\s*号|定\s*价)\s*[：:]\s*\S+",
        " ",
        t,
    )
    tokens = [w for w in t.split() if w not in CONTROL_WORDS]
    cleaned = " ".join(tokens)
    cleaned = re.sub(r"[\.\-_—·|]+", " ", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned[:50] if len(cleaned) >= 12 else ""


def parse_items(raw_items: list[dict], limit: int) -> list[dict]:
    hits: list[dict] = []
    for item in raw_items[:limit]:
        text = item.get("text") or ""
        title = (item.get("title") or "").strip()
        if not title:
            continue
        author = grab(text, r"作\s*者")
        publisher = grab(text, r"出\s*版\s*社")
        year = ""
        year_raw = grab(text, r"出版(?:日期|时间|年)")
        ym = re.search(r"(?:19|20)\d{2}", year_raw)
        if ym:
            year = ym.group(0)
        page = grab(text, r"页\s*数")
        if page.isdigit():
            page = f"全书{page}页"
        if not page:
            pm = re.search(r"第\s*\d+\s*页", text)
            page = pm.group(0) if pm else ""
        snippet = derive_snippet(text, title)
        hits.append(
            {
                "title": title,
                "author": author,
                "publisher": publisher,
                "year": year,
                "page": page,
                "evidence": "试读原文" if snippet else "书目信息",
                "link": item.get("link") or "",
                "snippet": snippet,
            }
        )
    return hits


def build_card(query: str, mode: str, hits: list[dict]) -> str:
    points = []
    for hit in hits:
        if hit.get("snippet"):
            points.append(
                {
                    "text": hit["snippet"],
                    "source_title": hit["title"],
                    "page": hit.get("page") or "",
                    "evidence": "试读原文",
                    "link": hit.get("link") or "",
                }
            )
    gaps = []
    if not hits:
        gaps.append("未检索到匹配条目。")
    else:
        if len(points) < len(hits):
            gaps.append("部分条目只取到题录信息，没有取得正文片段。")
        gaps.append("要点与书目字段由脚本从读秀结果页可见文字抽取，未逐条点开核对；引用前请点开原条目核对。")
    data = {
        "query": query,
        "searched_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "scope_note": "图书" if mode == "book" else "知识",
        "hits": hits,
        "points": points,
        "gaps": gaps,
    }
    problems = validate(data)
    if problems:
        raise RunError("卡片字段校验失败：" + "；".join(problems))
    return render_card(data)


def emit(payload: dict, code: int) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return code


def run(args: argparse.Namespace) -> int:
    t0 = time.time()
    query = args.query.strip()
    if len(query) < 2:
        return emit({"status": "error", "message": "检索词太短，至少 2 个字符。"}, 1)
    mode = args.mode
    base_out = {"query": query, "mode": mode}

    try:
        entry = resolve("https://www.fjlib.net/aissp/search/api/v2/external", 20.0)
    except ResolveError as exc:
        return emit({**base_out, "status": "error", "message": f"解析读秀入口失败：{exc}"}, 1)

    try:
        info = ensure_chrome(args.port, Path(args.profile).expanduser())
        page = get_page(args.port)
    except RunError as exc:
        return emit({**base_out, "status": "error", "message": str(exc)}, 1)
    except Exception as exc:  # noqa: BLE001
        return emit({**base_out, "status": "error", "message": f"连接专用 Chrome 失败：{exc}"}, 1)

    ws = WS(page["webSocketDebuggerUrl"])
    try:
        navigate(ws, entry["url"])
        s = wait_loaded(ws, args.timeout)
        state = classify(s)
        if state == "blocked":
            return emit(
                {
                    **base_out,
                    "status": "blocked",
                    "message": f"读秀提示：{' '.join((s.get('text') or '').split())[:300]}",
                    "url": s.get("href", ""),
                },
                4,
            )
        if state == "captcha":
            return emit(
                {
                    **base_out,
                    "status": "captcha",
                    "message": "读秀要求输入验证码，页面已停在验证页。",
                    "url": s.get("href", ""),
                },
                4,
            )
        if state == "needs_login":
            return emit(
                {
                    **base_out,
                    "status": "needs_login",
                    "message": "读秀入口跳到了福建省图书馆登录页，请在已打开的专用 Chrome 窗口里登录。",
                    "url": s.get("href", ""),
                },
                3,
            )
        if state == "duxiu_login":
            return emit(
                {
                    **base_out,
                    "status": "error",
                    "message": "停在了读秀自己的登录页，读者证可能没有远程访问权限。",
                    "url": s.get("href", ""),
                },
                1,
            )
        if not s.get("href") or s.get("ready") != "complete":
            return emit({**base_out, "status": "error", "message": "读秀页面加载超时。", "url": s.get("href", "")}, 1)

        base = s["href"]
        if not base.endswith("/"):
            base = base.rsplit("/", 1)[0] + "/"
        q = urllib.parse.quote(query, safe="")
        if mode == "book":
            search_url = base + "gosearch.jsp?channel=search&ecode=utf-8&exp=0&sw=" + q
        else:
            search_url = base + "goqw.jsp?channel=goqw.jsp&ecode=utf-8&exp=0&sw=" + q

        navigate(ws, search_url)

        end = time.time() + max(args.timeout, 20)
        result: dict = {}
        while time.time() < end:
            time.sleep(0.8)
            try:
                raw = eval_js(ws, EXTRACT_JS, timeout=12)
                result = json.loads(raw) if raw else {}
            except Exception:
                continue
            if result.get("href", "").find("about:blank") >= 0:
                continue
            head = result.get("head") or ""
            if any(word in head for word in BLOCK_WORDS):
                break
            if result.get("items") or result.get("noResult"):
                break

        head = result.get("head") or ""
        href = result.get("href") or ""
        if any(word in head for word in BLOCK_WORDS) or "antispider" in href.lower():
            return emit(
                {
                    **base_out,
                    "status": "blocked",
                    "message": f"读秀提示：{head[:300]}",
                    "url": href,
                },
                4,
            )
        if "verify" in href.lower():
            return emit({"query": query, "mode": mode, "status": "captcha", "message": "读秀要求输入验证码。", "url": href}, 4)

        items = result.get("items") or []
        if not items and not result.get("noResult"):
            return emit(
                {
                    **base_out,
                    "status": "error",
                    "message": f"结果页已打开，但脚本没有识别到条目（页面结构可能改版）。页面开头：{head[:160]}",
                    "url": href,
                },
                1,
            )

        hits = parse_items(items, args.limit)
        card = build_card(query, mode, hits)
        status = "ok" if hits else "no_results"
        return emit(
            {
                **base_out,
                "status": status,
                "items": len(hits),
                "elapsed_sec": round(time.time() - t0, 1),
                "launched_chrome": info.get("launched"),
                "url": href,
                "card": card,
            },
            0,
        )
    finally:
        ws.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="读秀一键检索：提交一次检索并输出带出处的知识卡片 JSON")
    parser.add_argument("--query", required=True, help="检索词，原样使用")
    parser.add_argument("--mode", choices=("knowledge", "book"), default="knowledge", help="knowledge=知识（默认），book=图书")
    parser.add_argument("--limit", type=int, default=5, help="最多取前几条，默认 5，最多 12")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"专用 Chrome 调试端口，默认 {DEFAULT_PORT}")
    parser.add_argument("--profile", default=str(DEFAULT_PROFILE), help="专用 Chrome 配置目录")
    parser.add_argument("--timeout", type=float, default=40.0, help="页面等待超时秒数，默认 40")
    args = parser.parse_args()
    args.limit = max(1, min(12, args.limit))
    if args.timeout <= 0:
        return emit({"status": "error", "message": "--timeout 必须大于 0"}, 1)
    try:
        return run(args)
    except Exception as exc:  # noqa: BLE001
        return emit({"status": "error", "message": f"运行出错：{type(exc).__name__}: {exc}"}, 1)


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""用普通 HTTPS 请求查询福建省图书馆数字资源列表接口，解析读秀当前的“用户访问”入口链接。

不打开浏览器、不登录、不修改任何本地或远端状态；只读取接口返回并输出入口链接。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from html import unescape
from urllib.parse import urlparse

API_URL = "https://www.fjlib.net/aissp/search/api/v2/external"
SITE_ID = "ff8080819cae4252019cae51c70b0000"
TARGET_TITLE = "读秀中文学术搜索"
ALLOWED_HOST_SUFFIX = ".fjlib.net"
ALLOWED_HOSTS = {"fjlib.net"}
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Content-Type": "application/json",
    "Referer": "https://www.fjlib.net/zy/szzy/",
    "Origin": "https://www.fjlib.net",
}


class ResolveError(RuntimeError):
    """入口解析失败，消息直接面向用户。"""


def _plain(value: object) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _query_params(keyword: str) -> dict:
    return {
        "apiName": "st_gwznzx",
        "siteId": SITE_ID,
        "keyword": keyword,
        "relevanceType": "all",
        "sortField": "docreltime desc",
        "matchMode": "smart",
        "fieldCheck": 0,
        "filter": {
            "parentid": [{"eq": ["279"]}],
            "docstatus": [{"eq": ["10"]}],
            "chnlname": [{"eq": ["电子图书"]}],
        },
        "pageSize": 20,
        "page": 1,
        "aggregateField": "publishyear",
    }


def _extract_items(payload: object) -> list[dict]:
    if not isinstance(payload, dict):
        raise ResolveError("接口返回不是 JSON 对象")
    data = payload.get("data")
    if not isinstance(data, dict):
        error = payload.get("error") or payload.get("message")
        raise ResolveError(f"接口返回缺少 data 字段（{error or '无错误说明'}）")
    result = data.get("result")
    if result is None:
        return []
    if isinstance(result, list) and result and all(isinstance(group, list) for group in result):
        flat: list = []
        for group in result:
            flat.extend(group)
        result = flat
    if not isinstance(result, list):
        raise ResolveError("接口返回的 result 结构无法识别")
    return [item for item in result if isinstance(item, dict)]


def _is_allowed_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        return False
    if parsed.username or parsed.password:
        return False
    return host in ALLOWED_HOSTS or host.endswith(ALLOWED_HOST_SUFFIX)


def resolve(api_url: str, timeout: float) -> dict:
    body = json.dumps(_query_params("读秀"), ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(api_url, data=body, headers=REQUEST_HEADERS, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raise ResolveError(f"馆方接口返回 HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise ResolveError(f"访问馆方接口失败（网络错误或超时）：{reason}") from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ResolveError("馆方接口返回内容不是合法 JSON") from exc

    items = _extract_items(payload)
    if not items:
        raise ResolveError("馆方接口没有返回数字资源条目")
    for item in items:
        title = _plain(item.get("_doctitle") or item.get("doctitle"))
        if title != TARGET_TITLE:
            continue
        url = _plain(item.get("subdoctitle") or item.get("_subdoctitle"))
        if not url:
            raise ResolveError(f"找到“{TARGET_TITLE}”，但条目里没有“用户访问”链接")
        if not _is_allowed_url(url):
            raise ResolveError(f"“{TARGET_TITLE}”的访问链接不是馆方 https 地址，已拒绝使用")
        return {
            "title": title,
            "url": url,
            "access_mode": _plain(item.get("accessmode") or item.get("_accessmode")) or None,
            "source": api_url,
        }
    raise ResolveError(f"馆方接口返回的条目里没有“{TARGET_TITLE}”，页面可能改版或条目已下架")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="解析福建省图书馆读秀当前的“用户访问”入口链接（不打开浏览器）")
    parser.add_argument("--api-url", default=API_URL, help="数字资源列表接口地址，默认使用馆方公开接口")
    parser.add_argument("--timeout", type=float, default=20.0, help="单次请求超时秒数，默认 20")
    args = parser.parse_args()
    if args.timeout <= 0:
        print("解析读秀入口失败：--timeout 必须大于 0", file=sys.stderr)
        return 2
    try:
        entry = resolve(args.api_url, args.timeout)
    except ResolveError as exc:
        print(f"解析读秀入口失败：{exc}", file=sys.stderr)
        return 2
    print(json.dumps(entry, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

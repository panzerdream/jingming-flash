"""
Stardew Valley 中文 Wiki 抳取脚本（HTML 直接抓取，该站禁用了 MediaWiki API）

用法:
    python tools/wiki_crawler.py round1     # 第一轮: NPC + 机制 + 地点 + 总览 (~80 页)
    python tools/wiki_crawler.py round2     # 第二轮: 所有物品/鱼/矿物/烹饪页 (从分类页抽取)
    python tools/wiki_crawler.py page <名称> # 抓单页测试

输出: data/knowledge/wiki/<分类>/<页面名>.md
"""

import os
import re
import sys
import time
import json
import requests
import html2text
from pathlib import Path
from urllib.parse import quote
from bs4 import BeautifulSoup

WIKI_BASE = "https://zh.stardewvalleywiki.com"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_BASE = PROJECT_ROOT / "data" / "knowledge" / "wiki"
URL_LIST_PATH = PROJECT_ROOT / "tools" / "wiki_urls.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) JingmingRAG-Crawler/1.0",
}

REQUEST_INTERVAL = 1.0


def fetch_html(title: str) -> str:
    url = f"{WIKI_BASE}/{quote(title, safe='')}"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.text


def extract_content(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    for el in soup.select(".mw-editsection, .mw-jump-link, .reference, .navbox, #toc, .sistertable, .printfooter, .catlinks, ul.gallery"):
        el.decompose()

    content = soup.select_one("#mw-content-text")
    if not content:
        content = soup.select_one(".mw-parser-output")
    if not content:
        raise RuntimeError("无法找到页面正文 #mw-content-text")

    for el in content.select("table.infobox"):
        table_html = str(el)
        soup_table = BeautifulSoup(table_html, "lxml")
        rows = soup_table.select("tr")
        text_parts = []
        for row in rows:
            cells = row.find_all(["th", "td"])
            cell_texts = []
            for c in cells:
                t = c.get_text(strip=True)
                if t:
                    cell_texts.append(t)
            if cell_texts:
                if len(cell_texts) == 2:
                    text_parts.append(f"**{cell_texts[0]}**: {cell_texts[1]}")
                else:
                    text_parts.append(" | ".join(cell_texts))
        info_text = "  \n".join(text_parts)
        replacement = soup.new_tag("div")
        replacement.string = f"[信息栏]\n{info_text}\n[/信息栏]"
        el.replace_with(replacement)

    for tag in content.find_all(True):
        if tag.name in ("span", "div", "td", "th", "tr", "table", "ul", "ol", "li", "p", "br", "h2", "h3", "h4", "h5", "h6"):
            continue
        if tag.name == "a":
            continue
        if tag.name in ("img", "figure"):
            tag.decompose()
            continue

    html_out = str(content)
    html_out = re.sub(r'<a[^>]*>(.*?)</a>', r'\1', html_out, flags=re.DOTALL)
    return html_out


def html_to_md(html: str) -> str:
    h = html2text.HTML2Text()
    h.body_width = 0
    h.ignore_images = True
    h.ignore_links = True
    h.skip_internal_links = True
    h.use_automatic_links = False
    h.unicode_snob = True
    h.escape_snob = False
    md = h.handle(html)
    md = re.sub(r'\n{3,}', '\n\n', md)
    md = re.sub(r'^\s+\|', '|', md, flags=re.MULTILINE)
    return md.strip()


def safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', '_', name)


def save_md(category: str, title: str, content: str) -> Path:
    out_dir = OUTPUT_BASE / category
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = safe_filename(title) + ".md"
    path = out_dir / fname
    body = f"# {title}\n\n{content}\n"
    path.write_text(body, encoding="utf-8")
    return path


def crawl_page(title: str, category: str) -> bool:
    try:
        html = fetch_html(title)
        extracted = extract_content(html)
        md = html_to_md(extracted)
        if len(md) < 100:
            print(f"  [跳过] {title}: 内容过短 ({len(md)} 字)")
            return False
        path = save_md(category, title, md)
        print(f"  [OK]   {title} -> {path.relative_to(PROJECT_ROOT)}  ({len(md)} 字)")
        return True
    except Exception as e:
        print(f"  [失败] {title}: {e}")
        return False


def crawl_batch(category: str, titles: list[str]) -> tuple[int, int]:
    print(f"\n=== 分类 [{category}] 共 {len(titles)} 页 ===")
    ok = 0
    fail = 0
    for i, t in enumerate(titles, 1):
        print(f"({i}/{len(titles)}) ", end="")
        if crawl_page(t, category):
            ok += 1
        else:
            fail += 1
        time.sleep(REQUEST_INTERVAL)
    return ok, fail


def fetch_category_members_page(category: str, limit: int = 500, recurse: bool = True, visited: set = None) -> list[str]:
    if visited is None:
        visited = set()
    if category in visited:
        return []
    visited.add(category)

    titles = []
    url = f"{WIKI_BASE}/Category:{quote(category, safe='')}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
    except Exception as e:
        print(f"    [警告] 获取分类 {category} 失败: {e}")
        return []
    soup = BeautifulSoup(resp.text, "lxml")

    for a in soup.select("div#mw-pages li a"):
        href = a.get("href", "")
        title = a.get("title", "")
        if href.startswith("/") and title and ":" not in title and title not in titles:
            titles.append(title)

    if recurse:
        subcats = []
        for a in soup.select("div#mw-subcategories li a, div.CategoryTreeItem a"):
            t = a.get("title", "")
            if t.startswith("Category:"):
                subcats.append(t.replace("Category:", "", 1))
            elif t.startswith("分类:"):
                subcats.append(t.replace("分类:", "", 1))
        for sub in subcats:
            time.sleep(REQUEST_INTERVAL)
            sub_titles = fetch_category_members_page(sub, limit, recurse=True, visited=visited)
            for t in sub_titles:
                if t not in titles:
                    titles.append(t)
                    if len(titles) >= limit:
                        return titles

    return titles[:limit]


def load_url_plan() -> dict:
    if URL_LIST_PATH.exists():
        return json.loads(URL_LIST_PATH.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"找不到 {URL_LIST_PATH}")


def round1():
    plan = load_url_plan()["round1"]
    total_ok, total_fail = 0, 0
    for category, titles in plan.items():
        ok, fail = crawl_batch(category, titles)
        total_ok += ok
        total_fail += fail
    print(f"\n第一轮完成: 成功 {total_ok}, 失败 {total_fail}")


def round2():
    plan = load_url_plan()["round2_categories"]
    total_ok, total_fail = 0, 0
    for out_category, wiki_category in plan.items():
        print(f"\n>>> 从 Wiki 分类「{wiki_category}」抓取所有页面...")
        titles = fetch_category_members_page(wiki_category)
        print(f"    获得 {len(titles)} 个页面")
        ok, fail = crawl_batch(out_category, titles)
        total_ok += ok
        total_fail += fail
    print(f"\n第二轮完成: 成功 {total_ok}, 失败 {total_fail}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "round1":
        round1()
    elif cmd == "round2":
        round2()
    elif cmd == "page" and len(sys.argv) >= 3:
        title = sys.argv[2]
        category = sys.argv[3] if len(sys.argv) >= 4 else "试水"
        crawl_page(title, category)
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()

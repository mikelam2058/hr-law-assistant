"""把全國法規資料庫的法規頁面切成「一條一筆」的 data/articles.json。

用法：python build_corpus.py            使用 data/raw 內已存的頁面
      python build_corpus.py --refresh  重新抓取最新版本
"""
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
LAWS = {"N0030001": "勞動基準法", "N0030006": "勞工請假規則"}
URL = "https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode={}"


def strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def parse(page: str, pcode: str, expected: str) -> list[dict]:
    title = strip_tags(re.search(r'id="hlLawName"[^>]*>(.*?)</a>', page, re.S).group(1))
    if title != expected:
        raise ValueError(f"{pcode} 應為 {expected}，實際是 {title}")
    date = strip_tags(re.search(r"(?:修正|發布)日期：</th>\s*<td[^>]*>(.*?)</td>", page, re.S).group(1))
    articles = []
    for row in page.split('<div class="row"><div class="col-no">')[1:]:
        no = re.search(r'name="([\d-]+)"', row).group(1)
        body = row.split('<div class="law-article">', 1)[1]
        lines = [strip_tags(x) for x in re.findall(r'<div class="line-[^"]*">(.*?)</div>', body, re.S)]
        text = "\n".join(x for x in lines if x)
        if text and text != "（刪除）":
            articles.append({"id": f"{expected}#{no}", "law": expected, "no": no, "version": date,
                             "url": f"https://law.moj.gov.tw/LawClass/LawSingle.aspx?pcode={pcode}&flno={no}",
                             "text": text})
    return articles


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    out = []
    for pcode, name in LAWS.items():
        path = RAW / f"{pcode}.html"
        if "--refresh" in sys.argv or not path.exists():
            with urllib.request.urlopen(URL.format(pcode), timeout=30) as r:
                path.write_bytes(r.read())
        arts = parse(path.read_text(encoding="utf-8"), pcode, name)
        print(f"{name}：{len(arts)} 條，版本 {arts[0]['version']}")
        out += arts
    (ROOT / "data" / "articles.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

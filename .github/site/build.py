"""Prepare lightweight previews, downloads and the bilingual reader after Jekyll."""
from html import escape
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile, ZIP_DEFLATED

from bs4 import BeautifulSoup
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRODUCTION = ROOT / "storybook-cutout/production-zf019"
sys.path.insert(0, str(PRODUCTION))
import backup
import japanese
from layout import BOOK_CAPTIONS
from verify import FILM

LANGUAGES = {
    "index.html": "ja", "README.zh-CN.html": "zh-Hans", "GALLERY.html": "zh-Hans",
    "GUIDE.html": "zh-Hans", "GUIDE.ja.html": "ja", "styles/index.html": "zh-Hans",
    "styles/README.ja.html": "ja", "storybook-cutout/production-zf019/index.html": "ja",
}


def thumbnail(site, source):
    path = ROOT / source
    if not path.resolve().is_relative_to(ROOT):
        raise ValueError(f"Invalid preview path: {source}")
    key = hashlib.sha256(source.encode()).hexdigest()[:16]
    target = site / "thumbs" / f"{key}.webp"
    if not target.exists():
        with Image.open(path) as image:
            poster = image.convert("RGBA")
            poster.thumbnail((360, 360), Image.Resampling.LANCZOS)
            poster.save(target, quality=82)
    return target.relative_to(site).as_posix()


def optimize(site, relative, language):
    path = site / relative
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    soup.html["lang"] = language
    # Jekyll rewrites Markdown links but leaves links inside HTML tables untouched.
    for link in soup.select('a[href]'):
        url = urlsplit(link["href"])
        if url.netloc or not url.path.endswith(".md"):
            continue
        target = (path.parent / unquote(url.path)).with_suffix(".html")
        if target.is_file():
            link["href"] = link["href"].replace(".md", ".html", 1)
    if relative in ("index.html", "README.zh-CN.html", "GALLERY.html"):
        for image in soup.select("img"):
            image["loading"] = "lazy"
            image["decoding"] = "async"
            source = image["src"]
            if not source.endswith(".gif"):
                continue
            image["src"] = thumbnail(site, source)
            image["data-motion"] = source
            if not image.find_parent("a"):
                image.wrap(soup.new_tag("a", href=source))
        soup.body.append(soup.new_tag("script", src="previews.js", defer=""))
    path.write_text(str(soup), encoding="utf-8")
    return soup


def gallery(site, original):
    items = original.select("img[data-motion]")
    per_page = 16
    count = (len(items) + per_page - 1) // per_page
    for lang in ("ja", "zh"):
        ja = lang == "ja"
        title = "作品ギャラリー" if ja else "作品库"
        other = "zh" if ja else "ja"
        for page in range(1, count + 1):
            cards = []
            for index, image in enumerate(items[(page - 1) * per_page:page * per_page]):
                link = image.find_parent("a")
                caption = escape(image.get("alt") or Path(image["data-motion"]).stem)
                loading = "eager" if index < 4 else "lazy"
                cards.append(f'<a href="{escape(link["href"])}"><img src="{image["src"]}" '
                             f'data-motion="{escape(image["data-motion"])}" loading="{loading}" '
                             f'alt="" decoding="async"><span lang="zh-Hans">{caption}</span></a>')
            previous = "← 前へ" if ja else "← 上一页"
            following = "次へ →" if ja else "下一页 →"
            prev_link = f'<a href="gallery-{lang}-{page-1}.html">{previous}</a>' if page > 1 else "<span></span>"
            next_link = f'<a href="gallery-{lang}-{page+1}.html">{following}</a>' if page < count else "<span></span>"
            nav = f'<nav class="pager">{prev_link}<span>{page} / {count}</span>{next_link}</nav>'
            document = f"""<!doctype html>
<html lang="{'ja' if ja else 'zh-Hans'}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{title} · {page}</title>
  <link rel="icon" href="thumbs/chapter-2.jpg">
  <link rel="stylesheet" href="library.css">
  <script defer src="previews.js"></script>
</head>
<body>
  <header><a href="{'./' if ja else 'README.zh-CN.html'}">← {'GIF ファクトリー' if ja else 'GIF 工厂'}</a>
    <a href="gallery-{other}-{page}.html">{'简体中文' if ja else '日本語'}</a></header>
  <main>
    <div class="title"><h1>{title}</h1><a href="GALLERY.html">{'シリーズ別の一覧と出典（中国語）' if ja else '按系列浏览与查看出处'}</a></div>
    {nav}
    <div class="grid">{''.join(cards)}</div>
    {nav}
  </main>
</body>
</html>"""
            (site / f"gallery-{lang}-{page}.html").write_text(document, encoding="utf-8")


def timestamp(frame):
    seconds, ms = divmod(round(frame * 1000 / 6), 1000)
    minutes, seconds = divmod(seconds, 60)
    return f"00:{minutes:02d}:{seconds:02d}.{ms:03d}"


def reader(site):
    pages, lines = japanese.build(site / "story-ja.mp4")
    document = BeautifulSoup((HERE / "watch.html").read_text(encoding="utf-8"), "html.parser")
    cues = ["WEBVTT", ""]
    for page, line, (title, _) in zip(pages, lines, BOOK_CAPTIONS, strict=True):
        start, end = page["start_frame"], page["end_frame"]
        rows = line["text"].split("\n")
        if len(rows) > 2 or any(not row or len(row) > 16 for row in rows):
            raise ValueError(f"Reflow Japanese subtitles on page {page['number']}")
        cues.extend([f"{timestamp(start)} --> {timestamp(end)} line:14%", line["text"], ""])
        image = f"thumbs/chapter-{page['number']}.jpg"
        subprocess.run([
            "ffmpeg", "-v", "error", "-nostdin", "-ss", str((start + end) / 12), "-i", FILM,
            "-vf", "crop=1200:800:0:76,scale=240:160", "-frames:v", "1", "-update", "1", site / image,
        ], check=True)
        button = document.new_tag("button", type="button")
        button["data-start"] = str(start / 6)
        button["data-zh"] = title
        button.append(document.new_tag("img", src=image, alt=""))
        label = document.new_tag("div")
        heading = document.new_tag("span")
        heading.string = line["title"]
        label.append(heading)
        time = document.new_tag("time")
        time.string = timestamp(start)[3:8]
        label.append(time)
        button.append(label)
        document.nav.append(button)
    (site / "watch.html").write_text(str(document), encoding="utf-8")
    (site / "story-ja.vtt").write_text("\n".join(cues) + "\n", encoding="utf-8")


def downloads(site):
    # Include only tracked skill sources, excluding examples, recordings and render masters.
    sources = subprocess.check_output([
        "git", "ls-files", "-z", "--", "LICENSE", "SKILL.md", "GUIDE*.md", "agents",
        "references", "scripts", "skills", "styles",
    ], cwd=ROOT).decode().strip("\0").split("\0")
    with ZipFile(site / "gif-factory-skill.zip", "w", ZIP_DEFLATED) as bundle:
        for source in sources:
            bundle.write(ROOT / source, f"pixel-gif-sticker-pack/{source}")
        bundle.writestr("pixel-gif-sticker-pack/README.md",
                        "# GIF ファクトリー\n\n[日本語](GUIDE.ja.md) · [简体中文](GUIDE.md)\n\n"
                        "[作品と制作データ](https://kai987.github.io/gif-factory/)\n")
        bundle.writestr("pixel-gif-sticker-pack/GALLERY.md",
                        "[作品ギャラリー](https://kai987.github.io/gif-factory/gallery-ja-1.html) · "
                        "[完整作品库](https://kai987.github.io/gif-factory/GALLERY.html)\n")
    backup.backup(site / "storybook-production.zip")


def build(site):
    (site / "thumbs").mkdir(exist_ok=True)
    for name in ("library.css", "previews.js", "watch.js"):
        shutil.copyfile(HERE / name, site / name)
    for path, language in LANGUAGES.items():
        result = optimize(site, path, language)
        if path == "GALLERY.html":
            gallery(site, result)
    reader(site)
    downloads(site)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())

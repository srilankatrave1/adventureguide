#!/usr/bin/env python3
"""
Static blog generator for Adventure Guide.

Reads every posts/<slug>.json and writes:
  blog/<slug>.html   -> full static article page (Google can index it)
  blog/index.html    -> static list of all articles
  posts/posts.json   -> index file (kept in sync)
  sitemap-blogs.xml  -> blog URLs for Google Search Console

Usage:  python3 build_blog.py
"""
import json, glob, os, re, html, urllib.request, urllib.error
from datetime import date

SITE = "https://srilankatrave1.github.io/adventureguide"
ROOT = os.path.dirname(os.path.abspath(__file__))
esc = lambda s: html.escape(str(s or ""), quote=True)

PROJECT_ID = "adventureguide-f656f"
FS_URL = f"https://firestore.googleapis.com/v1/projects/{PROJECT_ID}/databases/(default)/documents/posts"

def fs_value(v):
    """Convert one Firestore REST value to a plain Python value."""
    if "stringValue" in v: return v["stringValue"]
    if "integerValue" in v: return int(v["integerValue"])
    if "doubleValue" in v: return v["doubleValue"]
    if "booleanValue" in v: return v["booleanValue"]
    if "timestampValue" in v: return v["timestampValue"][:10]
    if "nullValue" in v: return None
    if "arrayValue" in v: return [fs_value(x) for x in v["arrayValue"].get("values", [])]
    if "mapValue" in v: return {k: fs_value(x) for k, x in v["mapValue"].get("fields", {}).items()}
    return None

def fetch_firestore_posts():
    """Read all articles published from the admin panel (Firebase)."""
    posts, token = [], None
    try:
        while True:
            url = FS_URL + "?pageSize=100" + (f"&pageToken={token}" if token else "")
            with urllib.request.urlopen(url, timeout=30) as r:
                data = json.load(r)
            for d in data.get("documents", []):
                p = {k: fs_value(v) for k, v in d.get("fields", {}).items()}
                p.setdefault("slug", d["name"].rsplit("/", 1)[-1])
                posts.append(p)
            token = data.get("nextPageToken")
            if not token:
                break
        print(f"Fetched {len(posts)} articles from Firebase")
    except Exception as e:
        print("Could not read Firebase (using local posts/*.json only):", e)
    return posts

def load_posts():
    posts = {}
    for f in glob.glob(os.path.join(ROOT, "posts", "*.json")):
        if os.path.basename(f) == "posts.json":
            continue
        with open(f, encoding="utf-8") as fh:
            p = json.load(fh)
        p.setdefault("slug", os.path.splitext(os.path.basename(f))[0])
        posts[p["slug"]] = p
    for p in fetch_firestore_posts():      # Firebase wins over local files
        if p.get("title") and p.get("content"):
            posts[p["slug"]] = p
    out = sorted(posts.values(), key=lambda p: p.get("date", ""), reverse=True)
    return out

NAV = """  <header class="navbar solid-nav">
    <div class="container nav-container">
      <a href="../index.html" class="logo"><span class="logo-badge">🧭</span> Adventure Guide</a>
      <nav aria-label="Main Navigation">
        <ul class="nav-links" id="nav-links">
          <li><a href="../index.html">Home</a></li>
          <li><a href="../destinations.html">Destinations</a></li>
          <li><a href="../blog.html" class="active">Blogs</a></li>
          <li><a href="../tours.html">Tours</a></li>
          <li><a href="../about.html">About</a></li>
          <li><a href="../contact.html">Contact</a></li>
        </ul>
      </nav>
      <div class="nav-actions">
        <button id="theme-toggle" class="theme-toggle" aria-label="Toggle theme">🌙</button>
        <button id="mobile-menu-btn" class="hamburger" aria-label="Menu">☰</button>
      </div>
    </div>
  </header>"""

FOOT = """  <footer class="footer">
    <div class="container">
      <div class="footer-bottom">
        <p>&copy; 2026 Adventure Guide Sri Lanka. <a href="../blog.html">All Articles</a></p>
      </div>
    </div>
  </footer>
  <button id="back-to-top" aria-label="Back to top">↑</button>
  <script src="../js/main.js"></script>"""

def card(p):
    return f"""<article class="card">
      <div class="card-img-wrapper"><img src="{esc(p.get('image'))}" alt="{esc(p['title'])}" loading="lazy"></div>
      <div class="card-body">
        <span class="card-category">{esc(p.get('category'))}</span>
        <h3 class="card-title"><a href="{esc(p['slug'])}.html">{esc(p['title'])}</a></h3>
        <p class="card-text">{esc(p.get('excerpt'))}</p>
        <div class="card-footer"><span>{esc(p.get('date'))} • {esc(p.get('readTime'))}</span>
          <a href="{esc(p['slug'])}.html">Read Full Story →</a></div>
      </div>
    </article>"""

def toc_and_ids(content):
    """add ids to h2/h3 and return (new_content, toc_html)"""
    items, n = [], [0]
    def sub(m):
        i = n[0]; n[0] += 1
        items.append(f'<li><a href="#section-{i}">{re.sub("<[^>]+>", "", m.group(2))}</a></li>')
        return f'<{m.group(1)} id="section-{i}">{m.group(2)}</{m.group(1)}>'
    new = re.sub(r"<(h[23])[^>]*>(.*?)</\1>", sub, content, flags=re.S)
    return new, "\n".join(items)

def article_page(p, others):
    url = f"{SITE}/blog/{p['slug']}.html"
    body, toc = toc_and_ids(p.get("content", ""))
    img = p.get("image", "")
    schema = {
        "@context": "https://schema.org", "@type": "BlogPosting",
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "headline": p["title"], "description": p.get("excerpt", p["title"]),
        "image": img, "datePublished": p.get("date"),
        "dateModified": p.get("updatedAt") or p.get("date"),
        "author": {"@type": "Organization", "name": p.get("author", "Adventure Guide Team")},
        "publisher": {"@type": "Organization", "name": "Adventure Guide Sri Lanka",
                      "logo": {"@type": "ImageObject", "url": f"{SITE}/images/favicon.svg"}},
    }
    related = "\n".join(card(o) for o in others[:2])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(p['title'])} | Adventure Guide Sri Lanka</title>
  <meta name="description" content="{esc(p.get('excerpt', p['title']))}">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(p['title'])}">
  <meta property="og:description" content="{esc(p.get('excerpt', ''))}">
  <meta property="og:image" content="{esc(img)}">
  <meta property="og:url" content="{url}">
  <link rel="icon" type="image/svg+xml" href="../images/favicon.svg">
  <link rel="stylesheet" href="../css/style.css">
  <script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>
</head>
<body>
{NAV}
  <main>
    <section class="page-header" style="background-image:linear-gradient(rgba(7,47,64,0.7), rgba(7,47,64,0.85)), url('{esc(img)}');">
      <div class="container">
        <span class="hero-badge">{esc(p.get('category'))}</span>
        <h1>{esc(p['title'])}</h1>
        <p>By {esc(p.get('author'))} • {esc(p.get('date'))} • {esc(p.get('readTime'))}</p>
      </div>
    </section>
    <section class="section">
      <div class="container article-layout">
        <aside class="toc-sidebar" aria-label="Table of Contents">
          <h3>📖 Table of Contents</h3>
          <ul class="toc-list">
{toc}
          </ul>
          <hr style="margin:20px 0;border:none;border-top:1px solid var(--border-color);">
          <a href="../blog.html" class="btn btn-teal btn-sm" style="width:100%;">← All Articles</a>
        </aside>
        <div>
          <article class="article-content">
            <div id="article-body-static">{body}</div>
          </article>
        </div>
      </div>
    </section>
    <section class="section bg-alt">
      <div class="container">
        <div class="section-header">
          <span class="section-subtitle">Keep Exploring</span>
          <h2 class="section-title">Related Sri Lanka Guides</h2>
        </div>
        <div class="grid-3">
{related}
        </div>
      </div>
    </section>
  </main>
{FOOT}
</body>
</html>
"""

def index_page(posts):
    url = f"{SITE}/blog/"
    cards = "\n".join(card(p) for p in posts)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sri Lanka Travel Articles & Guides | Adventure Guide</title>
  <meta name="description" content="Sri Lanka travel articles, itineraries and tips: Sigiriya, Ella, Yala safari, beaches and more.">
  <link rel="canonical" href="{url}">
  <link rel="icon" type="image/svg+xml" href="../images/favicon.svg">
  <link rel="stylesheet" href="../css/style.css">
</head>
<body>
{NAV}
  <main>
    <section class="page-header">
      <div class="container"><h1>Sri Lanka Travel Journal</h1><p>All travel guides and itineraries.</p></div>
    </section>
    <section class="section">
      <div class="container"><div class="grid-3">
{cards}
      </div></div>
    </section>
  </main>
{FOOT}
</body>
</html>
"""

def sitemap(posts):
    u = lambda loc, d, cf, pr: (f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{d}</lastmod>\n"
                                f"    <changefreq>{cf}</changefreq>\n    <priority>{pr}</priority>\n  </url>")
    today = date.today().isoformat()
    rows = [u(f"{SITE}/blog.html", today, "weekly", "0.9"),
            u(f"{SITE}/blog/", today, "weekly", "0.8")]
    rows += [u(f"{SITE}/blog/{p['slug']}.html", p.get("updatedAt") or p.get("date", today), "monthly", "0.7")
             for p in posts]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n")

def main_sitemap(posts):
    today = date.today().isoformat()
    u = lambda loc, d, cf, pr: (f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{d}</lastmod>\n"
                                f"    <changefreq>{cf}</changefreq>\n    <priority>{pr}</priority>\n  </url>")
    pages = [("", "weekly", "1.0"), ("destinations.html", "monthly", "0.9"), ("blog.html", "weekly", "0.9"),
             ("tours.html", "monthly", "0.8"), ("about.html", "yearly", "0.5"), ("contact.html", "yearly", "0.6")]
    rows = [u(f"{SITE}/{p}", today, cf, pr) for p, cf, pr in pages]
    rows += [u(f"{SITE}/blog/{p['slug']}.html", p.get("updatedAt") or p.get("date", today), "monthly", "0.7") for p in posts]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n")

def main():
    posts = load_posts()
    os.makedirs(os.path.join(ROOT, "blog"), exist_ok=True)
    for p in posts:
        others = [o for o in posts if o["slug"] != p["slug"]]
        with open(os.path.join(ROOT, "blog", p["slug"] + ".html"), "w", encoding="utf-8") as f:
            f.write(article_page(p, others))
    with open(os.path.join(ROOT, "blog", "index.html"), "w", encoding="utf-8") as f:
        f.write(index_page(posts))
    keep = {p["slug"] + ".html" for p in posts} | {"index.html"}
    for f in glob.glob(os.path.join(ROOT, "blog", "*.html")):   # remove deleted articles
        if os.path.basename(f) not in keep:
            os.remove(f)
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(main_sitemap(posts))
    idx = [{k: v for k, v in p.items() if k != "content"} for p in posts]
    with open(os.path.join(ROOT, "posts", "posts.json"), "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False, indent=2)
    with open(os.path.join(ROOT, "sitemap-blogs.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap(posts))
    print(f"Built {len(posts)} articles into /blog")

if __name__ == "__main__":
    main()

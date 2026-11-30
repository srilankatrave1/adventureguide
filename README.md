# adventureguide
Explore the best adventures, wildlife safaris, hikes, and beaches in Sri Lanka.

## Adding a new article
1. Add `posts/your-slug.json` (same fields as the existing ones: slug, title, category, date, readTime, author, image, excerpt, content).
2. Run `python3 build_blog.py` (or just push - the GitHub Action runs it for you).
3. This creates `blog/your-slug.html` and updates `sitemap-blogs.xml`.
4. In Google Search Console, submit `sitemap.xml` and use "URL Inspection -> Request indexing" for the new URL.

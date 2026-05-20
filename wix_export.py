import csv
import os
import sys
from datetime import datetime

try:
    import requests
except ImportError:
    sys.exit("Missing dependency. Run: pip install requests")

# ── config ────────────────────────────────────────────────────────────────────

API_KEY = os.environ.get("WIX_API_KEY", "")
SITE_ID = os.environ.get("WIX_SITE_ID", "")

if not API_KEY or not SITE_ID:
    print("Set your credentials before running:")
    print("  WIX_API_KEY=your_key WIX_SITE_ID=your_site_id python3 newspack_wix_export.py [--test]")
    sys.exit(1)

TEST_MODE = "--test" in sys.argv

HEADERS = {
    "Authorization": API_KEY,
    "wix-site-id": SITE_ID,
    "Content-Type": "application/json",
}

# ── helpers ───────────────────────────────────────────────────────────────────

def fetch_all_categories():
    """Return a dict of {category_id: label}."""
    category_map = {}
    offset = 0
    limit = 100
    print("Fetching categories...", end=" ", flush=True)
    while True:
        r = requests.get(
            "https://www.wixapis.com/blog/v3/categories",
            headers=HEADERS,
            params={"paging.limit": limit, "paging.offset": offset},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        cats = data.get("categories", [])
        for c in cats:
            category_map[c["id"]] = c.get("label") or c.get("title") or c["id"]
        if len(cats) < limit:
            break
        offset += limit
    print(f"{len(category_map)} found.")
    return category_map


def fetch_members_for_posts(posts):
    """Look up only the unique member IDs that appear as authors in the post list."""
    member_ids = list({p.get("memberId") for p in posts if p.get("memberId")})
    if not member_ids:
        return {}

    print(f"Resolving {len(member_ids)} unique author(s)...", end=" ", flush=True)
    member_map = {}

    for mid in member_ids:
        r = requests.get(
            f"https://www.wixapis.com/members/v1/members/{mid}",
            headers=HEADERS,
            timeout=30,
        )
        if r.status_code == 403:
            print("\nWarning: No permission to read members. Author names will show as IDs.")
            print("Add 'Read Members' permission to your API key at manage.wix.com > Settings > API Keys.")
            return {}
        if r.status_code == 404:
            member_map[mid] = mid
            continue
        if not r.ok:
            member_map[mid] = mid
            continue
        m = r.json().get("member", {})
        name = (
            m.get("profile", {}).get("nickname")
            or (
                (m.get("contact", {}).get("firstName", "") or "")
                + " "
                + (m.get("contact", {}).get("lastName", "") or "")
            ).strip()
            or mid
        )
        member_map[mid] = name

    print(f"done.")
    return member_map


def fetch_posts(limit=100, offset=0):
    """Fetch one page of posts with content included."""
    r = requests.get(
        "https://www.wixapis.com/blog/v3/posts",
        headers=HEADERS,
        params={
            "paging.limit": limit,
            "paging.offset": offset,
            "fieldsets": "URL",
            "fieldsToInclude": "CONTENT",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def fetch_all_posts():
    """Return all published posts."""
    all_posts = []
    offset = 0
    limit = 100
    total = None
    while True:
        data = fetch_posts(limit=limit, offset=offset)
        posts = data.get("posts", [])
        all_posts.extend(posts)
        if total is None:
            total = data.get("metaData", {}).get("total", len(posts))
        print(f"  Fetched {len(all_posts)} / {total} posts...", end="\r", flush=True)
        if len(posts) < limit or len(all_posts) >= total:
            break
        offset += limit
    print()
    return all_posts


def extract_plain_text(rich_content):
    """Walk Wix Ricos rich content nodes and extract plain text."""
    if not rich_content:
        return ""
    parts = []

    def walk(nodes):
        for node in nodes or []:
            if node.get("type") == "TEXT":
                text = node.get("textData", {}).get("text", "")
                if text:
                    parts.append(text)
            walk(node.get("nodes", []))

    walk(rich_content.get("nodes", []))
    return " ".join(parts).strip()


def build_row(post, category_map, member_map):
    url_obj = post.get("url", {})
    url = (url_obj.get("base", "") + url_obj.get("path", "")).strip() or url_obj.get("path", "")

    media = post.get("media", {})
    cover_url = (
        media.get("wixMedia", {}).get("image", {}).get("url")
        or media.get("embedMedia", {}).get("thumbnail", {}).get("url")
        or ""
    )

    categories = "; ".join(
        category_map.get(cid, cid) for cid in post.get("categoryIds", [])
    )
    tags = "; ".join(post.get("tagIds", []))

    member_id = post.get("memberId", "")
    author = member_map.get(member_id, member_id)

    rich = post.get("richContent") or post.get("content") or {}
    plain_text = extract_plain_text(rich)

    return {
        "ID": post.get("id", ""),
        "Title": post.get("title", ""),
        "Slug": post.get("slug", ""),
        "URL": url,
        "Excerpt": post.get("excerpt", ""),
        "Content (plain text)": plain_text,
        "First published": post.get("firstPublishedDate", ""),
        "Last published": post.get("lastPublishedDate", ""),
        "Author": author,
        "Categories": categories,
        "Tags": tags,
        "Featured": post.get("featured", ""),
        "Pinned": post.get("pinned", ""),
        "Cover image URL": cover_url,
        "Language": post.get("language", ""),
        "Minutes to read": post.get("minutesToRead", ""),
        "Comments enabled": post.get("commentingEnabled", ""),
    }


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    if TEST_MODE:
        print("=== TEST MODE: fetching 3 posts only ===\n")
    else:
        print("Wix Blog Exporter\n")

    category_map = fetch_all_categories()

    if TEST_MODE:
        print("Fetching 3 posts...")
        data = fetch_posts(limit=3, offset=0)
        posts = data.get("posts", [])
        if not posts:
            sys.exit("No posts returned. Check your API key and site ID.")

        print(f"\n--- RAW KEYS IN FIRST POST ---")
        first = posts[0]
        for k, v in first.items():
            preview = str(v)
            if len(preview) > 200:
                preview = preview[:200] + "..."
            print(f"  {k}: {preview}")
        print("---\n")
    else:
        print("Fetching posts...")
        posts = fetch_all_posts()
        print(f"Total posts fetched: {len(posts)}")

    if not posts:
        sys.exit("No posts returned.")

    member_map = fetch_members_for_posts(posts)

    fieldnames = [
        "ID", "Title", "Slug", "URL", "Excerpt", "Content (plain text)",
        "First published", "Last published", "Author",
        "Categories", "Tags",
        "Featured", "Pinned", "Cover image URL",
        "Language", "Minutes to read", "Comments enabled",
    ]

    suffix = "-TEST" if TEST_MODE else ""
    filename = f"wix-blog-export-{datetime.today().strftime('%Y-%m-%d_%H-%M-%S')}{suffix}.csv"
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for post in posts:
            writer.writerow(build_row(post, category_map, member_map))

    print(f"Saved: {filename}")
    if TEST_MODE:
        print("Check the CSV and raw output above, then run without --test for the full export.")


if __name__ == "__main__":
    main()

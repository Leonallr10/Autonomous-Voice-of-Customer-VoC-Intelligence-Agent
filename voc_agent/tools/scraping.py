"""Web scraping tools for public e-commerce reviews (Amazon/Flipkart).
Uses Playwright for Amazon (JS-rendered reviews) and httpx for simple pages."""
import os
import re
import hashlib
from typing import Optional

from bs4 import BeautifulSoup

from voc_agent.config import PRODUCTS, DATA_DIR
from voc_agent.tools.scraped_json import save_scraped_json

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 30.0
_PARSE_LIMIT = 200  # max blocks to parse per page (well above Amazon's ~10/page)

# Auto-scrape agent: max reviews per product; pagination uses pageNumber=2,3,... (Amazon ~10 per page)
AGENT_MAX_REVIEWS = 1000


def _make_external_id(product_id: str, title: str, text: str, review_date: Optional[str]) -> str:
    raw = f"{product_id}|{title}|{text[:200]}|{review_date or ''}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def _parse_rating_from_text(s: str) -> Optional[int]:
    """Parse star rating (1-5) from text like '5.0 out of 5 stars', '4 out of 5', '3 / 5'."""
    if not s:
        return None
    s = s.strip()
    m = re.search(r"(\d)(?:\.\d*)?\s*out\s*of\s*5", s, re.I)
    if m:
        return min(5, max(1, int(m.group(1))))
    m = re.search(r"(\d)\s*/\s*5", s, re.I)
    if m:
        return min(5, max(1, int(m.group(1))))
    m = re.search(r"(\d)\s*star", s, re.I)
    if m:
        return min(5, max(1, int(m.group(1))))
    return None


def _extract_asin_from_amazon_url(url: str) -> Optional[str]:
    """Get ASIN from Amazon URL."""
    url = (url or "").strip().split("?")[0]
    m = re.search(r"/dp/([A-Z0-9]{10})", url, re.I)
    if m:
        return m.group(1).upper()
    m = re.search(r"/gp/product/([A-Z0-9]{10})", url, re.I)
    if m:
        return m.group(1).upper()
    m = re.search(r"/product-reviews/([A-Z0-9]{10})", url, re.I)
    if m:
        return m.group(1).upper()
    m = re.search(r"/([A-Z0-9]{10})(?:/|$|\?)", url)
    if m:
        return m.group(1).upper()
    return None


def _is_product_page_url(url: str) -> bool:
    """True if URL is a product page (/dp/ or /gp/product/), not a product-reviews page."""
    u = (url or "").strip().split("?")[0]
    return bool(re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", u, re.I))


def extract_product_name_from_amazon_url(url: str) -> str:
    """
    Extract product name slug from Amazon URL for use as display name and filename.
    e.g. https://www.amazon.in/Sony-WH-1000XM5-Headphones/dp/B09XS7JWHH -> "Sony WH-1000XM5 Headphones".
    """
    url = (url or "").strip().split("?")[0]
    if not url:
        return "Product"
    m = re.search(r"/([^/]+)/dp/([A-Z0-9]{10})", url, re.I)
    if m:
        slug = m.group(1).strip()
        if slug and slug.lower() not in ("dp", "gp", "product"):
            return slug.replace("-", " ").strip() or "Product"
    asin = _extract_asin_from_amazon_url(url)
    return f"Product {asin}" if asin else "Product"


# FIX 1: Renamed `max_reviews` → `parse_limit` to avoid shadowing the caller's
# `max_reviews` argument. Previously the loop `for block in review_containers[:max_reviews]`
# was capping at the caller's small value (e.g. 8) instead of parsing all blocks on the page.
def _parse_amazon_reviews_from_html(
    html: str,
    product_id: str,
    source: str,
    parse_limit: int = _PARSE_LIMIT,  # ← FIX 1: was `max_reviews`
    page_url: str = "",
) -> list[dict]:
    """Parse Amazon review HTML. Returns list of review dicts."""
    soup = BeautifulSoup(html, "html.parser")
    results = []
    seen = set()

    review_containers = soup.find_all(attrs={"data-hook": "review"})
    if not review_containers:
        bodies = soup.find_all(attrs={"data-hook": "review-body"})
        for body in bodies:
            parent = body.find_parent(attrs={"data-hook": "review"})
            if parent:
                review_containers.append(parent)
            else:
                review_containers.append(
                    body.find_parent("div", class_=re.compile(r"review|card", re.I)) or body
                )
    if not review_containers:
        review_containers = soup.find_all(
            attrs={"data-cel-widget": re.compile(r"review", re.I)}
        )
    if not review_containers:
        for div in soup.find_all("div", class_=re.compile(r"review.*view|a-section.*review", re.I)):
            if div.find(attrs={"data-hook": "review-body"}) or "review" in (div.get("class") or []):
                review_containers.append(div)

    # FIX 1 continued: use `parse_limit` instead of `max_reviews`
    for block in review_containers[:parse_limit]:
        title_elem = block.find(attrs={"data-hook": "review-title"})
        body_elem = block.find(attrs={"data-hook": "review-body"})
        rating_elem = (
            block.find(attrs={"data-hook": "review-star-rating"})
            or block.find(class_=re.compile(r"review-rating|star-rating", re.I))
        )
        date_elem = block.find(attrs={"data-hook": "review-date"})
        author_elem = block.find(attrs={"data-hook": "review-author-name"}) or block.find(
            class_=re.compile(r"profile-name|author", re.I)
        )
        verified_elem = block.find(attrs={"data-hook": "avp-badge"})
        variant_elem = block.find("a", class_=re.compile(r"a-size-mini", re.I))
        imgs = block.find_all("img", class_=re.compile(r"review-image", re.I))
        images = [img.get("src", "") for img in imgs if img.get("src")]

        text = ""
        if body_elem:
            text = body_elem.get_text(separator=" ", strip=True)[:2000]
        if not text and block:
            text = block.get_text(separator=" ", strip=True)[:2000]

        if len(text) < 10:
            continue

        title = title_elem.get_text(strip=True) if title_elem else ""
        rating_s = rating_elem.get_text(strip=True) if rating_elem else ""
        review_date = date_elem.get_text(strip=True) if date_elem else None
        rating = (
            _parse_rating_from_text(title)
            or _parse_rating_from_text(rating_s)
            or _parse_rating_from_text(block.get_text())
        )
        author = author_elem.get_text(strip=True) if author_elem else ""
        verified = (
            "Yes"
            if (verified_elem and "Verified" in (verified_elem.get_text() or ""))
            else ""
        )
        variant = variant_elem.get_text(strip=True) if variant_elem else ""

        external_id = _make_external_id(product_id, title, text, review_date)
        if external_id in seen:
            continue
        seen.add(external_id)
        results.append(
            {
                "product_id": product_id,
                "external_id": external_id,
                "rating": rating,
                "title": title,
                "text": text,
                "review_date": review_date,
                "source": source,
                "author": author,
                "verified": verified,
                "variant": variant,
                "images": images,
                "url": page_url,
            }
        )
    return results


def _sort_reviews_by_rating(reviews: list[dict], high_to_low: bool = True) -> list[dict]:
    """Sort reviews by rating. high_to_low: 5 first; else 1 first. None ratings last."""
    def key(r):
        rating = r.get("rating")
        if rating is None:
            return (1, -1) if high_to_low else (0, 0)
        return (0, -rating) if high_to_low else (0, rating)
    return sorted(reviews, key=key)


def _filter_and_sort_by_rating_range(
    reviews: list[dict],
    rating_low: Optional[int],
    rating_high: Optional[int],
    max_reviews: int,
) -> list[dict]:
    """Filter to reviews with rating in [rating_low, rating_high], then sort low→high."""
    if rating_low is not None or rating_high is not None:
        lo = max(1, rating_low) if rating_low is not None else 1
        hi = min(5, rating_high) if rating_high is not None else 5
        if rating_low is not None and rating_high is not None:
            lo, hi = min(lo, hi), max(lo, hi)
        reviews = [
            r for r in reviews
            if r.get("rating") is not None and lo <= r["rating"] <= hi
        ]
    reviews = _sort_reviews_by_rating(reviews, high_to_low=False)
    return reviews[:max_reviews]


def _reviews_first_page_url(asin: str, sort_by: Optional[str] = None) -> str:
    """First page URL for product-reviews."""
    base = f"https://www.amazon.in/product-reviews/{asin}/ref=cm_cr_dp_d_show_all_btm?ie=UTF8"
    sort_val = str(sort_by).strip().lower() if sort_by else ""
    if sort_val in ("recent", "helpful"):
        out = base + "&sortBy=" + sort_val
    else:
        out = base
    print(f"[_reviews_first_page_url] ASIN={asin} sort_by={sort_by} -> {out}")
    return out


def _reviews_page_url(asin: str, page_number: int) -> str:
    """Pagination URL for product-reviews."""
    if page_number <= 1:
        return _reviews_first_page_url(asin, None)
    out = (
        f"https://www.amazon.in/product-reviews/{asin}"
        f"/ref=cm_cr_arp_d_paging_btm_next_{page_number}"
        f"?ie=UTF8&pageNumber={page_number}"
    )
    print(f"[_reviews_page_url] ASIN={asin} page_number={page_number} -> {out}")
    return out


def _extract_next_page_url(html: str, base_domain: str = "https://www.amazon.in") -> Optional[str]:
    """Parse Amazon review page HTML for the 'Next page' link."""
    soup = BeautifulSoup(html, "html.parser")

    def normalize_href(href: str) -> str:
        href = href.strip()
        if not href:
            return ""
        if href.startswith("http"):
            return href
        return base_domain + href if href.startswith("/") else f"{base_domain}/{href}"

    next_link = soup.find(attrs={"data-hook": "next-page"})
    if next_link and next_link.get("href"):
        return normalize_href(next_link["href"])
    last_li = soup.find("li", class_=re.compile(r"a-last", re.I))
    if last_li:
        a = last_li.find("a", href=True)
        if a and "pageNumber=" in a.get("href", "") and "product-reviews" in a["href"]:
            return normalize_href(a["href"])
    for a in soup.find_all("a", href=True):
        text = (a.get_text() or "").strip()
        if text in ("Next page", "Next", "Next page »", "»") and "pageNumber=" in a["href"]:
            if "product-reviews" in a["href"] or "/dp/" in a["href"]:
                return normalize_href(a["href"])
    return None


def fetch_reviews_amazon_playwright(
    url: str,
    product_id: str,
    max_reviews: int = 100,
    sort_by: Optional[str] = None,
    rating_low: Optional[int] = None,
    rating_high: Optional[int] = None,
) -> list[dict]:
    """
    Fetch Amazon reviews using Playwright (paginated).
    Scrapes product-reviews pages starting from page 1 and follows pagination
    until max_reviews are collected or no more pages exist.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [
            {
                "_error": (
                    "Playwright not installed. "
                    "Run: pip install playwright && playwright install chromium"
                ),
                "product_id": product_id,
                "source": "amazon",
            }
        ]

    asin = _extract_asin_from_amazon_url(url)
    if not asin:
        # No ASIN in URL: try scraping the input page only
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=USER_AGENT, locale="en-IN", viewport={"width": 1280, "height": 720}
            )
            page = context.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(4000)
                html = page.content()
                # FIX 1: pass parse_limit=_PARSE_LIMIT, not max_reviews
                results = _parse_amazon_reviews_from_html(
                    html, product_id, "amazon", parse_limit=_PARSE_LIMIT, page_url=url
                )
            except Exception as e:
                results = [{"_error": str(e), "product_id": product_id, "source": "amazon"}]
            finally:
                context.close()
                browser.close()
        if not results or "_error" in (results[0] or {}):
            return results
        return results[:max_reviews]

    sort_val = str(sort_by).strip().lower() if sort_by else ""
    # Page-based pagination: pageNumber=2,3,... (Amazon ~10 reviews/page); allow enough pages for max_reviews
    max_pages = max(10, (max_reviews // 10) + 10)
    consecutive_empty = 0
    next_page_url: Optional[str] = None

    all_results: list[dict] = []
    seen_ids: set[str] = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=USER_AGENT,
            locale="en-IN",
            viewport={"width": 1280, "height": 720},
        )
        page = context.new_page()

        try:
            # 1) If input is a product page, load it first (establishes session)
            first_review_page_url = _reviews_first_page_url(asin, sort_by)
            if _is_product_page_url(url) and url.split("?")[0].strip() != first_review_page_url.split("?")[0]:
                page.goto(url, wait_until="load", timeout=30000)
                page.wait_for_timeout(5000)
                try:
                    page.wait_for_selector(
                        '[data-hook="review"], [data-hook="review-body"]', timeout=12000
                    )
                except Exception:
                    pass
                for _ in range(5):
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(1000)
                html = page.content()
                # FIX 1: parse_limit=_PARSE_LIMIT
                batch = _parse_amazon_reviews_from_html(
                    html, product_id, "amazon", parse_limit=_PARSE_LIMIT, page_url=url
                )
                for r in batch:
                    eid = r.get("external_id", "")
                    if eid and eid not in seen_ids:
                        seen_ids.add(eid)
                        all_results.append(r)
                if batch:
                    print(
                        f"[scrape] Product page: parsed {len(batch)} reviews, "
                        f"total collected {len(all_results)}"
                    )

            # 2) Go to product-reviews first page and scrape
            reviews_url = _reviews_first_page_url(asin, sort_by)
            page.goto(reviews_url, wait_until="load", timeout=30000)
            page.wait_for_timeout(5000)
            try:
                page.wait_for_selector(
                    '[data-hook="review"], [data-hook="review-body"]', timeout=15000
                )
            except Exception:
                pass
            for _ in range(5):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(1000)
            html = page.content()
            # FIX 1: parse_limit=_PARSE_LIMIT
            batch = _parse_amazon_reviews_from_html(
                html, product_id, "amazon", parse_limit=_PARSE_LIMIT, page_url=reviews_url
            )
            added = 0
            for r in batch:
                eid = r.get("external_id", "")
                if eid and eid not in seen_ids:
                    seen_ids.add(eid)
                    all_results.append(r)
                    added += 1
            next_page_url = _extract_next_page_url(html) if batch else None
            print(
                f"[scrape] Page 1 (product-reviews): parsed {len(batch)} reviews, "
                f"added {added} new, total {len(all_results)}"
            )
            if not batch and os.environ.get("DEBUG_SCRAPE_HTML"):
                debug_dir = DATA_DIR / "scraped"
                debug_dir.mkdir(parents=True, exist_ok=True)
                (debug_dir / "debug_first_page.html").write_text(html, encoding="utf-8")
            consecutive_empty = 0 if added > 0 else 1

            # FIX 2: Removed the broken `if len(all_results) >= max_reviews: pass; else: for...`
            # pattern that was skipping pagination entirely once page 1 filled max_reviews.
            # Now we ALWAYS enter the pagination loop and break inside when we have enough.
            # 3) Paginate: click Next when available, else goto constructed URL
            for page_num in range(2, max_pages + 1):
                # FIX 2: break at the top of each iteration if we already have enough
                if len(all_results) >= max_reviews:
                    print(f"[scrape] Reached max_reviews={max_reviews}, stopping pagination.")
                    break

                page.wait_for_timeout(2500)

                if next_page_url:
                    try:
                        next_sel = page.locator('[data-hook="next-page"]')
                        if next_sel.count() > 0:
                            next_sel.first.click()
                            page.wait_for_load_state("load", timeout=20000)
                            page.wait_for_timeout(4000)
                        else:
                            page.goto(next_page_url, wait_until="load", timeout=30000)
                            page.wait_for_timeout(5000)
                    except Exception:
                        page.goto(next_page_url, wait_until="load", timeout=30000)
                        page.wait_for_timeout(5000)
                    next_page_url = None
                else:
                    reviews_url = _reviews_page_url(asin, page_num)
                    page.goto(reviews_url, wait_until="load", timeout=30000)
                    page.wait_for_timeout(5000)

                try:
                    page.wait_for_selector(
                        '[data-hook="review"], [data-hook="review-body"]', timeout=12000
                    )
                except Exception:
                    pass
                for _ in range(5):
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(1000)

                html = page.content()
                # FIX 1: parse_limit=_PARSE_LIMIT
                batch = _parse_amazon_reviews_from_html(
                    html, product_id, "amazon", parse_limit=_PARSE_LIMIT, page_url=page.url
                )
                added = 0
                for r in batch:
                    eid = r.get("external_id", "")
                    if eid and eid not in seen_ids:
                        seen_ids.add(eid)
                        all_results.append(r)
                        added += 1
                next_page_url = _extract_next_page_url(html) if batch else None
                print(
                    f"[scrape] Page {page_num}: parsed {len(batch)} reviews, "
                    f"added {added} new, total {len(all_results)}"
                )
                if added > 0:
                    consecutive_empty = 0
                else:
                    consecutive_empty += 1
                    if consecutive_empty >= 2:
                        print("[scrape] 2 consecutive empty pages, stopping pagination.")
                        break

        except Exception as e:
            if not all_results:
                return [{"_error": str(e), "product_id": product_id, "source": "amazon"}]
        finally:
            context.close()
            browser.close()

    # Fallback: if we got nothing from the single session, try product page in a fresh browser
    if not all_results and asin:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=USER_AGENT,
                locale="en-IN",
                viewport={"width": 1280, "height": 720},
            )
            page = context.new_page()
            try:
                page.goto(url, wait_until="load", timeout=30000)
                page.wait_for_timeout(5000)
                try:
                    page.wait_for_selector(
                        '[data-hook="review"], [data-hook="review-body"]', timeout=12000
                    )
                except Exception:
                    pass
                for _ in range(5):
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(1000)
                html = page.content()
                # FIX 1: parse_limit=_PARSE_LIMIT
                batch = _parse_amazon_reviews_from_html(
                    html, product_id, "amazon", parse_limit=_PARSE_LIMIT, page_url=url
                )
                for r in batch:
                    eid = r.get("external_id", "")
                    if eid and eid not in seen_ids:
                        seen_ids.add(eid)
                        all_results.append(r)
            except Exception:
                pass
            finally:
                context.close()
                browser.close()

    results = all_results

    # Rating range filter / sort
    if results and (rating_low is not None or rating_high is not None):
        results = _filter_and_sort_by_rating_range(
            results,
            rating_low=rating_low,
            rating_high=rating_high,
            max_reviews=max_reviews,
        )
    elif results and sort_val in ("rating_high", "rating_low"):
        results = _sort_reviews_by_rating(results, high_to_low=(sort_val == "rating_high"))[
            :max_reviews
        ]

    if not results:
        return [
            {
                "_error": (
                    "No reviews found. Amazon may block automated access or page structure changed. "
                    "Try: pip install playwright && playwright install chromium"
                ),
                "product_id": product_id,
                "source": "amazon",
            }
        ]
    return results[:max_reviews]


def fetch_reviews_from_url(
    url: str,
    product_id: str,
    source: str = "amazon",
    max_reviews: int = 100,
    use_playwright_for_amazon: bool = True,
    sort_by: Optional[str] = None,
    rating_low: Optional[int] = None,
    rating_high: Optional[int] = None,
) -> list[dict]:
    """
    Fetch reviews from a product page URL.
    rating_low, rating_high: optional 1-5; only keep reviews in that range, order low→high.
    Returns list of dicts: rating, title, text, review_date, external_id, product_id, source.
    """
    if source.lower() == "amazon" and use_playwright_for_amazon:
        return fetch_reviews_amazon_playwright(
            url,
            product_id,
            max_reviews,
            sort_by=sort_by,
            rating_low=rating_low,
            rating_high=rating_high,
        )

    # Non-Amazon or fallback: simple HTTP
    import httpx

    results = []
    try:
        with httpx.Client(
            timeout=REQUEST_TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            resp = client.get(url)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

        blocks = soup.find_all(attrs={"data-hook": "review"})
        if not blocks:
            blocks = soup.find_all(["div", "span"], class_=re.compile(r"review|comment", re.I))
        if not blocks:
            blocks = soup.find_all(
                ["div", "section"], string=re.compile(r"\d\s*/\s*5|\d\s*star", re.I)
            )
            blocks = [b.parent for b in blocks if b and b.parent]

        # FIX 3: use _PARSE_LIMIT internally; slice to max_reviews only at the end
        seen = set()
        for block in blocks[:_PARSE_LIMIT]:
            text_elem = (
                block.find(attrs={"data-hook": "review-body"})
                or block.find(class_=re.compile(r"review-body|review-text|content|body", re.I))
                or block
            )
            title_elem = block.find(attrs={"data-hook": "review-title"}) or block.find(
                class_=re.compile(r"review-title|title", re.I)
            )
            rating_elem = block.find(attrs={"data-hook": "review-star-rating"}) or block.find(
                class_=re.compile(r"rating|star", re.I)
            )
            date_elem = block.find(attrs={"data-hook": "review-date"}) or block.find(
                class_=re.compile(r"date|time", re.I)
            )

            text = (
                text_elem.get_text(separator=" ", strip=True)
                if text_elem
                else block.get_text(separator=" ", strip=True)
            )[:2000]
            title = title_elem.get_text(strip=True) if title_elem else ""
            rating_s = rating_elem.get_text(strip=True) if rating_elem else ""
            review_date = date_elem.get_text(strip=True) if date_elem else None

            if len(text) < 10:
                continue
            rating = _parse_rating_from_text(rating_s) or _parse_rating_from_text(
                block.get_text()
            )
            external_id = _make_external_id(product_id, title, text, review_date)
            if external_id in seen:
                continue
            seen.add(external_id)
            results.append(
                {
                    "product_id": product_id,
                    "external_id": external_id,
                    "rating": rating,
                    "title": title,
                    "text": text,
                    "review_date": review_date,
                    "source": source,
                }
            )
    except Exception as e:
        return [{"_error": str(e), "product_id": product_id, "source": source}]

    # FIX 3: slice to caller's max_reviews only here, after parsing all blocks
    return results[:max_reviews]


def scrape_product_reviews(
    product_key: Optional[str] = None,
    max_per_product: int = 100,
    sort_by: Optional[str] = None,
    rating_low: Optional[int] = None,
    rating_high: Optional[int] = None,
) -> dict:
    """
    Scrape reviews for configured products.
    rating_low, rating_high: optional 1-5; scrape only reviews in that range, ordered low→high.
    Returns { product_id: [list of review dicts] }.
    """
    out = {}
    prods = {k: v for k, v in PRODUCTS.items() if product_key is None or k == product_key}
    for key, info in prods.items():
        pid = info["product_id"]
        all_reviews = []
        if info.get("amazon_url"):
            all_reviews.extend(
                fetch_reviews_from_url(
                    info["amazon_url"],
                    pid,
                    "amazon",
                    max_per_product,
                    use_playwright_for_amazon=True,
                    sort_by=sort_by,
                    rating_low=rating_low,
                    rating_high=rating_high,
                )
            )
        if info.get("flipkart_url"):
            all_reviews.extend(
                fetch_reviews_from_url(info["flipkart_url"], pid, "flipkart", max_per_product)
            )
        all_reviews = [r for r in all_reviews if "_error" not in r]
        out[pid] = all_reviews
    if any(out.values()):
        source_urls = {
            info["product_id"]: (info.get("amazon_url") or info.get("flipkart_url") or "")
            for info in prods.values()
        }
        save_scraped_json(out, source_urls=source_urls)
    return out


def scrape_from_urls(
    urls: list[str],
    max_per_product: int = 100,
    sort_by: Optional[str] = None,
    rating_low: Optional[int] = None,
    rating_high: Optional[int] = None,
) -> tuple[dict, dict, list[str]]:
    """
    Scrape reviews from a list of Amazon (or other) product URLs.
    rating_low, rating_high: optional 1-5; only keep reviews in that range, order 1→high.
    Returns (reviews_by_product, source_urls, errors).
    """
    out = {}
    source_urls = {}
    errors: list[str] = []
    for i, url in enumerate(urls):
        url = (url or "").strip()
        if not url:
            continue
        asin = _extract_asin_from_amazon_url(url)
        product_id = f"product_{asin or (i + 1)}"
        source_urls[product_id] = url
        reviews = fetch_reviews_from_url(
            url,
            product_id,
            "amazon",
            max_per_product,
            use_playwright_for_amazon=True,
            sort_by=sort_by,
            rating_low=rating_low,
            rating_high=rating_high,
        )
        err_items = [r["_error"] for r in reviews if isinstance(r, dict) and "_error" in r]
        if err_items:
            errors.append(f"{url[:80]}...: {err_items[0]}")
        valid = [r for r in reviews if isinstance(r, dict) and "_error" not in r]
        out[product_id] = valid
    return out, source_urls, errors
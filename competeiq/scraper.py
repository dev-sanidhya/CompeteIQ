from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import quote_plus

import requests

from competeiq.config import (
    BRANDS,
    DEFAULT_PRODUCTS_PER_BRAND,
    DEFAULT_VISIBLE_REVIEWS_PER_PRODUCT,
    RAW_DIR,
    SEARCH_URL_TEMPLATE,
    TEXT_PROXY_PREFIX,
)


SEARCH_CARD_PATTERN = re.compile(
    r"\[## (?P<title>.+?)\]\((?P<url>https://www\.amazon\.in/[^)]+/dp/(?P<asin>[A-Z0-9]{10})[^)]*)\)"
    r"(?P<body>.*?)(?=\n\[## |\Z)",
    re.DOTALL,
)
PRICE_PATTERN = re.compile(r"₹\s?([0-9,]+(?:\.[0-9]{2})?)")
RATING_COUNT_PATTERN = re.compile(r"\(([\d.,]+[KkM]?)\)")
STAR_PATTERN = re.compile(r"([0-9.]+)\s*out of 5 stars")
DISCOUNT_PATTERN = re.compile(r"(-?\d+)%")
ASIN_PATTERN = re.compile(r"/dp/([A-Z0-9]{10})")
TABLE_ROW_PATTERN = re.compile(r"^\|\s*(.+?)\s*\|\s*(.+?)\s*\|$")
REVIEW_TITLE_PATTERN = re.compile(
    r"##### \[_?(?P<rating>[0-9.]+) out of 5 stars_?\s+(?P<title>.+?)\]"
)
REVIEW_DATE_PATTERN = re.compile(r"Reviewed in India on (.+?)(?:Size:|Colour:|Verified Purchase|$)")
ASPECT_LINE_PATTERN = re.compile(
    r"(?P<total>\d+)\s+customers mention\s+\"?(?P<aspect>[A-Za-z ]+)\"?"
    r"(?P<positive>\d+)\s+positive\s+(?P<negative>\d+)\s+negative",
    re.IGNORECASE,
)


@dataclass
class SearchProduct:
    brand: str
    asin: str
    title: str
    url: str
    search_rating: float | None
    search_review_count: float | None
    search_price: float | None


def _fetch_text(url: str, *, sleep_seconds: float = 0.6, retries: int = 3) -> str:
    proxied = url if url.startswith(TEXT_PROXY_PREFIX) else f"{TEXT_PROXY_PREFIX}{url}"
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = requests.get(proxied, timeout=45)
            response.raise_for_status()
            time.sleep(sleep_seconds)
            return response.text
        except requests.RequestException as error:
            last_error = error
            time.sleep(sleep_seconds * (attempt + 1))
    assert last_error is not None
    raise last_error


def _normalize_brand(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _extract_number(raw: str | None) -> float | None:
    if not raw:
        return None
    text = raw.replace(",", "").strip().lower()
    multiplier = 1.0
    if text.endswith("k"):
        multiplier = 1000.0
        text = text[:-1]
    elif text.endswith("m"):
        multiplier = 1_000_000.0
        text = text[:-1]
    try:
        return float(text) * multiplier
    except ValueError:
        return None


def _extract_price(line: str) -> float | None:
    match = PRICE_PATTERN.search(line)
    return _extract_number(match.group(1)) if match else None


def _extract_search_cards(markdown: str, brand: str) -> list[SearchProduct]:
    brand_key = _normalize_brand(brand)
    products: list[SearchProduct] = []
    seen_asins: set[str] = set()

    for match in SEARCH_CARD_PATTERN.finditer(markdown):
        asin = match.group("asin")
        if asin in seen_asins:
            continue
        title = re.sub(r"\s+", " ", match.group("title")).strip()
        context_prefix = markdown[max(0, match.start() - 120):match.start()]
        context_body = match.group("body")[:120]
        context = _normalize_brand(f"{context_prefix} {title} {context_body}")
        if brand_key not in context:
            continue

        body = match.group("body")
        star_match = STAR_PATTERN.search(body)
        count_match = RATING_COUNT_PATTERN.search(body)
        price = None
        for line in body.splitlines():
            if "₹" in line:
                price = _extract_price(line)
                if price is not None:
                    break

        products.append(
            SearchProduct(
                brand=brand,
                asin=asin,
                title=title,
                url=_canonical_product_url(match.group("url")),
                search_rating=float(star_match.group(1)) if star_match else None,
                search_review_count=_extract_number(count_match.group(1)) if count_match else None,
                search_price=price,
            )
        )
        seen_asins.add(asin)

    return products


def _canonical_product_url(url: str) -> str:
    asin_match = ASIN_PATTERN.search(url)
    if not asin_match:
        return url
    asin = asin_match.group(1)
    slug_match = re.search(r"amazon\.in/([^/]+)/dp/", url)
    slug = slug_match.group(1) if slug_match else asin
    return f"https://www.amazon.in/{slug}/dp/{asin}"


def _extract_product_table(markdown: str) -> dict[str, str]:
    details: dict[str, str] = {}
    for line in markdown.splitlines():
        match = TABLE_ROW_PATTERN.match(line.strip())
        if match:
            key = match.group(1).strip()
            value = match.group(2).strip()
            details[key] = value
    return details


def _extract_visible_reviews(markdown: str, asin: str, limit: int) -> list[dict[str, object]]:
    lines = markdown.splitlines()
    reviews: list[dict[str, object]] = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if "##### [_" not in line or "Reviewed in India on" not in line:
            i += 1
            continue

        title_match = REVIEW_TITLE_PATTERN.search(line)
        date_match = REVIEW_DATE_PATTERN.search(line)
        body = ""
        for j in range(i + 1, min(i + 6, len(lines))):
            candidate = lines[j].strip()
            if candidate.startswith("Reviewed in India on "):
                body = re.sub(r"\s+", " ", candidate).strip()
                body = re.sub(r"^Reviewed in India on [^ ]+(?:.*?\d{4})\s*", "", body)
                break

        if title_match:
            reviews.append(
                {
                    "asin": asin,
                    "review_title": title_match.group("title").strip(),
                    "review_rating": float(title_match.group("rating")),
                    "review_date": date_match.group(1).strip() if date_match else "",
                    "review_text": body.strip(),
                }
            )
        if len(reviews) >= limit:
            break
        i += 1

    return reviews


def _extract_aspect_mentions(markdown: str, asin: str) -> list[dict[str, object]]:
    mentions: list[dict[str, object]] = []
    for match in ASPECT_LINE_PATTERN.finditer(markdown):
        mentions.append(
            {
                "asin": asin,
                "aspect": match.group("aspect").strip().title(),
                "mentions": int(match.group("total")),
                "positive_mentions": int(match.group("positive")),
                "negative_mentions": int(match.group("negative")),
            }
        )
    return mentions


def _parse_size_category(title: str, details: dict[str, str]) -> str:
    raw = f"{title} {details.get('Size', '')}".lower()
    if "cabin" in raw or "carry" in raw or "55cm" in raw or "56cm" in raw:
        return "Cabin"
    if "medium" in raw or "66cm" in raw or "67cm" in raw:
        return "Medium"
    if "large" in raw or "75cm" in raw or "77cm" in raw or "79cm" in raw:
        return "Large"
    if "set of" in raw:
        return "Set"
    return "Other"


def _parse_product_page(product: SearchProduct, markdown: str) -> tuple[dict[str, object], list[dict[str, object]], list[dict[str, object]]]:
    lines = markdown.splitlines()
    title = product.title
    for line in lines[:20]:
        if line.startswith("# ") and " : Amazon.in" in line:
            title = line[2:].split(" : Amazon.in", 1)[0].strip()
            break

    table = _extract_product_table(markdown)

    current_price = None
    list_price = None
    discount_percent = None
    for idx, line in enumerate(lines):
        if current_price is None and "with" in line and "savings" in line and "₹" in line:
            current_price = _extract_price(line)
            discount_match = DISCOUNT_PATTERN.search(line)
            discount_percent = abs(float(discount_match.group(1))) if discount_match else None
        if list_price is None and "M.R.P." in line:
            list_price = _extract_price(line)

    rating = product.search_rating
    review_count = product.search_review_count
    rating_line = next((line for line in lines if "#averageCustomerReviewsAnchor" in line), "")
    if rating_line:
        star_match = STAR_PATTERN.search(rating_line)
        if star_match:
            rating = float(star_match.group(1))
        count_match = RATING_COUNT_PATTERN.search(rating_line)
        if count_match:
            review_count = _extract_number(count_match.group(1))

    visible_reviews = _extract_visible_reviews(markdown, product.asin, DEFAULT_VISIBLE_REVIEWS_PER_PRODUCT)
    aspect_mentions = _extract_aspect_mentions(markdown, product.asin)

    record = {
        "brand": product.brand,
        "asin": product.asin,
        "product_title": title,
        "product_url": product.url,
        "current_price": current_price or product.search_price,
        "list_price": list_price,
        "discount_percent": discount_percent,
        "rating": rating,
        "review_count": review_count,
        "size_category": _parse_size_category(title, table),
        "size_label": table.get("Size", ""),
        "outer_material": table.get("Outer Material Type(s)", ""),
        "seller": table.get("Manufacturer", ""),
        "raw_visible_review_count": len(visible_reviews),
    }
    return record, visible_reviews, aspect_mentions


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def scrape_brand_products(brand: str, products_per_brand: int = DEFAULT_PRODUCTS_PER_BRAND) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    query = quote_plus(f"{brand} luggage")
    search_url = SEARCH_URL_TEMPLATE.format(query=query)
    search_markdown = _fetch_text(search_url)
    _write_text(RAW_DIR / "search" / f"{brand.lower().replace(' ', '_')}.md", search_markdown)

    search_cards = _extract_search_cards(search_markdown, brand)
    products: list[dict[str, object]] = []
    reviews: list[dict[str, object]] = []
    aspect_mentions: list[dict[str, object]] = []
    selected: list[SearchProduct] = []

    for search_product in search_cards:
        if len(products) >= products_per_brand:
            break
        try:
            markdown = _fetch_text(search_product.url)
        except requests.RequestException:
            continue
        _write_text(RAW_DIR / "products" / f"{search_product.asin}.md", markdown)
        product_record, review_rows, aspect_rows = _parse_product_page(search_product, markdown)
        products.append(product_record)
        selected.append(search_product)
        for review in review_rows:
            review["brand"] = brand
            review["product_title"] = product_record["product_title"]
        for aspect in aspect_rows:
            aspect["brand"] = brand
            aspect["product_title"] = product_record["product_title"]
        reviews.extend(review_rows)
        aspect_mentions.extend(aspect_rows)

    _write_text(
        RAW_DIR / "search" / f"{brand.lower().replace(' ', '_')}_cards.json",
        json.dumps([card.__dict__ for card in selected], indent=2),
    )

    return products, reviews, aspect_mentions


def scrape_all_brands(brands: Iterable[str] = BRANDS) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    all_products: list[dict[str, object]] = []
    all_reviews: list[dict[str, object]] = []
    all_aspects: list[dict[str, object]] = []

    for brand in brands:
        products, reviews, aspect_mentions = scrape_brand_products(brand)
        all_products.extend(products)
        all_reviews.extend(reviews)
        all_aspects.extend(aspect_mentions)

    return all_products, all_reviews, all_aspects

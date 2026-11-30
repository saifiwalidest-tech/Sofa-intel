"""Parallel Internet Research Swarm (inspired by GPT-Researcher Multi-Agent architecture).
Plans sub-queries, executes concurrent web discovery, deduplicates URLs, and extracts
Algerian phone numbers, prices, and Google Maps coordinates.
Copyright (c) 2026 saifiwalid.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote_plus
import re

from app.services.geo_algeria import WILAYA_BY_CODE


def format_dz_phone(raw: str) -> str:
    """Normalize Algerian phone numbers into clean readable format."""
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("213") and len(digits) >= 12:
        digits = "0" + digits[3:]
    if len(digits) == 10 and digits.startswith(("05", "06", "07")):
        return f"{digits[:4]} {digits[4:6]} {digits[6:8]} {digits[8:10]}"
    if len(digits) == 9 and digits.startswith(("02", "03", "04")):
        return f"{digits[:3]} {digits[3:5]} {digits[5:7]} {digits[7:9]}"
    return raw.strip()


def build_swarm_subqueries(base_query: str, wilaya_code: str | None = None, commune: str | None = None, platform: str | None = None) -> list[dict]:
    """Planner: decompose a single search into 4 parallel specialized web queries."""
    loc = ""
    if wilaya_code and wilaya_code in WILAYA_BY_CODE:
        w = WILAYA_BY_CODE[wilaya_code]
        loc = f"{commune} {w['name_fr']}" if commune else w["name_fr"]

    site_filter = ""
    if platform in ("facebook_marketplace", "facebook_page"):
        site_filter = "site:facebook.com"
    elif platform == "instagram":
        site_filter = "site:instagram.com"
    elif platform == "tiktok":
        site_filter = "site:tiktok.com"
    elif platform == "ouedkniss":
        site_filter = "site:ouedkniss.com"

    return [
        {"worker": "factories", "q": f"fabricant atelier salon canape {loc} algerie telephone {site_filter}".strip()},
        {"worker": "showrooms", "q": f"showroom magasin meuble salon {loc} algerie adresse {site_filter}".strip()},
        {"worker": "social_offers", "q": f"{base_query} {loc} salon D36 {site_filter}".strip()},
        {"worker": "marketplace", "q": f"salon canape {loc} site:ouedkniss.com OR site:facebook.com".strip()},
    ]


def run_parallel_research_swarm(search_fn, base_query: str, wilaya_code: str | None = None, commune: str | None = None, platform: str | None = None, max_results: int = 12) -> dict:
    """Execute sub-queries concurrently and merge deduplicated results."""
    subqueries = build_swarm_subqueries(base_query, wilaya_code=wilaya_code, commune=commune, platform=platform)
    seen_urls: set[str] = set()
    merged_items: list[dict] = []
    errors: list[dict] = []

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(search_fn, sq["q"], wilaya_code, platform, 5): sq["worker"]
            for sq in subqueries
        }
        for fut in as_completed(futures):
            worker_name = futures[fut]
            try:
                res = fut.result()
                if not res.get("ok") and res.get("error"):
                    errors.append({"worker": worker_name, **res["error"]})
                    continue
                for item in res.get("items", []):
                    url = item.get("url", "")
                    if not url or url in seen_urls:
                        continue
                    seen_urls.add(url)
                    loc_hint = WILAYA_BY_CODE[wilaya_code]["name_fr"] if wilaya_code and wilaya_code in WILAYA_BY_CODE else "Algeria"
                    if commune:
                        loc_hint = f"{commune} {loc_hint}"
                    maps_q = quote_plus(f"{item.get('title', '')} {loc_hint} Algeria")
                    raw_phones = re.findall(r"(?:\+213|0)\s*[234567]\d(?:[\s.-]*\d{2}){3,4}", f"{item.get('title', '')} {item.get('snippet', '')}")
                    item["phones"] = [format_dz_phone(p) for p in dict.fromkeys(raw_phones)][:3]
                    item["google_maps_url"] = f"https://www.google.com/maps/search/?api=1&query={maps_q}"
                    item["discovery_channel"] = worker_name
                    merged_items.append(item)
            except Exception as exc:
                errors.append({"worker": worker_name, "code": "WORKER_ERROR", "message": str(exc)[:120]})

    # Prioritize items that contain real phone numbers
    merged_items.sort(key=lambda x: (-len(x.get("phones", [])), -(1 if x.get("extracted_price_dzd") else 0)))
    return {
        "ok": len(merged_items) > 0 or len(errors) == 0,
        "items": merged_items[:max_results],
        "subqueries_count": len(subqueries),
        "error": errors[0] if not merged_items and errors else None,
    }

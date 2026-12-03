import json
import os
import re
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

try:
    from playwright.sync_api import sync_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-HK,zh;q=0.9,en;q=0.8",
}

MODELS = [
    {
        "id": "slim_digital",
        "name": "PS5 Slim 數位版",
        "subtitle": "825GB (CFI-2118B01)",
        "msrp": 4257,
        "min_p": 3500,
        "max_p": 8500,
        "targets": [
            {
                "store": "Sony Store 官方網店",
                "type": "官方直營",
                "url": "https://www.sony.com.hk/product/details/productpage.jsp?modelCode=27446186&lang=zh",
                "extractor": "generic",
                "in_keywords": ["加入購物車", "立即購買", "訂購"],
            },
            {
                "store": "豐澤 Fortress",
                "type": "大型連鎖 (網購/門市)",
                "url": "https://www.fortress.com.hk/zh-hk/product/playstation-5-ps5-slim-%E6%95%B8%E4%BD%8D%E7%89%88%E4%B8%BB%E6%A9%9F-825gb-cfi-2118b01/p/BP_13989348?variant=13989348",
                "extractor": "generic",
                "in_keywords": ["加入購物車"],
            },
            {
                "store": "百老匯 Broadway",
                "type": "大型連鎖 (搜尋實時抓價)",
                "url": "https://www.broadwaylifestyle.com/hk_tc/catalogsearch/result/?q=PlayStation+5+Slim",
                "extractor": "broadway_search",
                "include_any": ["數位", "digital", "2118b", "2018b"],
                "exclude_any": ["光碟", "disc", "pro", "手掣", "護蓋", "直立架", "充電", "套裝", "同捆", "bundle"],
            },
            {
                "store": "友和 YOHO",
                "type": "大型連鎖 (網購/門市)",
                "url": "https://www.yohohongkong.com/zh-hk/product/400737-%E7%B4%A2%E5%B0%BC-Sony-PlayStation-5-Slim-%E6%95%B8%E4%BD%8D%E7%89%88%E9%81%8A%E6%88%B2%E4%B8%BB%E6%A9%9F-CFI-2118B01-825GB-%E6%96%B0%E5%8C%85%E8%A3%9D-%E9%A6%99%E6%B8%AF%E8%A1%8C%E8%B2%A8",
                "extractor": "jsonld",
            },
            {
                "store": "OpenShop (2000Fun)",
                "type": "電玩連鎖 (網購/門市)",
                "url": "https://www.openshop.com.hk/product/30070",
                "extractor": "openshop",
            },
            {
                "store": "BuyGame2",
                "type": "電玩專賣 (網購/門市)",
                "url": "https://www.buygame2.com/products/ps5-%E8%96%84%E7%89%88%E4%B8%BB%E6%A9%9F-%E6%95%B8%E7%A2%BC%E4%B8%8B%E8%BC%89%E7%89%88-825gb-%E9%A6%99%E6%B8%AF%E7%89%88-46450",
                "extractor": "jsonld",
            },
            {
                "store": "Price.com.hk (全港格價)",
                "type": "行/水貨格價參考",
                "url": "https://www.price.com.hk/product.php?p=602970",
                "extractor": "price_hk",
            },
        ],
    },
    {
        "id": "slim_disc",
        "name": "PS5 Slim 光碟版",
        "subtitle": "1TB (CFI-2118A01)",
        "msrp": 4730,
        "min_p": 4000,
        "max_p": 9500,
        "targets": [
            {
                "store": "PlayStation 香港官網",
                "type": "官方購買入口",
                "url": "https://www.playstation.com/zh-hant-hk/ps5/buy-now/",
                "extractor": "portal",
            },
            {
                "store": "豐澤 Fortress",
                "type": "大型連鎖 (網購/門市)",
                "url": "https://www.fortress.com.hk/zh-hk/product/playstation-5-ps5-slim-%E5%85%89%E7%A2%9F%E7%89%88%E4%B8%BB%E6%A9%9F-1tb-cfi-2118a01/p/BP_13989356?variant=13989356",
                "extractor": "generic",
                "in_keywords": ["加入購物車"],
            },
            {
                "store": "百老匯 Broadway",
                "type": "大型連鎖 (搜尋實時抓價)",
                "url": "https://www.broadwaylifestyle.com/hk_tc/catalogsearch/result/?q=PlayStation+5+Slim",
                "extractor": "broadway_search",
                "include_any": ["光碟", "disc", "2118a", "2018a"],
                "exclude_any": ["數位", "digital", "pro", "手掣", "護蓋", "直立架", "充電", "套裝", "同捆", "bundle"],
            },
            {
                "store": "友和 YOHO",
                "type": "大型連鎖 (網購/門市)",
                "url": "https://www.yohohongkong.com/zh-hk/product/111667-%E7%B4%A2%E5%B0%BC-Sony-PlayStation-5-Slim-%E5%85%89%E7%A2%9F%E6%A9%9F%E7%89%88%E9%81%8A%E6%88%B2%E4%B8%BB%E6%A9%9F-%E6%90%AD%E8%BC%89Ultra-HD-Blu-ray-%E9%A6%99%E6%B8%AF%E8%A1%8C%E8%B2%A8",
                "extractor": "jsonld",
            },
            {
                "store": "OpenShop (2000Fun)",
                "type": "電玩連鎖 (網購/門市)",
                "url": "https://www.openshop.com.hk/product/30065",
                "extractor": "openshop",
            },
            {
                "store": "Price.com.hk (全港格價)",
                "type": "行/水貨格價參考",
                "url": "https://www.price.com.hk/product.php?p=602959",
                "extractor": "price_hk",
            },
        ],
    },
    {
        "id": "ps5_pro",
        "name": "PS5 Pro",
        "subtitle": "2TB (CFI-7022B01 / 7122B01)",
        "msrp": 6502,
        "min_p": 5200,
        "max_p": 18000,
        "targets": [
            {
                "store": "PlayStation 香港官網",
                "type": "官方產品入口",
                "url": "https://www.playstation.com/zh-hant-hk/ps5/ps5-pro/",
                "extractor": "portal",
            },
            {
                "store": "豐澤 Fortress",
                "type": "大型連鎖 (搜尋實時抓價)",
                "url": "https://www.fortress.com.hk/zh-hk/search/?text=PlayStation+5+Pro",
                "extractor": "generic",
                "in_keywords": ["加入購物車"],
            },
            {
                "store": "百老匯 Broadway",
                "type": "大型連鎖 (搜尋實時抓價)",
                "url": "https://www.broadwaylifestyle.com/hk_tc/catalogsearch/result/?q=PlayStation+5+Pro",
                "extractor": "broadway_search",
                "include_any": ["pro"],
                "exclude_any": ["slim", "手掣", "護蓋", "直立架", "充電", "套裝", "同捆", "bundle", "遊戲"],
            },
            {
                "store": "OpenShop (2000Fun)",
                "type": "電玩連鎖 (網購/門市)",
                "url": "https://www.openshop.com.hk/product/37069",
                "extractor": "openshop",
            },
            {
                "store": "BuyGame2",
                "type": "電玩專賣 (網購/門市)",
                "url": "https://www.buygame2.com/products/ps5-pro-2tb-%E4%B8%BB%E6%A9%9F-%E6%95%B8%E7%A2%BC%E4%B8%8B%E8%BC%89%E7%89%88-%E9%A6%99%E6%B8%AF%E7%89%88-44087",
                "extractor": "jsonld",
            },
            {
                "store": "Price.com.hk (全港格價)",
                "type": "行/水貨格價參考",
                "url": "https://www.price.com.hk/product.php?p=638498",
                "extractor": "price_hk",
            },
        ],
    },
]

WAF_INDICATORS = [
    "access denied",
    "attention required",
    "just a moment",
    "cloudflare",
    "enable javascript and cookies",
    "you don't have permission to access",
    "verify you are human",
]


def is_waf_blocked(status_code, html_text):
    if status_code in (403, 429, 503):
        return True
    lower = (html_text or "")[:8000].lower()
    if any(ind in lower for ind in WAF_INDICATORS) and len(html_text or "") < 35000:
        return True
    return False


def parse_jsonld_products(soup):
    products = []
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text() or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw.strip())
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "Product":
                products.append(item)
    return products


def to_int_price(val):
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return int(round(val))
    cleaned = re.sub(r"[^\d.]", "", str(val))
    if not cleaned:
        return None
    try:
        return int(round(float(cleaned)))
    except ValueError:
        return None


def extract_price_from_text(text, min_p, max_p):
    matches = re.findall(r"(?:HK\$|\$)\s*([1-9]\d{0,2}(?:,\d{3})+|[3-9]\d{3}|1\d{4})", text or "")
    prices = []
    for m in matches:
        v = int(m.replace(",", ""))
        if min_p <= v <= max_p:
            prices.append(v)
    return min(prices) if prices else None


def parse_jsonld_store(soup, min_p, max_p):
    products = parse_jsonld_products(soup)
    for prod in products:
        offers = prod.get("offers")
        if isinstance(offers, dict):
            offers = [offers]
        if isinstance(offers, list) and offers:
            offer = offers[0]
            price = to_int_price(offer.get("price") or offer.get("lowPrice"))
            avail = str(offer.get("availability", "")).lower()
            if price and min_p <= price <= max_p:
                if "instock" in avail:
                    return price, True, "✅ 真現貨 (可落單)", ""
                if "outofstock" in avail or "soldout" in avail or "discontinued" in avail:
                    return price, False, "❌ 暫時無貨", ""
                return price, False, "⚠️ 庫存狀態未明", ""
    # Fallback meta price
    meta_p = soup.find("meta", property=re.compile(r"(og|product):price:amount", re.I))
    if meta_p and meta_p.get("content"):
        price = to_int_price(meta_p["content"])
        if price and min_p <= price <= max_p:
            text = soup.get_text(" ")
            sold_out = any(k in text for k in ["售罄", "缺貨", "Sold Out", "Out of stock"])
            return price, not sold_out, ("❌ 暫時無貨" if sold_out else "✅ 有貨 (需核實)"), ""
    return None, False, "檢查失敗/需人工確認", "無法解析商品結構"


def parse_price_hk(soup, min_p, max_p):
    products = parse_jsonld_products(soup)
    for prod in products:
        offers = prod.get("offers")
        if isinstance(offers, dict):
            low = to_int_price(offers.get("lowPrice"))
            high = to_int_price(offers.get("highPrice"))
            cnt = offers.get("offerCount")
            if low and min_p <= low <= max_p:
                note = f"報價範圍 HK${low:,}"
                if high:
                    note += f" - HK${high:,}"
                if cnt:
                    note += f"（{cnt} 間商戶）"
                return low, True, "📊 參考格價 (行/水貨)", note
    return None, False, "參考格價 (讀取失敗)", ""


def parse_openshop(soup, page, min_p, max_p):
    price_el = soup.select_one("#product_price")
    price = to_int_price(price_el.get_text()) if price_el else None
    if price and not (min_p <= price <= max_p):
        price = None

    # Check Playwright visibility first if page is available
    is_available = False
    if page is not None:
        try:
            cart_btn = page.locator("#shopping_cart_btn, button:has-text('加入購物車')").first
            out_btn = page.locator("#shopping_cart_btn3").first
            out_visible = out_btn.count() > 0 and out_btn.is_visible()
            cart_visible = cart_btn.count() > 0 and cart_btn.is_visible()
            is_available = cart_visible and not out_visible
        except Exception:
            is_available = False
    else:
        # Static HTML fallback: inspect inline script state if present
        html_str = str(soup)
        if "product_state === 3" in html_str or "缺貨中" in html_str:
            is_available = False

    status = "✅ 真現貨 (可落單/自取)" if is_available else "❌ 暫時無貨"
    return price, is_available, status, ""


def parse_broadway_search(soup, page, target, min_p, max_p):
    include_any = [k.lower() for k in target.get("include_any", [])]
    exclude_any = [k.lower() for k in target.get("exclude_any", [])]

    # Try Playwright DOM cards first, then BeautifulSoup
    cards = soup.select(".product-item, .product-item-info, li.item.product")
    for card in cards:
        title_el = card.select_one(".product-item-link, .product-name, a[title]")
        if not title_el:
            continue
        title = " ".join(title_el.get_text(" ").split()).lower()
        if not title:
            title = (title_el.get("title") or "").lower()
        if "playstation" not in title and "ps5" not in title:
            continue
        if include_any and not any(k in title for k in include_any):
            continue
        if any(k in title for k in exclude_any):
            continue

        card_text = card.get_text(" ")
        price = extract_price_from_text(card_text, min_p, max_p)
        has_cart = "加入購物車" in card_text or "add to cart" in card_text.lower()
        out_stock = any(k in card_text for k in ["缺貨", "售罄", "Out of stock"])
        is_avail = has_cart and not out_stock
        status = "✅ 真現貨 (可落單)" if is_avail else "❌ 暫時無貨"
        return price, is_avail, status, f"匹配商品: {title[:40]}"

    return None, False, "⚠️ 未見單機獨立上架", "搜尋頁僅見套裝或配件"


def parse_generic(soup, page, target, min_p, max_p):
    # Try JSON-LD first
    price, is_avail, status, note = parse_jsonld_store(soup, min_p, max_p)
    if price is not None:
        return price, is_avail, status, note

    body_text = soup.get_text(" ")
    price = extract_price_from_text(body_text, min_p, max_p)

    has_active_btn = False
    if page is not None:
        for kw in target.get("in_keywords", ["加入購物車", "立即購買"]):
            try:
                btns = page.locator(f"button:has-text('{kw}'), a:has-text('{kw}')")
                for i in range(min(btns.count(), 6)):
                    btn = btns.nth(i)
                    if btn.is_visible():
                        disabled = btn.get_attribute("disabled")
                        cls = (btn.get_attribute("class") or "").lower()
                        if disabled is None and "disabled" not in cls and "sold" not in cls and "out" not in cls:
                            has_active_btn = True
                            break
            except Exception:
                pass
            if has_active_btn:
                break

    if has_active_btn:
        return price, True, "✅ 真現貨 (可落單/自取)", ""
    return price, False, "❌ 暫時無貨 / 需確認", ""


def fetch_http(url):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def scrape_target(target, model_cfg, context=None):
    url = target["url"]
    min_p = model_cfg["min_p"]
    max_p = model_cfg["max_p"]
    extractor = target["extractor"]

    status_code = 0
    html = ""
    page = None

    if context is not None:
        page = context.new_page()
        try:
            resp = page.goto(url, wait_until="domcontentloaded", timeout=40000)
            status_code = resp.status if resp else 0
            try:
                page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass
            page.wait_for_timeout(2500)
            html = page.content()
        except Exception:
            status_code = 0
            html = ""
    else:
        status_code, html = fetch_http(url)

    try:
        if extractor == "portal":
            return None, False, "🔗 官方購買入口 (請點擊查看)", ""

        if is_waf_blocked(status_code, html) or not html:
            note = f"HTTP {status_code} 防爬蟲攔截" if status_code else "網頁載入逾時或被攔截"
            return None, False, "🛡️ 網站防爬蟲攔截 (請直達查看)", note

        soup = BeautifulSoup(html, "html.parser")

        if extractor == "jsonld":
            return parse_jsonld_store(soup, min_p, max_p)
        elif extractor == "price_hk":
            return parse_price_hk(soup, min_p, max_p)
        elif extractor == "openshop":
            return parse_openshop(soup, page, min_p, max_p)
        elif extractor == "broadway_search":
            return parse_broadway_search(soup, page, target, min_p, max_p)
        else:
            return parse_generic(soup, page, target, min_p, max_p)
    finally:
        if page is not None:
            try:
                page.close()
            except Exception:
                pass


def load_previous_data():
    if not os.path.exists(DATA_FILE):
        return {}, None
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        return {}, None

    prev_updated_at = old.get("updated_at")
    models_prev = {}

    if "models" in old and isinstance(old["models"], dict):
        for mid, mdata in old["models"].items():
            records = {}
            for item in mdata.get("items", []):
                records[item["store"]] = {
                    "price": item.get("price"),
                    "prev_price": item.get("prev_price"),
                    "last_diff": item.get("last_diff"),
                }
            models_prev[mid] = {
                "records": records,
                "history": mdata.get("history", []),
            }
    elif "items" in old:
        # Migrate legacy single-model data.json into slim_digital
        records = {}
        for item in old.get("items", []):
            records[item["store"]] = {
                "price": item.get("price"),
                "prev_price": item.get("prev_price"),
                "last_diff": item.get("last_diff"),
            }
        models_prev["slim_digital"] = {
            "records": records,
            "history": old.get("history", []),
        }

    return models_prev, prev_updated_at


def main():
    hk_tz = timezone(timedelta(hours=8))
    now_str = datetime.now(hk_tz).strftime("%Y-%m-%d %H:%M")

    models_prev, prev_updated_at = load_previous_data()
    models_output = {}

    playwright_ctx = None
    browser = None
    context = None

    if HAS_PLAYWRIGHT:
        playwright_ctx = sync_playwright().start()
        browser = playwright_ctx.chromium.launch(
            headless=True,
            args=[
                "--headless=new",
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )
        context = browser.new_context(
            user_agent=HEADERS["User-Agent"],
            locale="zh-HK",
            viewport={"width": 1366, "height": 768},
            extra_http_headers={"Accept-Language": "zh-HK,zh;q=0.9,en;q=0.8"},
        )
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

    try:
        for model_cfg in MODELS:
            mid = model_cfg["id"]
            msrp = model_cfg["msrp"]
            prev_model = models_prev.get(mid, {})
            prev_records = prev_model.get("records", {})
            history = list(prev_model.get("history", []))

            results = []
            snapshot_prices = {}

            for target in model_cfg["targets"]:
                price, is_available, status, note = scrape_target(target, model_cfg, context)
                time.sleep(0.8)

                prev_info = prev_records.get(target["store"], {})
                last_recorded_price = prev_info.get("price")

                if price is not None and last_recorded_price is not None:
                    prev_price_used = last_recorded_price
                    last_diff = price - last_recorded_price
                else:
                    prev_price_used = prev_info.get("prev_price")
                    last_diff = prev_info.get("last_diff") if price is None else None

                premium = (price - msrp) if price is not None else None
                snapshot_prices[target["store"]] = price

                results.append({
                    "store": target["store"],
                    "type": target["type"],
                    "status": status,
                    "is_available": is_available,
                    "price": price,
                    "prev_price": prev_price_used,
                    "msrp": msrp,
                    "premium": premium,
                    "last_diff": last_diff,
                    "url": target["url"],
                    "note": note,
                })

            history.append({
                "time": now_str,
                "prices": snapshot_prices,
            })
            history = history[-120:]

            models_output[mid] = {
                "id": mid,
                "name": model_cfg["name"],
                "subtitle": model_cfg["subtitle"],
                "msrp": msrp,
                "items": results,
                "history": history,
            }
    finally:
        if browser is not None:
            browser.close()
        if playwright_ctx is not None:
            playwright_ctx.stop()

    output = {
        "updated_at": now_str,
        "prev_updated_at": prev_updated_at,
        "models": models_output,
    }

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Updated {DATA_FILE} at {now_str}")


if __name__ == "__main__":
    main()

"""
PriceIQ — Single Product Scraper (v2)
======================================
Category-aware, hyper-specific competitor search.
Removes buy box from core logic (still scraped as data only).

Usage:
    python scraper.py B08C1W5N87 39.99 16.00 24.00 34.99 --comp-mode brand --category food --subcategory snacks
"""

import requests, json, re, sys, time, os, argparse
from datetime import datetime, timezone
from bs4 import BeautifulSoup

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

SYPHOON_KEY = "fUG5oU4zytxScq4VW7pH"
SYPHOON_URL = "https://api.syphoon.com/"
OUTPUT_FILE = "scraped_data.json"
DELAY       = 1.5

# ── CATEGORY DEFINITIONS ─────────────────────────────────────────────
CATEGORY_CONFIG = {
    "food": {
        "keywords": ["food", "grocery"],
        "strip_words": {"flavor","flavour","pack","count","piece","unit","serving","organic","natural","gluten"},
        "subcategories": {
            "snacks": {
                "keywords": ["snack","chips","crackers","popcorn","pretzels"],
                "attributes": ["weight_g","calories_per_serving","serving_size_g","pack_count"],
                "search_filters": "grocery snack",
                "unit_label": "per 100g"
            },
            "beverages": {
                "keywords": ["drink","beverage","juice","soda","water","tea","coffee"],
                "attributes": ["volume_ml","calories_per_serving","pack_count"],
                "search_filters": "grocery beverage",
                "unit_label": "per ml"
            },
            "supplements": {
                "keywords": ["supplement","vitamin","protein","omega","probiotic"],
                "attributes": ["serving_count","weight_g","dosage_mg"],
                "search_filters": "health supplement",
                "unit_label": "per serving"
            },
            "pasta": {
                "keywords": ["pasta","noodle","noodles","spaghetti","penne","fusilli","rotini","macaroni","ramen","linguine","fettuccine"],
                "attributes": ["weight_oz","weight_g","protein_g","fiber_g","carb_g"],
                "search_filters": "pasta noodle",
                "unit_label": "per oz"
            },
            "condiments": {
                "keywords": ["sauce","condiment","dressing","seasoning","spice"],
                "attributes": ["weight_g","volume_ml"],
                "search_filters": "grocery condiment",
                "unit_label": "per oz"
            }
        }
    },
    "electronics": {
        "keywords": ["electronics"],
        "strip_words": {"black","white","silver","gold","space","gray","grey","compatible","works","with","for"},
        "subcategories": {
            "headphones": {
                "keywords": ["headphone","earphone","earbud","headset","over-ear","in-ear"],
                "attributes": ["driver_mm","frequency_hz","impedance_ohm","battery_hrs","wireless"],
                "search_filters": "headphones audio",
                "unit_label": "driver size"
            },
            "cables": {
                "keywords": ["cable","cord","adapter","connector","usb","hdmi","lightning"],
                "attributes": ["length_ft","length_m","transfer_speed_gbps","wattage"],
                "search_filters": "electronics cable",
                "unit_label": "per foot"
            },
            "chargers": {
                "keywords": ["charger","charging","power bank","adapter","watt"],
                "attributes": ["wattage","ports","battery_mah","wireless"],
                "search_filters": "electronics charger",
                "unit_label": "watts"
            },
            "speakers": {
                "keywords": ["speaker","bluetooth speaker","portable speaker","sound"],
                "attributes": ["watts","battery_hrs","waterproof","frequency_hz"],
                "search_filters": "bluetooth speaker",
                "unit_label": "watts"
            },
            "cameras": {
                "keywords": ["camera","webcam","lens","action camera","dash cam"],
                "attributes": ["megapixel","resolution","fps","sensor_size","zoom"],
                "search_filters": "camera photography",
                "unit_label": "megapixels"
            }
        }
    },
    "home": {
        "keywords": ["home","household"],
        "strip_words": {"set","pack","piece","unit","bundle","lot"},
        "subcategories": {
            "kitchen": {
                "keywords": ["kitchen","cookware","pan","pot","utensil","appliance"],
                "attributes": ["material","capacity_qt","dishwasher_safe","oven_safe_f"],
                "search_filters": "kitchen cookware",
                "unit_label": "capacity"
            },
            "bedding": {
                "keywords": ["bedding","sheet","pillow","blanket","duvet","mattress"],
                "attributes": ["thread_count","material","size","fill_oz"],
                "search_filters": "bedding sleep",
                "unit_label": "thread count"
            },
            "cleaning": {
                "keywords": ["cleaning","cleaner","detergent","disinfectant","wipe","mop"],
                "attributes": ["volume_oz","volume_ml","pack_count","scent"],
                "search_filters": "cleaning household",
                "unit_label": "per oz"
            },
            "storage": {
                "keywords": ["storage","organizer","bin","basket","container","shelf"],
                "attributes": ["capacity_gal","capacity_L","material","stackable","dimensions"],
                "search_filters": "storage organization",
                "unit_label": "gallon"
            }
        }
    },
    "clothing": {
        "keywords": ["clothing","apparel","fashion"],
        "strip_words": {"xs","sm","md","lg","xl","xxl","s","m","l","x","plus","size"},
        "subcategories": {
            "tops": {
                "keywords": ["shirt","t-shirt","top","blouse","polo","hoodie","sweatshirt"],
                "attributes": ["material","fit","care_instructions","gender"],
                "search_filters": "clothing tops shirt",
                "unit_label": "material %"
            },
            "bottoms": {
                "keywords": ["pants","jeans","shorts","leggings","skirt","trousers"],
                "attributes": ["material","fit","rise","inseam_in","gender"],
                "search_filters": "clothing bottoms pants",
                "unit_label": "inseam"
            },
            "shoes": {
                "keywords": ["shoes","sneakers","boots","sandals","footwear"],
                "attributes": ["material","sole","width","closure","gender"],
                "search_filters": "footwear shoes",
                "unit_label": "width"
            }
        }
    },
    "sports": {
        "keywords": ["sports","fitness","athletic"],
        "strip_words": {"set","pack","bundle","pair","unit"},
        "subcategories": {
            "supplements": {
                "keywords": ["protein","creatine","pre-workout","bcaa","amino","mass gainer"],
                "attributes": ["protein_g_per_serving","servings","calories","flavor"],
                "search_filters": "sports nutrition supplement",
                "unit_label": "per serving protein"
            },
            "equipment": {
                "keywords": ["dumbbell","barbell","resistance band","yoga mat","kettlebell","weight"],
                "attributes": ["weight_lbs","weight_kg","material","dimensions"],
                "search_filters": "fitness equipment gym",
                "unit_label": "per lb"
            },
            "apparel": {
                "keywords": ["compression","athletic","performance","moisture-wicking","running"],
                "attributes": ["material","compression_level","gender","uv_protection"],
                "search_filters": "athletic sportswear",
                "unit_label": "compression"
            }
        }
    },
    "beauty": {
        "keywords": ["beauty","personal care","cosmetics","skincare"],
        "strip_words": {"set","kit","bundle","travel","size","mini"},
        "subcategories": {
            "skincare": {
                "keywords": ["moisturizer","serum","sunscreen","cleanser","toner","retinol","spf"],
                "attributes": ["volume_ml","volume_oz","spf","skin_type","active_ingredients"],
                "search_filters": "skincare face",
                "unit_label": "per ml"
            },
            "haircare": {
                "keywords": ["shampoo","conditioner","hair mask","hair oil","hair spray"],
                "attributes": ["volume_ml","volume_oz","hair_type","sulfate_free"],
                "search_filters": "haircare hair",
                "unit_label": "per ml"
            },
            "makeup": {
                "keywords": ["foundation","lipstick","mascara","eyeshadow","concealer","blush"],
                "attributes": ["finish","coverage","shade_count","longevity"],
                "search_filters": "makeup cosmetics",
                "unit_label": "coverage"
            }
        }
    },
    "toys": {
        "keywords": ["toy","game","children","kids"],
        "strip_words": {"set","pack","bundle","piece","unit"},
        "subcategories": {
            "building": {
                "keywords": ["lego","building blocks","construction","stem","magnetic tiles"],
                "attributes": ["piece_count","age_range","dimensions","stem"],
                "search_filters": "building toy construction",
                "unit_label": "per piece"
            },
            "outdoor": {
                "keywords": ["outdoor toy","trampoline","water gun","scooter","bicycle","kite"],
                "attributes": ["age_range","weight_limit_lbs","material","assembly"],
                "search_filters": "outdoor toy kids",
                "unit_label": "weight limit"
            },
            "educational": {
                "keywords": ["educational","learning","stem","puzzle","flashcard","montessori"],
                "attributes": ["age_range","skill","piece_count","material"],
                "search_filters": "educational learning toy",
                "unit_label": "age range"
            }
        }
    },
    "automotive": {
        "keywords": ["automotive","car","vehicle","truck"],
        "strip_words": {"universal","fit","compatible","all"},
        "subcategories": {
            "accessories": {
                "keywords": ["car accessory","seat cover","floor mat","air freshener","dash cam"],
                "attributes": ["compatibility","material","dimensions","waterproof"],
                "search_filters": "car accessories interior",
                "unit_label": "compatibility"
            },
            "tools": {
                "keywords": ["car tool","jump starter","tire inflator","code reader","battery"],
                "attributes": ["voltage","amps","compatibility","capacity_mah"],
                "search_filters": "automotive tool garage",
                "unit_label": "amp"
            }
        }
    },
    "books": {
        "keywords": ["book","paperback","hardcover"],
        "strip_words": {"edition","volume","series","revised","updated"},
        "subcategories": {
            "fiction": {
                "keywords": ["novel","fiction","thriller","romance","mystery","fantasy","sci-fi"],
                "attributes": ["pages","genre","series"],
                "search_filters": "fiction novel book",
                "unit_label": "pages"
            },
            "nonfiction": {
                "keywords": ["nonfiction","biography","self-help","business","history","science"],
                "attributes": ["pages","genre"],
                "search_filters": "nonfiction book",
                "unit_label": "pages"
            }
        }
    },
    "pet": {
        "keywords": ["pet","dog","cat","animal"],
        "strip_words": {"breed","size","weight"},
        "subcategories": {
            "food": {
                "keywords": ["dog food","cat food","pet food","kibble","wet food","treats"],
                "attributes": ["weight_lbs","weight_kg","calories_per_cup","protein_pct","fat_pct","life_stage"],
                "search_filters": "pet food nutrition",
                "unit_label": "per lb"
            },
            "accessories": {
                "keywords": ["leash","collar","harness","bed","crate","carrier","toy"],
                "attributes": ["material","size","weight_limit_lbs","dimensions"],
                "search_filters": "pet accessories supply",
                "unit_label": "size"
            },
            "health": {
                "keywords": ["flea","tick","heartworm","supplement","dental","grooming"],
                "attributes": ["weight_range_lbs","doses","active_ingredients"],
                "search_filters": "pet health care",
                "unit_label": "per dose"
            }
        }
    }
}

# ── FETCH ─────────────────────────────────────────────────────
MARKETPLACE_URLS = {
    "com": "https://www.amazon.com",
    "co.uk": "https://www.amazon.co.uk",
    "ca": "https://www.amazon.ca",
    "com.au": "https://www.amazon.com.au",
    "de": "https://www.amazon.de",
    "fr": "https://www.amazon.fr",
    "in": "https://www.amazon.in",
    "co.jp": "https://www.amazon.co.jp",
    "es": "https://www.amazon.es",
    "it": "https://www.amazon.it",
}

def get_base_url(marketplace="com"):
    return MARKETPLACE_URLS.get(marketplace, "https://www.amazon.com")

def fetch(url, zipcode=""):
    for attempt in range(3):
        try:
            payload = {"url": url, "key": SYPHOON_KEY, "method": "GET"}
            if zipcode:
                payload["zipcode"] = zipcode
            r = requests.post(SYPHOON_URL,
                json=payload,
                headers={"Content-Type": "application/json"}, timeout=30)
            if r.status_code == 200:
                if len(r.text) < 3000 and "Page Not Found" in r.text:
                    print(f"    ⚠ Bot-blocked")
                    return None
                return r.text
            elif r.status_code == 429:
                print("    ⚠ Rate limited, waiting 5s...")
                time.sleep(5)
            elif r.status_code == 401:
                print("    ✗ Invalid API key"); sys.exit(1)
            else:
                print(f"    ✗ HTTP {r.status_code}")
                return None
        except Exception as e:
            print(f"    ✗ {e}")
            if attempt < 2: time.sleep(2)
    return None

# ── PARSERS ───────────────────────────────────────────────────
def get_price(soup):
    price_el = soup.find("span", class_="a-price")
    if price_el:
        whole = price_el.find("span", class_="a-price-whole")
        frac  = price_el.find("span", class_="a-price-fraction")
        if whole:
            try:
                w = whole.text.strip().replace(",", "").rstrip(".")
                f = frac.text.strip() if frac else "00"
                return float(f"{w}.{f}")
            except: pass
    for pid in ["apexPriceToPay", "priceblock_ourprice", "priceblock_dealprice"]:
        el = soup.find(id=pid)
        if el:
            m = re.search(r"\$([\d,]+\.[\d]{2})", el.text)
            if m: return float(m.group(1).replace(",", ""))
    for s in soup.find_all("script"):
        t = s.string or ""
        m = re.search(r'"priceAmount"\s*:\s*([\d.]+)', t)
        if m: return float(m.group(1))
    return None

def get_title(soup):
    el = soup.find(id="productTitle")
    if el: return el.text.strip()
    og = soup.find("meta", property="og:title")
    if og: return og.get("content", "").strip()
    return None

def get_brand(soup):
    el = soup.find(id="bylineInfo")
    if el:
        return el.text.strip().replace("Visit the ", "").replace(" Store", "").replace("Brand: ", "").strip()
    el = soup.find(id="brand")
    if el: return el.text.strip()
    for row in soup.find_all("tr"):
        th = row.find("th"); td = row.find("td")
        if th and td and "brand" in th.text.lower():
            return td.text.strip()
    return None

def get_category(soup):
    bc = soup.find(id="wayfinding-breadcrumbs_feature_div")
    if bc:
        items = [a.text.strip() for a in bc.find_all("a") if a.text.strip()]
        if items: return " > ".join(items)
    el = soup.find(id="nav-subnav")
    if el:
        a = el.find("a", class_="nav-a")
        if a: return a.text.strip()
    return "Unknown"

def get_rating(soup):
    for el in soup.find_all("span", class_="a-icon-alt"):
        text = el.text.strip()
        if "out of 5" in text:
            m = re.search(r"([\d.]+)\s*out of", text)
            if m: return float(m.group(1))
    return None

def get_reviews(soup):
    el = soup.find(id="acrCustomerReviewText") or soup.select_one("span[data-hook='total-review-count']")
    if el:
        m = re.search(r"([\d,]+)", el.text)
        if m: return int(m.group(1).replace(",", ""))
    return None

def get_stock(soup):
    el = soup.find(id="availability")
    if el:
        t = el.text.strip().lower()
        if "in stock"    in t: return "in"
        if "only"        in t: return "low"
        if "unavailable" in t or "out of stock" in t: return "oos"
    if soup.find(id="add-to-cart-button"): return "in"
    return "oos"

def get_seller_count(soup):
    for pat in [r"(\d+)\s+new", r"(\d+)\s+offer", r"See all (\d+)"]:
        el = soup.find(string=re.compile(pat, re.I))
        if el:
            m = re.search(pat, str(el), re.I)
            if m: return int(m.group(1))
    a = soup.find("a", href=re.compile(r"offer-listing"))
    if a:
        m = re.search(r"(\d+)", a.text)
        if m: return int(m.group(1))
    return 0

def get_images(soup):
    images = []
    for pid in ["landingImage", "imgBlkFront"]:
        el = soup.find(id=pid)
        if el:
            url = el.get("data-old-hires") or el.get("src")
            if url and url not in images: images.append(url)
    for s in soup.find_all("script"):
        t = s.string or ""
        for m in re.finditer(r'"hiRes"\s*:\s*"(https://[^"]+)"', t):
            url = m.group(1)
            if url not in images: images.append(url)
    og = soup.find("meta", property="og:image")
    if og and og.get("content") and og["content"] not in images:
        images.append(og["content"])
    return images[:8]

def get_bullets(soup):
    bullets = []
    ul = soup.find(id="feature-bullets") or soup.find("div", id="featurebullets_feature_div")
    if ul:
        for li in ul.find_all("li"):
            text = li.text.strip()
            if text and len(text) > 5 and "›" not in text:
                bullets.append(text)
    return bullets[:10]

def get_description(soup):
    for pid in ["productDescription", "aplus_feature_div", "bookDescription_feature_div"]:
        el = soup.find(id=pid)
        if el:
            text = el.get_text(separator=" ", strip=True)
            if len(text) > 30: return text[:1000]
    return None

def get_asin_confirmed(soup):
    for row in soup.find_all("tr"):
        th = row.find("th"); td = row.find("td")
        if th and td and "asin" in th.text.lower():
            return td.text.strip()
    m = re.search(r'"ASIN"\s*:\s*"([A-Z0-9]{10})"', str(soup))
    if m: return m.group(1)
    return None

def get_price_per_unit_amazon(soup):
    for pattern in [
        r'\(\$?([\d.]+)\s*/\s*(?:fl\s*)?oz(?:ounce)?',
        r'\(\$?([\d.]+)\s*/\s*ounce',
        r'\(\$?([\d.]+)\s*/\s*count',
        r'\(\$?([\d.]+)\s*/\s*(?:100\s*)?ml',
        r'\(\$?([\d.]+)\s*/\s*gram',
        r'\(\$?([\d.]+)\s*/\s*pound',
        r'\(\$?([\d.]+)\s*/\s*liter',
    ]:
        m = re.search(pattern, str(soup), re.I)
        if m:
            try: return float(m.group(1))
            except: pass
    return None

def get_price_unit_label(soup):
    m = re.search(r'\(\$?[\d.]+\s*/\s*([\w\s]+)\)', str(soup), re.I)
    if m: return m.group(1).strip().lower()
    return None

def get_also_bought(soup, limit=20):
    also_bought = []
    seen = set()
    carousels = (
        soup.select('[id*="similarities_feature_div"] [data-asin]') +
        soup.select('[id*="also-bought"] [data-asin]') +
        soup.select('[id*="customers-who-bought"] [data-asin]') +
        soup.select('[id*="purchase-sims"] [data-asin]') +
        soup.select('[id*="PurchaseSimsBundle"] [data-asin]') +
        soup.select('div[data-component-type="s-product-image"][data-asin]') +
        soup.select('[cel_widget_id*="MAIN-ALSO_BOUGHT"] [data-asin]')
    )
    for el in carousels:
        asin = el.get('data-asin', '').strip()
        if not asin or len(asin) != 10 or asin in seen:
            continue
        seen.add(asin)
        name = None
        for sel in ['img[alt]', 'span.a-truncate-cut', '.p13n-sc-truncate']:
            sub = el.select_one(sel)
            if sub:
                name = sub.get('alt') or sub.get_text(strip=True)
                if name and len(name) > 5: break
        price = None
        price_el = el.select_one('.a-price .a-offscreen') or el.select_one('.a-price-whole')
        if price_el:
            m = re.search(r'[\d,]+\.?\d*', price_el.get_text())
            if m:
                try: price = float(m.group().replace(',',''))
                except: pass
        rating = None
        rating_el = el.select_one('.a-icon-alt')
        if rating_el:
            m = re.search(r'([\d.]+)', rating_el.get_text())
            if m:
                try: rating = float(m.group(1))
                except: pass
        if asin and (name or price):
            also_bought.append({
                'asin': asin,
                'name': name or f'ASIN {asin}',
                'price': price,
                'rating': rating,
                'source': 'also_bought'
            })
        if len(also_bought) >= limit:
            break
    print(f"    Also-bought carousel: {len(also_bought)} ASINs found")
    return also_bought


# ── CATEGORY DETECTION ────────────────────────────────────────
def detect_category(amazon_cat_str, title, brand):
    combined = (amazon_cat_str + " " + (title or "")).lower()
    for cat_key, cfg in CATEGORY_CONFIG.items():
        for kw in cfg["keywords"]:
            if kw in combined:
                return cat_key
    return "general"

def detect_subcategory(category, title, bullets):
    cfg = CATEGORY_CONFIG.get(category)
    if not cfg: return ""
    combined = (title or "").lower() + " " + " ".join(bullets or []).lower()
    for sub_key, sub_cfg in cfg.get("subcategories", {}).items():
        for kw in sub_cfg["keywords"]:
            if kw in combined:
                return sub_key
    return ""


# ── PRODUCT FORMAT DETECTION ──────────────────────────────────
FORMAT_PATTERNS = {
    'bottle':      ['bottle','bottles','btl'],
    'can':         ['can ','cans ','canned',' can,','energy drink',' can"'],
    'pouch':       ['pouch','pouches','packet','packets','sachet'],
    'carton':      ['carton','cartons','tetra','juice box'],
    'jug':         ['jug','gallon jug'],
    'bar':         ['bar ','bars ','granola bar','protein bar','energy bar','cereal bar'],
    'stick':       ['stick ','sticks ','meat stick','beef stick','snack stick','slim jim'],
    'jerky':       ['jerky','biltong'],
    'chip':        ['chip ','chips ','crisps',' chips,','cracklin'],
    'cookie':      ['cookie','cookies','biscuit','biscuits','wafer','wafers','thin crispy','thin & crispy'],
    'cracker':     ['cracker','crackers','rice cake','rice cakes'],
    'powder':      ['powder','powdered','mix ','protein powder','whey powder'],
    'gummy':       ['gummy','gummies','gummi','chew','chews','chewy'],
    'candy':       ['candy','candies','sweet ','sweets'],
    'wrap':        ['wrap','wraps','tortilla'],
    'noodle':      ['noodle','noodles','ramen','pasta','spaghetti','fettuccine'],
    'rice':        ['rice ','risotto'],
    'cereal':      ['cereal','granola','oatmeal','oats','muesli'],
    'canister':    ['canister','tub ','tubs ','container','jar ','jars '],
    'bag':         ['bag ','bags ','pouch','resealable bag'],
    'box':         ['box ','boxes ','pack of','count box'],
    'cable':       ['cable','cord','wire'],
    'earbud':      ['earbud','earbuds','in-ear','airpod'],
    'headphone':   ['headphone','headphones','over-ear','on-ear'],
    'charger':     ['charger','charging','power adapter'],
    'speaker':     ['speaker','speakers'],
}

FORMAT_COMPATIBLE = {
    'bottle':   {'bottle','can','pouch','carton'},
    'can':      {'bottle','can','pouch','carton'},
    'pouch':    {'bottle','can','pouch','carton','bag'},
    'bar':      {'bar'},
    'stick':    {'stick'},
    'jerky':    {'jerky'},
    'chip':     {'chip','cracker'},
    'cookie':   {'cookie','cracker'},
    'cracker':  {'chip','cracker','cookie'},
    'powder':   {'powder','canister'},
    'gummy':    {'gummy','candy'},
    'candy':    {'gummy','candy'},
    'noodle':   {'noodle'},
    'rice':     {'rice','canister','bag'},
    'cereal':   {'cereal','canister','bag','box'},
    'canister': {'canister','tub','bag','box'},
    'bag':      {'bag','box','canister','pouch'},
    'box':      {'box','bag','canister'},
    'cable':    {'cable'},
    'earbud':   {'earbud'},
    'headphone':{'headphone'},
    'charger':  {'charger'},
    'speaker':  {'speaker'},
}

def detect_format(text):
    text_lower = (text or '').lower()
    for fmt, patterns in FORMAT_PATTERNS.items():
        for p in patterns:
            if p in text_lower:
                return fmt
    return None

def formats_compatible(fmt1, fmt2):
    if fmt1 is None or fmt2 is None:
        return True
    if fmt1 == fmt2:
        return True
    compatible = FORMAT_COMPATIBLE.get(fmt1, set())
    return fmt2 in compatible

# ── SPEC EXTRACTOR ────────────────────────────────────────────
NUTRITION_CONTEXT = {
    'protein','fat','carb','carbs','carbohydrate','carbohydrates',
    'fiber','fibre','sugar','sugars','sodium','calcium','iron','potassium',
    'cholesterol','calorie','calories','saturated','trans','caffeine',
    'vitamin','mineral','omega','bcaa','amino','creatine','collagen',
    'prote','prot',
}

def is_nutrition_fact(number_str, text, match_start, match_end):
    after = text[match_end:match_end + 20].strip().lower()
    first_word = re.sub(r'[^a-z]', '', re.split(r'[\s,|;(\-]', after)[0])
    return first_word in NUTRITION_CONTEXT


def extract_specs(text):
    text_lower = text.lower()
    specs = {}
    tokens = set()

    gram_candidates = []
    for m in re.finditer(r'(\d+(?:\.\d+)?)\s*(?:gram|grams|gr\b|g\b)', text_lower):
        val = float(m.group(1))
        if not is_nutrition_fact(m.group(1), text_lower, m.start(), m.end()):
            gram_candidates.append((val, m.group(0).strip(), m.start()))

    if gram_candidates:
        gram_candidates.sort(key=lambda x: x[2])
        best_val, best_tok, _ = gram_candidates[-1]
        specs['weight_g'] = best_val
        tokens.add(best_tok)

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:kilogram|kilograms|kg\b)', text_lower)
    if m:
        specs['weight_kg'] = float(m.group(1))
        specs['weight_g']  = float(m.group(1)) * 1000
        tokens.discard(next((t for t in tokens if t.endswith('g')), None))
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:pound|pounds|lbs?\b)', text_lower)
    if m and not is_nutrition_fact(m.group(1), text_lower, m.start(), m.end()):
        specs['weight_lbs'] = float(m.group(1))
        if 'weight_g' not in specs or specs.get('weight_g', 0) < float(m.group(1)) * 400:
            specs['weight_g'] = float(m.group(1)) * 453.6
        tokens.add(m.group(0).strip())

    for m in re.finditer(r'(\d+(?:\.\d+)?)\s*oz\b', text_lower):
        before_char = text_lower[max(0, m.start()-3):m.start()].strip()
        if before_char.endswith('fl') or before_char.endswith('fluid'):
            continue
        val = float(m.group(1))
        if not is_nutrition_fact(m.group(1), text_lower, m.start(), m.end()):
            if 'weight_g' not in specs:
                specs['weight_oz'] = val
                specs['weight_g']  = val * 28.35
                tokens.add(m.group(0).strip())
            break

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:milliliter|millilitre|ml\b)', text_lower)
    if m:
        specs['volume_ml'] = float(m.group(1))
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:liter|litre|liters|litres|l\b)(?!\w)', text_lower)
    if m:
        specs['volume_ml'] = float(m.group(1)) * 1000
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:fl\.?\s*oz|fluid\s*oz)', text_lower)
    if m:
        specs['volume_ml'] = float(m.group(1)) * 29.57
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+)\s*(?:pack|ct\b|count|piece|pieces|pcs?\b|units?)', text_lower)
    if m:
        specs['pack_count'] = int(m.group(1))
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:feet|foot|ft\b)', text_lower)
    if m:
        specs['length_ft'] = float(m.group(1))
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:inch|inches|in\b|")', text_lower)
    if m:
        specs['length_in'] = float(m.group(1))
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:watt|watts|w\b)(?!ire|ork|ith)', text_lower)
    if m:
        specs['wattage'] = float(m.group(1))
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:megapixel|mp\b)', text_lower)
    if m:
        specs['megapixel'] = float(m.group(1))
        tokens.add(m.group(0).strip())

    m = re.search(r'(\d+)\s*(?:mah\b)', text_lower)
    if m:
        specs['mah'] = int(m.group(1))
        tokens.add(m.group(0).strip())

    return specs, tokens


def normalize_price_per_unit(price, specs):
    pack = specs.get('pack_count', 1) or 1
    weight = specs.get('weight_g', 0)
    volume = specs.get('volume_ml', 0)
    price_per_unit = price / pack
    if weight > 0 and pack == 1:
        per_100g = (price / weight) * 100
        return price_per_unit, f"${price_per_unit:.2f}/unit · ${per_100g:.2f}/100g"
    elif volume > 0 and pack == 1:
        per_100ml = (price / volume) * 100
        return price_per_unit, f"${price_per_unit:.2f}/unit · ${per_100ml:.2f}/100ml"
    elif pack > 1:
        return price_per_unit, f"${price_per_unit:.2f}/unit ({pack}-pack)"
    else:
        return price_per_unit, f"${price_per_unit:.2f}/unit"


def specs_compatible(my_specs, comp_name, tolerance=0.50):
    if not my_specs:
        return True, "no specs to match"
    comp_specs, _ = extract_specs(comp_name)
    my_pack  = my_specs.get('pack_count', 1)
    cmp_pack = comp_specs.get('pack_count', None)
    if cmp_pack is not None and my_pack != cmp_pack:
        ratio = max(my_pack, cmp_pack) / min(my_pack, cmp_pack)
        if ratio > 3:
            return False, f"pack mismatch: mine={my_pack} comp={cmp_pack}"
    critical_keys = ['weight_g', 'volume_ml', 'length_ft', 'length_in', 'wattage', 'mah', 'megapixel']
    for key in critical_keys:
        if key not in my_specs:
            continue
        my_val = my_specs[key]
        if key in comp_specs:
            comp_val = comp_specs[key]
            diff = abs(comp_val - my_val) / my_val if my_val > 0 else 1
            if diff > tolerance:
                return False, f"{key}: mine={my_val:.0f} comp={comp_val:.0f} ({diff*100:.0f}% diff)"
    return True, "ok"


# ── KEYWORD INTELLIGENCE ──────────────────────────────────────
BRAND_TO_PRODUCT_TYPE = {
    "lays": "chips", "lay's": "chips", "pringles": "chips", "doritos": "chips",
    "cheetos": "puffs", "ruffles": "chips", "fritos": "corn chips",
    "kettle": "chips", "popchips": "chips", "takis": "rolled chips",
    "kurkure": "puffed snack", "uncle chipps": "chips", "bingo": "chips",
    "haldirams": "snack", "bikaji": "snack", "parle": "snack",
    "coca-cola": "cola drink", "pepsi": "cola drink", "sprite": "lemon soda",
    "fanta": "fruit soda", "mountain dew": "citrus soda", "7up": "lemon soda",
    "redbull": "energy drink", "monster": "energy drink", "gatorade": "sports drink",
    "tropicana": "fruit juice", "minute maid": "fruit juice",
    "kitkat": "wafer chocolate", "snickers": "chocolate bar", "twix": "chocolate bar",
    "oreo": "chocolate cookie", "cadbury": "chocolate", "ferrero": "chocolate",
    "haribo": "gummy candy", "skittles": "fruit candy", "m&ms": "chocolate candy",
    "maggi": "instant noodles", "nissin": "instant noodles", "indomie": "instant noodles",
    "knorr": "soup mix", "heinz": "ketchup", "kelloggs": "cereal",
    "quaker": "oats", "nature valley": "granola bar",
    "tasty bite": "ready to eat rice", "annie chun": "ready meal",
    "uncle ben": "rice", "seeds of change": "rice",
    "red bull": "energy drink", "monster energy": "energy drink",
    "5-hour energy": "energy shot",
    "naked juice": "fruit juice", "bolthouse": "fruit juice",
    "quest": "protein bar", "rxbar": "protein bar", "cliff": "energy bar",
    "kind": "nut bar", "larabar": "fruit bar",
    "muscle milk": "protein shake", "premier protein": "protein shake",
    "optimum nutrition": "protein powder", "dymatize": "protein powder",
    "garden of life": "protein powder", "isopure": "protein powder",
    "apple": "smartphone", "samsung": "smartphone", "sony": "electronics",
    "bose": "headphones", "jbl": "speaker", "anker": "charger",
    "logitech": "computer peripheral", "belkin": "accessories",
    "beats": "headphones", "sennheiser": "headphones", "audio-technica": "headphones",
    "corsair": "gaming peripheral", "razer": "gaming peripheral",
    "nvidia": "graphics card", "asus": "electronics", "lenovo": "laptop",
}

FLAVOUR_WORDS = {
    'chilli','chili','spicy','hot','sweet','sour','salty','salted','cheese',
    'barbecue','bbq','vinegar','pickle','mint','lime','lemon','orange','mango',
    'strawberry','chocolate','vanilla','caramel','butter','cream','onion',
    'garlic','pepper','masala','tandoori','peri','sriracha','wasabi','ranch',
    'nacho','pizza','smoky','smoked','original','plain','natural','sea salt',
    'cheddar','jalapeno','chipotle','teriyaki','honey','maple','cinnamon',
}

ALWAYS_STRIP = {
    'with','and','the','for','new','gen','generation','model','release',
    'edition','version','latest','newest','updated','series',
    'compatible','works','including','featuring','designed','powered',
    'enabled','built','1st','2nd','3rd','4th','5th',
    '2018','2019','2020','2021','2022','2023','2024','2025',
    'amazon','prime','brand','product','item','style','type',
    'pack','multipack','variety','assorted','mixed','combo',
    'imported','export','quality','premium','deluxe','luxury',
    'value','economy','budget','best','top','great',
    'crispy','crunchy','tasty','yummy','delicious','fresh',
}

def get_product_type(brand, title, category, subcategory):
    brand_lower = (brand or "").lower().strip()
    for b, ptype in BRAND_TO_PRODUCT_TYPE.items():
        if b in brand_lower or brand_lower in b:
            return ptype
    title_words = title.lower().split()
    for b, ptype in BRAND_TO_PRODUCT_TYPE.items():
        if b in title_words:
            return ptype
    title_lower = title.lower()
    TYPE_HINTS = {
        "rice": "rice", "noodle": "noodles", "pasta": "pasta",
        "chips": "chips", "crisps": "chips", "crackers": "crackers",
        "chocolate": "chocolate", "candy": "candy", "gummy": "gummy candy",
        "cookie": "cookies", "biscuit": "biscuit", "wafer": "wafer",
        "juice": "fruit juice", "drink": "drink", "soda": "soda",
        "coffee": "coffee", "tea": "tea", "water": "water",
        "protein": "protein powder", "whey": "whey protein",
        "vitamin": "vitamin supplement", "supplement": "supplement",
        "headphone": "headphones", "earphone": "earphones", "earbud": "earbuds",
        "speaker": "speaker", "charger": "charger", "cable": "cable",
        "shirt": "shirt", "pants": "pants", "shoes": "shoes",
        "shampoo": "shampoo", "moisturizer": "moisturizer", "serum": "serum",
    }
    for hint_word, ptype in TYPE_HINTS.items():
        if hint_word in title_lower:
            return ptype
    cat_cfg = CATEGORY_CONFIG.get(category, {})
    sub_cfg = cat_cfg.get("subcategories", {}).get(subcategory, {}) if subcategory else {}
    sub_keywords = sub_cfg.get("keywords", [])
    if sub_keywords:
        return sub_keywords[0]
    return None


def extract_flavour_variants(title):
    title_lower = title.lower()
    found = []
    for fw in FLAVOUR_WORDS:
        if fw in title_lower:
            found.append(fw)
    return found


# ── COMPETITOR CONFIDENCE SCORE ───────────────────────────────
def score_competitor(my_product, comp_name, comp_price, comp_specs):
    score = 0
    reasons = []
    my_title   = my_product.get('name', '') or ''
    my_price   = my_product.get('price', 0) or 0
    my_specs   = my_product.get('_specs', {}) or {}
    my_pack    = my_specs.get('pack_count', 1) or 1
    my_unit_price = my_price / my_pack if my_pack > 0 else my_price
    comp_pack  = comp_specs.get('pack_count', 1) or 1
    comp_unit  = comp_price / comp_pack if comp_pack > 0 else comp_price

    my_fmt   = detect_format(my_title)
    comp_fmt = detect_format(comp_name)
    if formats_compatible(my_fmt, comp_fmt):
        score += 30
        reasons.append(f'format:{my_fmt}≈{comp_fmt}(+30)')
    else:
        reasons.append(f'format:{my_fmt}≠{comp_fmt}(-30)')
        return score, reasons

    my_weight  = my_specs.get('weight_g', 0)
    my_volume  = my_specs.get('volume_ml', 0)
    comp_weight = comp_specs.get('weight_g', 0)
    comp_volume = comp_specs.get('volume_ml', 0)

    if my_weight > 0 and comp_weight > 0:
        diff = abs(comp_weight - my_weight) / my_weight
        if diff <= 0.20:   score += 25; reasons.append(f'weight:exact(+25)')
        elif diff <= 0.50: score += 15; reasons.append(f'weight:close(+15)')
        elif diff <= 1.00: score += 5;  reasons.append(f'weight:far(+5)')
        else:              reasons.append(f'weight:mismatch({diff*100:.0f}%)')
    elif my_volume > 0 and comp_volume > 0:
        diff = abs(comp_volume - my_volume) / my_volume
        if diff <= 0.20:   score += 25; reasons.append(f'vol:exact(+25)')
        elif diff <= 0.50: score += 15; reasons.append(f'vol:close(+15)')
        elif diff <= 1.00: score += 5;  reasons.append(f'vol:far(+5)')
        else:              reasons.append(f'vol:mismatch({diff*100:.0f}%)')
    else:
        score += 12
        reasons.append('size:unknown(+12)')

    if my_unit_price > 0 and comp_unit > 0:
        ratio = max(my_unit_price, comp_unit) / min(my_unit_price, comp_unit)
        if ratio <= 1.3:   score += 20; reasons.append(f'price:tight(+20)')
        elif ratio <= 2.0: score += 12; reasons.append(f'price:ok(+12)')
        elif ratio <= 3.5: score += 5;  reasons.append(f'price:wide(+5)')
        else:              reasons.append(f'price:too far({ratio:.1f}x)')
    else:
        score += 10; reasons.append('price:unknown(+10)')

    if my_pack > 1 and comp_pack > 1:
        pack_ratio = max(my_pack, comp_pack) / min(my_pack, comp_pack)
        if pack_ratio <= 1.5:  score += 15; reasons.append(f'pack:match(+15)')
        elif pack_ratio <= 3:  score += 8;  reasons.append(f'pack:close(+8)')
        else:                  score += 2;  reasons.append(f'pack:far(+2)')
    elif my_pack == 1 and comp_pack == 1:
        score += 15; reasons.append('pack:both-single(+15)')
    else:
        score += 7; reasons.append('pack:mixed(+7)')

    my_flavours   = set(fw for fw in FLAVOUR_WORDS if fw in my_title.lower())
    comp_flavours = set(fw for fw in FLAVOUR_WORDS if fw in comp_name.lower())
    if my_flavours and comp_flavours:
        overlap = my_flavours & comp_flavours
        if overlap:   score += 10; reasons.append(f'flavour:match{overlap}(+10)')
        else:         reasons.append(f'flavour:diff(my:{my_flavours} comp:{comp_flavours})')
    else:
        score += 5; reasons.append('flavour:unknown(+5)')

    return score, reasons

MIN_SCORE = 45

# ── GROQ AI QUERY GENERATOR ───────────────────────────────────
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

GROQ_SYSTEM = """You are an Amazon product search expert. Generate the perfect search query to find COMPETITOR products.

Rules:
1. NEVER include the brand name
2. Replace brand with generic product type (Lays->chips, Gatorade->sports drink, Kettle Fire->bone broth)
3. ALWAYS include size/weight/count (oz, g, ml, lbs, pack count)
4. Include flavour only if it affects price (chocolate, chilli, fruit punch)
5. Include format word if distinctive (bottle, stick, bar, pouch, canister, powder)
6. Strip ALL marketing: keto, paleo, non-gmo, gluten-free, natural, organic, premium, healthy, vegan, whole30
7. Strip ALL filler: made in italy, all natural, fully cooked, ready to eat, on the go, plant-based
8. Maximum 6 words
9. Output ONLY the query — no explanation, no punctuation, no quotes

Examples:
Lays 10g Chilli Flavour -> chips chilli 10g
Gatorade Fruit Punch 12oz 12 Pack -> sports drink fruit punch 12oz 12 pack
Kettle and Fire Bone Broth Pack of 4 -> bone broth 4 pack 16oz
KIND Breakfast Protein Bar Dark Chocolate 36 Count -> protein bar dark chocolate 36 count
POSHI Riced Vegetables 7oz 6 Pack Ready to Eat -> cauliflower rice pouch 7oz 6 pack
Brami Radiatori Italian Protein Pasta 12oz -> protein pasta 12oz high fiber
Slim Jim Meat Sticks Original 46 Count 0.28oz -> meat sticks original 0.28oz 46 count
Sun-Maid California Raisins 13oz Canister -> dried raisins 13oz canister
Cooper Street Thin Crispy Cookies 12 Pack 1.25oz -> thin crispy cookies 1.25oz 12 pack"""

def build_search_query_groq(title, brand, specs, amazon_category=""):
    if not GROQ_API_KEY:
        return None
    spec_parts = []
    if specs.get("weight_g"):  spec_parts.append(f"{specs['weight_g']:.0f}g")
    if specs.get("volume_ml"): spec_parts.append(f"{specs['volume_ml']:.0f}ml")
    if specs.get("pack_count") and specs["pack_count"] > 1:
        spec_parts.append(f"{specs['pack_count']} pack")
    spec_str = ", ".join(spec_parts) if spec_parts else "none"
    cat_line = f"\nAmazon Category: {amazon_category}" if amazon_category else ""
    user_msg = f"Brand: {brand or 'Unknown'}\nSpecs: {spec_str}{cat_line}\nTitle: {title}\n\nQuery:"
    try:
        r = requests.post(GROQ_API_URL,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={"model": "llama-3.1-8b-instant", "max_tokens": 30, "temperature": 0.1,
                  "messages": [{"role": "system", "content": GROQ_SYSTEM},
                                {"role": "user", "content": user_msg}]},
            timeout=8)
        if r.status_code == 200:
            q = r.json()["choices"][0]["message"]["content"].strip().lower()
            q = re.sub(r'["\'.!?()]', '', q).strip()
            if 3 < len(q) < 80:
                print(f"    Groq query     : {q}")
                return q
            print(f"    Groq bad output: {repr(q)}")
        else:
            print(f"    Groq HTTP {r.status_code}")
    except Exception as e:
        print(f"    Groq error     : {e}")
    return None


def build_search_query_rules(title, brand, category, subcategory):
    cat_cfg = CATEGORY_CONFIG.get(category, {})
    sub_cfg = cat_cfg.get("subcategories", {}).get(subcategory, {}) if subcategory else {}
    my_specs, spec_tokens = extract_specs(title)
    product_type = get_product_type(brand, title, category, subcategory)
    flavours = extract_flavour_variants(title)
    brand_words = set(re.sub(r'[^a-z0-9]','',bw) for bw in (brand or "").lower().split() if len(bw)>1)
    strip_set = ALWAYS_STRIP | brand_words | {w for w in cat_cfg.get("strip_words",set()) if w not in FLAVOUR_WORDS}
    content_words = []
    for w in title.split():
        wc = re.sub(r'[^a-zA-Z0-9]','',w).lower()
        if any(tok in w.lower() for tok in spec_tokens): continue
        if wc in FLAVOUR_WORDS or wc in brand_words or wc in strip_set: continue
        if wc and len(wc) > 2: content_words.append(w)
    parts = []; seen = set()
    def add(word):
        wl = word.lower().strip()
        if wl and wl not in seen and len(wl)>1:
            parts.append(word)
            for s in wl.split(): seen.add(s)
    if product_type: add(product_type)
    for fl in flavours[:2]:
        if product_type and fl in product_type.lower(): continue
        add(fl)
    for cw in content_words[:2]:
        if product_type and cw.lower() in product_type.lower(): continue
        add(cw)
    for tok in spec_tokens: add(tok)
    query = " ".join(parts).strip()
    if not query or len(query)<3:
        query = " ".join([w for w in title.split() if re.sub(r'[^a-z0-9]','',w.lower()) not in brand_words][:4] + list(spec_tokens))
    print(f"    Rules query    : {query}")
    return query, sub_cfg.get("attributes", [])


def build_search_query(title, brand, category, subcategory, custom_search="", amazon_category=""):
    cat_cfg = CATEGORY_CONFIG.get(category, {})
    sub_cfg = cat_cfg.get("subcategories", {}).get(subcategory, {}) if subcategory else {}
    if custom_search and len(custom_search.strip()) > 3:
        print(f"    Custom search  : {custom_search}")
        return custom_search.strip(), sub_cfg.get("attributes", [])
    my_specs, _ = extract_specs(title)
    groq_query = build_search_query_groq(title, brand, my_specs, amazon_category=amazon_category)
    if groq_query:
        return groq_query, sub_cfg.get("attributes", [])
    print(f"    Falling back to rule-based query")
    return build_search_query_rules(title, brand, category, subcategory)


GROQ_VALIDATE_SYSTEM = """You are a strict Amazon competitor analyst.

You will receive a SOURCE product with its Amazon category, and a list of CANDIDATES.
Your job: identify which candidates a real shopper would genuinely buy INSTEAD of the source.

RULES — reject a candidate if ANY are true:
1. Different product type within the same category
   (sparkling juice != still water, cookie dough != baked cookies, whey protein != creatine,
    sandwich cookie != wafer roll, energy drink != sports drink, jerky != meat stick)
2. Same brand as the source
3. Total price differs by more than 3x from source total price
4. Pack size differs by more than 4x

Use the Amazon category as your primary signal for what the product IS.
Keep up to 8 of the best matches — do not over-reject. If a product is in the same category and price range, keep it.
Only reject if clearly wrong category, same brand, or price differs by more than 3x.

Rank kept candidates: closest total price to source first, then best format match, then highest rating.

Respond ONLY with valid JSON, no markdown:
{"ranked": ["ASIN1", "ASIN2"], "reject": {"ASIN3": "reason"}}
If none qualify: {"ranked": [], "reject": {"ASIN": "reason"}}"""

def groq_validate_competitors(my_title, my_brand, my_price, candidates, amazon_category=''):
    if not GROQ_API_KEY or not candidates:
        return candidates

    lines = []
    for i, c in enumerate(candidates):
        pack = c.get('pack_count', 1) or 1
        unit_price = c['price'] / pack if pack > 1 else c['price']
        pack_info = f"{pack}-pack" if pack > 1 else "single"
        lines.append(
            f"{i+1}. ASIN:{c['asin']} | {c['name'][:90]}"
            f" | Total:${c['price']:.2f} | {pack_info} | ${unit_price:.2f}/unit"
            + (f" | {c.get('rating','')}\u2605" if c.get('rating') else "")
            + (f" | {c.get('reviews','')} reviews" if c.get('reviews') else "")
        )

    m2 = re.search(r'pack of (\d+)|(\d+)[- ]?pack|(\d+)[- ]?count', my_title.lower())
    src_pack_info = ""
    if m2:
        src_pack = int(next(g for g in m2.groups() if g))
        src_unit = my_price / src_pack
        src_pack_info = f"\n  Pack: {src_pack}-pack | ${src_unit:.2f}/unit"

    cat_line = f"\n  Amazon Category: {amazon_category}" if amazon_category else ""
    user_msg = (
        f"SOURCE PRODUCT:\n"
        f"  Title: {my_title}\n"
        f"  Brand: {my_brand or 'Unknown'}\n"
        f"  Total Price: ${my_price:.2f}{src_pack_info}{cat_line}\n\n"
        f"CANDIDATES:\n" + "\n".join(lines)
    )

    try:
        r = requests.post(GROQ_API_URL,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": "llama-3.3-70b-versatile",
                "max_tokens": 800,
                "temperature": 0.0,
                "messages": [
                    {"role": "system", "content": GROQ_VALIDATE_SYSTEM},
                    {"role": "user", "content": user_msg}
                ]
            },
            timeout=25)

        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            raw = re.sub(r"```(?:json)?|```", "", raw).strip()
            result = json.loads(raw)
            ranked_asins = result.get("ranked", [])
            reject_map   = result.get("reject", {})

            print(f"\n    [Groq] Kept: {len(ranked_asins)}  Rejected: {len(reject_map)}")
            for asin, reason in list(reject_map.items())[:8]:
                print(f"      x {asin}: {reason}")

            if not ranked_asins:
                print("    [Groq] Empty ranked list — falling back to scored results")
                return candidates

            asin_map = {c["asin"]: c for c in candidates}
            ranked = [asin_map[a] for a in ranked_asins if a in asin_map]
            total = len(ranked)
            for i, c in enumerate(ranked):
                if total == 1:
                    c["confidence"] = 95
                else:
                    c["confidence"] = round(95 - (i / (total - 1)) * 30)
            return ranked[:8]

        else:
            print(f"    [Groq] HTTP {r.status_code} — skipping validation")
    except json.JSONDecodeError as e:
        print(f"    [Groq] JSON parse error: {e} — skipping")
    except Exception as e:
        print(f"    [Groq] Error: {e} — skipping")

    return candidates

HOUSE_BRANDS = {
    'amazon grocery', 'amazon fresh', 'amazon basics', 'amazon brand',
    '365 by whole foods', '365 whole foods', 'whole foods 365',
    'great value', 'kirkland', 'kirkland signature',
    "member's mark", 'members mark', 'market pantry', 'good & gather',
    "trader joe's", 'trader joes', 'simple truth', 'private selection',
    'store brand', 'generic',
}

# ── COMPETITOR SCRAPER ────────────────────────────────────────
def scrape_competitors(title, brand, my_asin, my_price, category, subcategory,
                       custom_search="", max_results=10, marketplace="com", zipcode="",
                       also_bought_asins=None, my_product_ref=None):
    competitors = []
    if not title: return competitors

    brand_lower = (brand or "").lower()
    is_house_brand = brand_lower in HOUSE_BRANDS or any(hb in brand_lower for hb in HOUSE_BRANDS)
    my_specs, my_spec_tokens = extract_specs(title)
    my_format = detect_format(title)
    my_pack = my_specs.get('pack_count', 1) or 1
    my_unit_price = my_price / my_pack if my_pack > 0 else my_price

    product_ref = my_product_ref or {
        'name': title, 'price': my_price, '_specs': my_specs
    }

    query, expected_attrs = build_search_query(title, brand, category, subcategory, custom_search)
    query_enc = requests.utils.quote(query)
    base_url = get_base_url(marketplace)

    cat_cfg = CATEGORY_CONFIG.get(category, {})
    sub_cfg = cat_cfg.get("subcategories", {}).get(subcategory, {}) if subcategory else {}
    must_have_keywords = sub_cfg.get("keywords", [])

    print(f"    Category     : {category} / {subcategory or 'general'}")
    print(f"    Format       : {my_format or 'unknown'}")
    print(f"    Query        : {query[:80]}")
    print(f"    Specs        : {my_specs}")
    print(f"    Min score    : {MIN_SCORE}/100")

    seen_asins  = {my_asin}
    seen_prices = set()
    all_candidates = []

    # ── SOURCE A: Also-bought carousel ────────────────────────────────
    if also_bought_asins:
        print(f"\n    [Source A] Also-bought: {len(also_bought_asins)} ASINs to evaluate")
        for ab in also_bought_asins[:15]:
            asin = ab.get('asin', '')
            name = ab.get('name', '') or ''
            price = ab.get('price')
            rating = ab.get('rating')
            if not asin or asin in seen_asins: continue
            seen_asins.add(asin)
            if not price: continue
            comp_specs, _ = extract_specs(name)
            score, reasons = score_competitor(product_ref, name, price, comp_specs)
            score = min(100, score + 15)
            print(f"    AB {asin}: score={score} {name[:40]}")
            if score >= MIN_SCORE:
                comp_pack = comp_specs.get('pack_count', 1) or 1
                comp_unit = price / comp_pack
                _, unit_label = normalize_price_per_unit(price, comp_specs)
                all_candidates.append((score, {
                    "asin": asin, "name": name,
                    "seller": "Marketplace Seller",
                    "price": price,
                    "price_per_unit": round(comp_unit, 2),
                    "unit_label": unit_label,
                    "pack_count": comp_pack,
                    "condition": "New", "shipping": "Unknown",
                    "rating": rating, "reviews": None,
                    "url": f"{base_url}/dp/{asin}",
                    "is_cheaper": comp_unit < my_unit_price,
                    "comp_type": "also_bought",
                    "confidence": score,
                    "category": category, "subcategory": subcategory,
                    "specs": comp_specs
                }))

    # ── SOURCE B: Amazon search ────────────────────────────────────────
    print(f"\n    [Source B] Keyword search: {query[:60]}")
    html = None
    for url in [
        f"{base_url}/s?k={query_enc}&ref=nb_sb_noss",
        f"{base_url}/s?field-keywords={query_enc}"
    ]:
        html = fetch(url, zipcode=zipcode)
        if html and len(html) > 5000 and 'data-asin' in html:
            print(f"    Got {len(html)} bytes")
            break
        html = None
        time.sleep(DELAY)

    if html:
        soup = BeautifulSoup(html, "html.parser")
        all_cards = soup.select("div[data-asin]")
        print(f"    {len(all_cards)} search result cards")

        for card in all_cards[:max_results + 40]:
            asin = card.get("data-asin", "").strip()
            if not asin or len(asin) != 10 or asin in seen_asins: continue
            seen_asins.add(asin)
            name = None
            for sel in ["h2 a span","h2 span.a-text-normal","h2 span",
                        "[data-cy='title-recipe'] span",".a-size-medium.a-text-normal",
                        ".a-size-base-plus.a-text-normal"]:
                el = card.select_one(sel)
                if el:
                    txt = el.get_text(strip=True)
                    if txt and len(txt) > 8:
                        name = txt; break
            if not name: continue
            if brand_lower and len(brand_lower) > 2 and brand_lower in name.lower():
                continue
            price_el = card.find("span", class_="a-price")
            if not price_el: continue
            whole = price_el.find("span", class_="a-price-whole")
            frac  = price_el.find("span", class_="a-price-fraction")
            try:
                w = whole.text.strip().replace(",","").rstrip(".") if whole else "0"
                f = frac.text.strip() if frac else "00"
                price = float(f"{w}.{f}")
            except: continue
            if price <= 0 or price in seen_prices: continue
            seen_prices.add(price)
            rating = None
            rating_el = card.find("span", class_="a-icon-alt")
            if rating_el:
                m = re.search(r"([\d.]+)\s*out of", rating_el.text)
                if m:
                    try: rating = float(m.group(1))
                    except: pass
            reviews = None
            rev_el = card.select_one("a[href*='customerReviews'] span.a-size-base")
            if rev_el:
                m = re.search(r"([\d,]+)", rev_el.text)
                if m:
                    try: reviews = int(m.group(1).replace(",",""))
                    except: pass
            comp_specs, _ = extract_specs(name)
            score, reasons = score_competitor(product_ref, name, price, comp_specs)
            print(f"    SR {asin}: score={score:3d} {name[:45]}")
            if score >= MIN_SCORE:
                comp_pack = comp_specs.get('pack_count', 1) or 1
                comp_unit = price / comp_pack
                _, unit_label = normalize_price_per_unit(price, comp_specs)
                all_candidates.append((score, {
                    "asin": asin, "name": name,
                    "seller": "Marketplace Seller",
                    "price": price,
                    "price_per_unit": round(comp_unit, 2),
                    "unit_label": unit_label,
                    "pack_count": comp_pack,
                    "condition": "New", "shipping": "Unknown",
                    "rating": rating, "reviews": reviews,
                    "url": f"{base_url}/dp/{asin}",
                    "is_cheaper": comp_unit < my_unit_price,
                    "comp_type": "search",
                    "confidence": score,
                    "category": category, "subcategory": subcategory,
                    "specs": comp_specs
                }))

        # ── SOURCE C: Page 2 ──────────────────────────────────────
        print(f"\n    [Source C] Fetching page 2 for more candidates...")
        time.sleep(DELAY)
        html2 = fetch(f"{base_url}/s?k={query_enc}&page=2", zipcode=zipcode)
        if html2 and len(html2) > 5000 and 'data-asin' in html2:
            soup2 = BeautifulSoup(html2, "html.parser")
            cards2 = soup2.select("div[data-asin]")
            print(f"    Page 2: {len(cards2)} cards")
            for card in cards2[:max_results + 60]:
                asin = card.get("data-asin", "").strip()
                if not asin or len(asin) != 10 or asin in seen_asins: continue
                seen_asins.add(asin)
                name = None
                for sel in ["h2 a span","h2 span.a-text-normal","h2 span",
                            "[data-cy='title-recipe'] span",".a-size-medium.a-text-normal",
                            ".a-size-base-plus.a-text-normal"]:
                    el = card.select_one(sel)
                    if el:
                        txt = el.get_text(strip=True)
                        if txt and len(txt) > 8:
                            name = txt; break
                if not name: continue
                if not is_house_brand and brand_lower and len(brand_lower) > 2 and brand_lower in name.lower(): continue
                price_el = card.find("span", class_="a-price")
                if not price_el: continue
                whole = price_el.find("span", class_="a-price-whole")
                frac  = price_el.find("span", class_="a-price-fraction")
                try:
                    w = whole.text.strip().replace(",","").rstrip(".") if whole else "0"
                    f = frac.text.strip() if frac else "00"
                    price = float(f"{w}.{f}")
                except: continue
                if price <= 0 or price in seen_prices: continue
                seen_prices.add(price)
                comp_specs, _ = extract_specs(name)
                score, reasons = score_competitor(product_ref, name, price, comp_specs)
                if score >= MIN_SCORE:
                    comp_pack = comp_specs.get('pack_count', 1) or 1
                    comp_unit = price / comp_pack
                    _, unit_label = normalize_price_per_unit(price, comp_specs)
                    rating = None
                    rating_el = card.find("span", class_="a-icon-alt")
                    if rating_el:
                        m = re.search(r"([\d.]+)\s*out of", rating_el.text)
                        if m:
                            try: rating = float(m.group(1))
                            except: pass
                    all_candidates.append((score, {
                        "asin": asin, "name": name,
                        "seller": "Marketplace Seller",
                        "price": price,
                        "price_per_unit": round(comp_unit, 2),
                        "unit_label": unit_label,
                        "pack_count": comp_pack,
                        "condition": "New", "shipping": "Unknown",
                        "rating": rating, "reviews": None,
                        "url": f"{base_url}/dp/{asin}",
                        "is_cheaper": comp_unit < my_unit_price,
                        "comp_type": "search",
                        "confidence": score,
                        "category": category, "subcategory": subcategory,
                        "specs": comp_specs
                    }))

    seen_final = set()
    deduped = []
    all_candidates.sort(key=lambda x: x[0], reverse=True)
    for score, comp in all_candidates:
        key = comp['asin']
        if key not in seen_final:
            seen_final.add(key)
            deduped.append(comp)

    competitors = deduped[:max(max_results * 4, 40)]
    print(f"\n    ✓ Pre-validate: {len(competitors)} candidates going to Groq")

    if GROQ_API_KEY and competitors:
        amazon_cat = my_product_ref.get('amazon_category', '') if my_product_ref else ''
        print(f"\n    [Groq] Validating and ranking {len(competitors)} candidates...")
        validated = groq_validate_competitors(title, brand, my_price, competitors, amazon_category=amazon_cat)

        if not validated and competitors:
            print("    [Groq] All rejected — retrying with broader query...")
            fallback_query = build_search_query_groq(title, brand, my_specs, amazon_category=amazon_cat)
            if fallback_query and fallback_query != query:
                query_enc2 = requests.utils.quote(fallback_query)
                html_retry = fetch(f"{base_url}/s?k={query_enc2}", zipcode=zipcode)
                if html_retry and 'data-asin' in html_retry:
                    soup_r = BeautifulSoup(html_retry, "html.parser")
                    for card in soup_r.select("div[data-asin]")[:60]:
                        asin_r = card.get("data-asin","").strip()
                        if not asin_r or len(asin_r)!=10 or asin_r in seen_asins: continue
                        seen_asins.add(asin_r)
                        name_r = None
                        for sel in ["h2 a span","h2 span.a-text-normal","h2 span"]:
                            el = card.select_one(sel)
                            if el:
                                txt = el.get_text(strip=True)
                                if txt and len(txt)>8: name_r=txt; break
                        if not name_r: continue
                        price_el = card.find("span", class_="a-price")
                        if not price_el: continue
                        whole = price_el.find("span", class_="a-price-whole")
                        frac  = price_el.find("span", class_="a-price-fraction")
                        try:
                            w = whole.text.strip().replace(",","").rstrip(".") if whole else "0"
                            f = frac.text.strip() if frac else "00"
                            price_r = float(f"{w}.{f}")
                        except: continue
                        if price_r <= 0: continue
                        comp_specs_r, _ = extract_specs(name_r)
                        score_r, _ = score_competitor(product_ref, name_r, price_r, comp_specs_r)
                        if score_r >= MIN_SCORE:
                            comp_pack_r = comp_specs_r.get("pack_count",1) or 1
                            comp_unit_r = price_r / comp_pack_r
                            _, unit_label_r = normalize_price_per_unit(price_r, comp_specs_r)
                            all_candidates.append((score_r, {
                                "asin": asin_r, "name": name_r,
                                "seller": "Marketplace Seller", "price": price_r,
                                "price_per_unit": round(comp_unit_r,2), "unit_label": unit_label_r,
                                "pack_count": comp_pack_r, "condition": "New", "shipping": "Unknown",
                                "rating": None, "reviews": None,
                                "url": f"{base_url}/dp/{asin_r}",
                                "is_cheaper": comp_unit_r < my_unit_price,
                                "comp_type": "search", "confidence": score_r,
                                "category": category, "subcategory": subcategory,
                                "specs": comp_specs_r
                            }))
                    all_candidates.sort(key=lambda x: x[0], reverse=True)
                    seen_r = set()
                    retry_comps = []
                    for sc, c in all_candidates:
                        if c["asin"] not in seen_r:
                            seen_r.add(c["asin"])
                            retry_comps.append(c)
                    validated = groq_validate_competitors(title, brand, my_price, retry_comps[:40], amazon_category=amazon_cat)

        competitors = validated[:8] if validated else competitors[:3]
        print(f"    ✓ {len(competitors)} true competitors confirmed and ranked by Groq")

    for c in competitors[:5]:
        tag = "▼CHEAPER" if c["is_cheaper"] else "▲higher "
        print(f"    [{tag}] score={c['confidence']:3d} ${c['price']:>7.2f} (${c['price_per_unit']:.2f}/unit) {c['name'][:40]}")

    return sorted(competitors, key=lambda x: x.get('confidence', 0), reverse=True)


# ── RESELLER SCRAPER (v2) ─────────────────────────────────────
def scrape_resellers(asin, my_price, max_results=10, marketplace="com"):
    """
    Find all third-party sellers for a given ASIN by scraping:
      1. /gp/offer-listing/{ASIN}  — the full "All Offers" page (best source)
      2. AOD overlay endpoint       — fallback if offer listing returns nothing
      3. /dp/{ASIN} script tags     — last resort, parses inline JSON seller data
    Returns list of seller dicts sorted by price ascending.
    """
    competitors = []
    base_url = get_base_url(marketplace)
    seen_sellers = set()

    # ── SOURCE 1: Offer Listing Page ─────────────────────────────────
    offer_url = (
        f"{base_url}/gp/offer-listing/{asin}"
        f"/ref=dp_olp_NEW_mbc?ie=UTF8&condition=new"
    )
    print(f"    Fetching offer listing: {offer_url}")
    html = fetch(offer_url)

    if html and len(html) > 3000:
        soup = BeautifulSoup(html, "html.parser")
        offer_blocks = soup.find_all("div", class_="olpOffer")
        print(f"    olpOffer blocks found: {len(offer_blocks)}")

        for block in offer_blocks:
            # Price
            price = None
            price_el = block.find("span", class_="olpOfferPrice")
            if not price_el:
                price_el = block.find("span", class_=re.compile(r"a-color-price"))
            if price_el:
                m = re.search(r"[\d,]+\.?\d*", price_el.get_text())
                if m:
                    try: price = float(m.group().replace(",", ""))
                    except: pass
            if not price or price <= 0:
                continue

            # Seller name
            seller = "Marketplace Seller"
            seller_el = block.find("span", class_="a-profile-name")
            if not seller_el:
                seller_el = block.find("h3", class_=re.compile(r"olpSellerName"))
            if not seller_el:
                seller_link = block.find("a", href=re.compile(r"seller=|merchant="))
                if seller_link:
                    seller_el = seller_link
            if seller_el:
                name_text = seller_el.get_text(strip=True)
                if name_text and len(name_text) > 1:
                    seller = name_text

            # Shipping
            shipping = "Unknown"
            ship_el = block.find("span", class_="olpShippingPrice")
            if ship_el:
                shipping = ship_el.get_text(strip=True) or shipping
            else:
                free_ship = block.find(string=re.compile(r"free shipping", re.I))
                if free_ship:
                    shipping = "FREE"

            # Seller rating
            rating = None
            rating_el = block.find("span", class_=re.compile(r"a-icon-alt"))
            if rating_el:
                m = re.search(r"([\d.]+)\s*out of", rating_el.get_text())
                if m:
                    try: rating = float(m.group(1))
                    except: pass

            # Seller feedback %
            feedback = None
            fb_el = block.find(string=re.compile(r"\d+%\s*positive", re.I))
            if fb_el:
                m = re.search(r"(\d+)%", str(fb_el))
                if m:
                    feedback = f"{m.group(1)}% positive"

            dedup_key = (round(price, 2), seller.lower())
            if dedup_key in seen_sellers:
                continue
            seen_sellers.add(dedup_key)

            is_amazon = "amazon" in seller.lower() or seller in ("Amazon.com", "Amazon")

            competitors.append({
                "asin": asin,
                "name": f"{seller} — ${price:.2f}",
                "seller": seller,
                "price": price,
                "price_per_unit": price,
                "unit_label": f"${price:.2f}/unit",
                "pack_count": 1,
                "condition": "New",
                "shipping": shipping,
                "rating": rating,
                "seller_feedback": feedback,
                "reviews": None,
                "url": f"{base_url}/dp/{asin}",
                "is_cheaper": price < my_price,
                "is_amazon": is_amazon,
                "is_reseller": True,
                "comp_type": "reseller",
                "confidence": 90 if is_amazon else 85,
            })

        # Paginate to page 2 if needed
        next_page = soup.find("li", class_="a-last")
        if next_page and next_page.find("a") and len(competitors) < max_results:
            next_href = next_page.find("a").get("href", "")
            if next_href:
                next_url = base_url + next_href if next_href.startswith("/") else next_href
                print(f"    Fetching offer listing page 2...")
                time.sleep(DELAY)
                html2 = fetch(next_url)
                if html2 and len(html2) > 3000:
                    soup2 = BeautifulSoup(html2, "html.parser")
                    for block in soup2.find_all("div", class_="olpOffer"):
                        price = None
                        price_el = block.find("span", class_="olpOfferPrice")
                        if price_el:
                            m = re.search(r"[\d,]+\.?\d*", price_el.get_text())
                            if m:
                                try: price = float(m.group().replace(",", ""))
                                except: pass
                        if not price or price <= 0:
                            continue
                        seller = "Marketplace Seller"
                        seller_el = block.find("span", class_="a-profile-name")
                        if seller_el:
                            seller = seller_el.get_text(strip=True) or seller
                        dedup_key = (round(price, 2), seller.lower())
                        if dedup_key in seen_sellers:
                            continue
                        seen_sellers.add(dedup_key)
                        shipping = "Unknown"
                        ship_el = block.find("span", class_="olpShippingPrice")
                        if ship_el:
                            shipping = ship_el.get_text(strip=True) or shipping
                        elif block.find(string=re.compile(r"free shipping", re.I)):
                            shipping = "FREE"
                        is_amazon = "amazon" in seller.lower()
                        competitors.append({
                            "asin": asin,
                            "name": f"{seller} — ${price:.2f}",
                            "seller": seller,
                            "price": price,
                            "price_per_unit": price,
                            "unit_label": f"${price:.2f}/unit",
                            "pack_count": 1,
                            "condition": "New",
                            "shipping": shipping,
                            "rating": None,
                            "seller_feedback": None,
                            "reviews": None,
                            "url": f"{base_url}/dp/{asin}",
                            "is_cheaper": price < my_price,
                            "is_amazon": is_amazon,
                            "is_reseller": True,
                            "comp_type": "reseller",
                            "confidence": 80,
                        })

    # ── SOURCE 2: AOD overlay fallback ───────────────────────────────
    if len(competitors) < 2:
        print(f"    Offer listing empty — trying AOD overlay...")
        time.sleep(DELAY)
        aod_url = (
            f"{base_url}/gp/aod/ajax/ref=dp_aod_NEW_mbc"
            f"?asin={asin}&pc=dp&isonlyrenderoffers=1&pageno=1&condition=new"
        )
        html_aod = fetch(aod_url)
        if html_aod and len(html_aod) > 1000:
            soup_aod = BeautifulSoup(html_aod, "html.parser")
            aod_blocks = soup_aod.find_all("div", id=re.compile(r"aod-offer"))
            print(f"    AOD blocks found: {len(aod_blocks)}")

            for block in aod_blocks:
                price = None
                for price_sel in [
                    "span.a-price .a-offscreen",
                    "span.a-price-whole",
                    "[id*='aod-price']",
                ]:
                    price_el = block.select_one(price_sel)
                    if price_el:
                        m = re.search(r"[\d,]+\.?\d*", price_el.get_text())
                        if m:
                            try: price = float(m.group().replace(",", "")); break
                            except: pass
                if not price or price <= 0:
                    continue

                seller = "Marketplace Seller"
                for s_sel in [
                    ".a-profile-name",
                    "[id*='aod-seller-name']",
                    ".aod-seller-name span",
                    "a[href*='seller='] span",
                ]:
                    s_el = block.select_one(s_sel)
                    if s_el:
                        txt = s_el.get_text(strip=True)
                        if txt and len(txt) > 1:
                            seller = txt
                            break

                shipping = "Unknown"
                ship_el = block.select_one(".aod-ship-charge")
                if ship_el:
                    shipping = ship_el.get_text(strip=True) or shipping
                elif block.find(string=re.compile(r"free", re.I)):
                    shipping = "FREE"

                dedup_key = (round(price, 2), seller.lower())
                if dedup_key in seen_sellers:
                    continue
                seen_sellers.add(dedup_key)

                is_amazon = "amazon" in seller.lower()
                competitors.append({
                    "asin": asin,
                    "name": f"{seller} — ${price:.2f}",
                    "seller": seller,
                    "price": price,
                    "price_per_unit": price,
                    "unit_label": f"${price:.2f}/unit",
                    "pack_count": 1,
                    "condition": "New",
                    "shipping": shipping,
                    "rating": None,
                    "seller_feedback": None,
                    "reviews": None,
                    "url": f"{base_url}/dp/{asin}",
                    "is_cheaper": price < my_price,
                    "is_amazon": is_amazon,
                    "is_reseller": True,
                    "comp_type": "reseller",
                    "confidence": 80,
                })

    # ── SOURCE 3: dp page script tags (last resort) ───────────────────
    if len(competitors) < 2:
        print(f"    AOD also empty — parsing dp page scripts...")
        time.sleep(DELAY)
        html_dp = fetch(f"{base_url}/dp/{asin}")
        if html_dp:
            soup_dp = BeautifulSoup(html_dp, "html.parser")
            for script in soup_dp.find_all("script"):
                text = script.string or ""
                pairs = re.findall(
                    r'"sellerName"\s*:\s*"([^"]{2,60})"[^}]*?"displayPrice"\s*:\s*"[^\d]*?([\d.]+)"',
                    text
                )
                for seller, price_str in pairs:
                    try: price = float(price_str)
                    except: continue
                    if price <= 0: continue
                    dedup_key = (round(price, 2), seller.lower())
                    if dedup_key in seen_sellers: continue
                    seen_sellers.add(dedup_key)
                    is_amazon = "amazon" in seller.lower()
                    competitors.append({
                        "asin": asin,
                        "name": f"{seller} — ${price:.2f}",
                        "seller": seller,
                        "price": price,
                        "price_per_unit": price,
                        "unit_label": f"${price:.2f}/unit",
                        "pack_count": 1,
                        "condition": "New",
                        "shipping": "Unknown",
                        "rating": None,
                        "seller_feedback": None,
                        "reviews": None,
                        "url": f"{base_url}/dp/{asin}",
                        "is_cheaper": price < my_price,
                        "is_amazon": is_amazon,
                        "is_reseller": True,
                        "comp_type": "reseller",
                        "confidence": 75,
                    })

    print(f"    Found {len(competitors)} reseller listings")
    return sorted(competitors, key=lambda x: x["price"])[:max_results]


# ── CATEGORY ICON ─────────────────────────────────────────────
ICONS = {"electronics":"⚡","kitchen":"🍳","sports":"💧","outdoors":"🏕","toys":"🧱",
         "books":"📖","home":"🏠","clothing":"👕","beauty":"💄","automotive":"🚗",
         "garden":"🌿","food":"🍽","grocery":"🍽","pet":"🐾","health":"💊",
         "supplement":"💊","snack":"🍿","beverage":"☕"}
def cat_icon(cat):
    c = cat.lower()
    for k, v in ICONS.items():
        if k in c: return v
    return "📦"

# ── MAIN SCRAPE ───────────────────────────────────────────────
def scrape(asin, my_price=0, cost=0, floor=0, map_price=0,
           comp_mode="brand", category="auto", subcategory="", custom_search="",
           zipcode="", marketplace="com"):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = {
        "asin": asin, "name": None, "brand": None, "cat": "Unknown",
        "category": category, "subcategory": subcategory,
        "zipcode": zipcode, "marketplace": marketplace,
        "asin_confirmed": None,
        "my_price": my_price, "cost": cost, "floor": floor, "map": map_price,
        "price": my_price, "scraped_price": None,
        "compLow": 0, "compHigh": 0, "compAvg": 0, "compOffers": [], "sellers": 0,
        "stock": "oos",
        "rating": None, "review_count": None,
        "images": [], "bullets": [], "description": None,
        "gap": 0, "urgency": "low", "img": "📦",
        "price_per_unit": 0, "pack_count": 1,
        "amazon_price_per_unit": None, "amazon_price_per_unit_label": None,
        "also_bought_count": 0,
        "last_scraped": now, "scrape_status": "failed"
    }

    print(f"\n  → Fetching product page...")
    base_url = get_base_url(marketplace)
    html = fetch(f"{base_url}/dp/{asin}", zipcode=zipcode)
    if not html:
        print("  ✗ Could not fetch product page")
        return result

    soup = BeautifulSoup(html, "html.parser")
    result["name"]           = get_title(soup)
    result["brand"]          = get_brand(soup)
    result["cat"]            = get_category(soup)
    result["asin_confirmed"] = get_asin_confirmed(soup)
    result["rating"]         = get_rating(soup)
    result["review_count"]   = get_reviews(soup)
    result["stock"]          = get_stock(soup)
    my_specs_raw, _ = extract_specs(result["name"] or "")
    result["pack_count"]     = int(my_specs_raw.get("pack_count", 1) or 1)
    result["images"]         = get_images(soup)
    result["bullets"]        = get_bullets(soup)
    result["description"]    = get_description(soup)
    result["sellers"]        = get_seller_count(soup)
    result["img"]            = cat_icon(result["cat"])

    amazon_ppu = get_price_per_unit_amazon(soup)
    amazon_ppu_label = get_price_unit_label(soup)
    if amazon_ppu:
        result["amazon_price_per_unit"] = amazon_ppu
        result["amazon_price_per_unit_label"] = amazon_ppu_label
        print(f"    Amazon PPU    : ${amazon_ppu}/{amazon_ppu_label or 'unit'}")

    also_bought = get_also_bought(soup, limit=20)
    result["also_bought_count"] = len(also_bought)

    scraped_price = get_price(soup)
    if scraped_price:
        result["scraped_price"] = scraped_price
        result["price"] = my_price if my_price > 0 else scraped_price
    result["price_per_unit"] = round(result["price"] / max(result["pack_count"], 1), 2)

    if category == "auto" or not category:
        category = detect_category(result["cat"], result["name"], result["brand"])
        result["category"] = category
    if not subcategory:
        subcategory = detect_subcategory(category, result["name"], result["bullets"])
        result["subcategory"] = subcategory

    print(f"  ✓ {(result['name'] or asin)[:60]}")
    print(f"    Scraped price : ${result['scraped_price']}")
    print(f"    My price      : ${result['price']}")
    print(f"    Stock         : {result['stock']}")
    print(f"    Rating        : {result['rating']} ({result['review_count']} reviews)")
    print(f"    Category      : {result['cat']}")
    print(f"    Detected cat  : {category} / {subcategory or 'general'}")
    print(f"    Brand         : {result['brand']}")
    time.sleep(DELAY)

    competitors = []
    if comp_mode in ("brand", "both"):
        print(f"\n  → [Brand mode] Category-aware competitor search...")
        product_ref = {
            'name': result["name"], 'price': result["price"],
            '_specs': my_specs_raw,
            'amazon_category': result.get('category_path', result.get('cat', ''))
        }
        brand_comps = scrape_competitors(
            title=result["name"], brand=result["brand"],
            my_asin=asin, my_price=result["price"],
            category=category, subcategory=subcategory,
            custom_search=custom_search, max_results=8,
            marketplace=marketplace, zipcode=zipcode,
            also_bought_asins=also_bought,
            my_product_ref=product_ref
        )
        for c in brand_comps: c["comp_type"] = "brand"
        competitors += brand_comps

    if comp_mode in ("reseller", "both"):
        print(f"\n  → [Reseller mode] Fetching offer listing...")
        time.sleep(DELAY)
        reseller_comps = scrape_resellers(asin, result["price"], max_results=10, marketplace=marketplace)
        for c in reseller_comps: c["comp_type"] = "reseller"
        competitors += reseller_comps

    # Deduplicate
    seen = set()
    deduped = []
    for c in competitors:
        key = (round(c["price"], 2), c.get("asin",""), c.get("seller",""))
        if key not in seen:
            seen.add(key)
            deduped.append(c)
    competitors = sorted(deduped, key=lambda x: x.get('confidence', 0), reverse=True)

    if competitors:
        result["compOffers"] = competitors
        prices      = [c["price"] for c in competitors]
        unit_prices = [c.get("price_per_unit", c["price"]) for c in competitors]
        result["compLow"]       = min(prices)
        result["compHigh"]      = max(prices)
        result["compAvg"]       = round(sum(prices) / len(prices), 2)
        result["compLowUnit"]   = round(min(unit_prices), 2)
        result["compHighUnit"]  = round(max(unit_prices), 2)
        result["compAvgUnit"]   = round(sum(unit_prices) / len(unit_prices), 2)
        result["sellers"]       = len(competitors)
        result["avg_confidence"]= round(sum(c.get("confidence",0) for c in competitors) / len(competitors))
        print(f"    {len(competitors)} competitors | low=${result['compLow']} | high=${result['compHigh']}")
        for c in competitors[:5]:
            tag = "CHEAPER" if c["is_cheaper"] else "higher "
            print(f"    [{tag}] ${c['price']:>7.2f}  {c['name'][:45]}")
    else:
        print("    No competitors found")

    if result["price"] > 0 and result["compLow"] > 0:
        result["gap"] = round((result["price"] - result["compLow"]) / result["compLow"] * 100, 1)
    gap = result["gap"]
    if   abs(gap) > 15: result["urgency"] = "critical"
    elif abs(gap) > 10: result["urgency"] = "high"
    elif abs(gap) > 5:  result["urgency"] = "medium"
    else:               result["urgency"] = "low"
    if result["stock"] == "oos": result["urgency"] = "high"

    result["scrape_status"] = "ok"
    return result

# ── SAVE ──────────────────────────────────────────────────────
def save(product):
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    existing_products = []
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
                existing_products = existing.get("products", [])
        except: existing_products = []
    found = False
    for i, p in enumerate(existing_products):
        if p.get("asin") == product["asin"]:
            existing_products[i] = product; found = True; break
    if not found:
        existing_products.append(product)
    success_count = sum(1 for p in existing_products if p.get("scrape_status") == "ok")
    output = {
        "scraped_at":   ts,
        "total":        len(existing_products),
        "success":      success_count,
        "success_rate": round(success_count / len(existing_products) * 100, 1) if existing_products else 0,
        "products":     existing_products
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n  ✓ Saved → {OUTPUT_FILE} ({len(existing_products)} total products)")

def ask(prompt, cast=str, default=None):
    suffix = f" [{default}]" if default is not None else ""
    while True:
        raw = input(f"  {prompt}{suffix}: ").strip()
        if not raw and default is not None: return default
        try: return cast(raw)
        except: print(f"    ✗ Invalid input, try again")

if __name__ == "__main__":
    print("\n" + "="*55)
    print("  PriceIQ — Category-Aware Scraper v2")
    print("="*55)

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('asin',       nargs='?', default=None)
    parser.add_argument('my_price',   nargs='?', type=float, default=0)
    parser.add_argument('cost',       nargs='?', type=float, default=0)
    parser.add_argument('floor',      nargs='?', type=float, default=0)
    parser.add_argument('map_price',  nargs='?', type=float, default=0)
    parser.add_argument('--comp-mode',    dest='comp_mode',    default='brand',
                        choices=['brand','reseller','both'])
    parser.add_argument('--category',     dest='category',     default='auto')
    parser.add_argument('--subcategory',  dest='subcategory',  default='')
    parser.add_argument('--custom-search',dest='custom_search',default='')
    parser.add_argument('--zipcode',      dest='zipcode',      default='')
    parser.add_argument('--marketplace',  dest='marketplace',  default='com')
    args = parser.parse_args()

    if args.asin:
        asin = args.asin.strip().upper()
        my_price = args.my_price; cost = args.cost; floor = args.floor
        map_price = args.map_price; comp_mode = args.comp_mode
        category = args.category; subcategory = args.subcategory
        custom_search = args.custom_search
        zipcode = args.zipcode; marketplace = args.marketplace
    else:
        print("\n  Enter product details\n")
        asin = ask("ASIN (10 chars)", str).upper()
        if len(asin) != 10: print("  ✗ ASIN must be 10 characters"); sys.exit(1)
        my_price  = ask("My price ($)",  float, 0)
        cost      = ask("Cost ($)",      float, 0)
        floor     = ask("Floor ($)",     float, 0)
        map_price = ask("MAP ($)",       float, 0)
        print("\n  Competitor mode: brand | reseller | both")
        comp_mode = ask("Comp mode", str, "brand").strip().lower()
        if comp_mode not in ("brand","reseller","both"): comp_mode = "brand"
        print(f"\n  Categories: {', '.join(CATEGORY_CONFIG.keys())}, auto")
        category = ask("Category", str, "auto").strip().lower()
        if category in CATEGORY_CONFIG:
            subs = list(CATEGORY_CONFIG[category].get("subcategories",{}).keys())
            if subs:
                print(f"  Subcategories for {category}: {', '.join(subs)}")
        subcategory = ask("Subcategory (or blank)", str, "").strip().lower()
        custom_search = ask("Custom search query (or blank)", str, "").strip()

    print(f"\n  Scraping {asin}...")
    print("="*55)
    product = scrape(asin, my_price=my_price, cost=cost, floor=floor,
                     map_price=map_price, comp_mode=comp_mode,
                     category=category, subcategory=subcategory,
                     custom_search=custom_search,
                     zipcode=zipcode, marketplace=marketplace)

    print("\n" + "="*55)
    print("  RESULTS")
    print("="*55)
    print(f"  Product   : {product['name'] or 'N/A'}")
    print(f"  Category  : {product['category']} / {product['subcategory'] or 'general'}")
    print(f"  Price     : ${product['price']} (scraped: ${product['scraped_price']})")
    print(f"  Stock     : {product['stock']}")
    rev = f"{product['review_count']:,} reviews" if product['review_count'] else 'N/A'
    print(f"  Rating    : {product['rating']} ({rev})")
    print(f"  Gap       : {product['gap']}%")
    print(f"  Urgency   : {product['urgency'].upper()}")
    print(f"  Comps     : {len(product['compOffers'])} found")
    print(f"  Status    : {product['scrape_status'].upper()}")
    save(product)
    print(f"\n  ✓ Output → {OUTPUT_FILE}")
    print("="*55 + "\n")
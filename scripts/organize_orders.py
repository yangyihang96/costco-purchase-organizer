#!/usr/bin/env python3
"""Normalize Costco purchase exports and build a local organizer report."""

from __future__ import annotations

import argparse
import base64
import csv
import html as html_module
import json
import mimetypes
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import build_image_report
import build_report


FIELD_ALIASES = {
    "order_date": [
        "transaction date",
        "purchase date",
        "sale date",
        "receipt date",
        "date",
        "order date",
        "ordered on",
    ],
    "order_id": [
        "transaction id",
        "transaction number",
        "receipt number",
        "receipt no",
        "receipt id",
        "order id",
        "order number",
        "invoice number",
    ],
    "item_number": ["item number", "item #", "item no", "item id", "sku", "product code", "costco item"],
    "title": ["description", "item description", "product description", "product name", "item", "title", "name"],
    "quantity": ["quantity", "qty", "item quantity", "units"],
    "amount": [
        "item total",
        "line total",
        "extended price",
        "net amount",
        "total charged",
        "order total",
        "total",
        "price",
        "amount",
        "net total",
    ],
    "tax": ["tax", "gst", "sales tax"],
    "member_savings": [
        "member savings",
        "instant savings",
        "coupon savings",
        "warehouse savings",
        "online savings",
        "savings",
        "discount",
        "discount amount",
        "promotion",
        "promotion savings",
        "rebate",
    ],
    "warehouse": ["warehouse", "warehouse name", "location", "store", "store location", "club", "home warehouse"],
    "channel": ["channel", "order type", "purchase type", "department", "source", "fulfilment", "fulfillment"],
    "status": ["status", "order status", "receipt status"],
    "receipt_path": ["receipt path", "receipt", "invoice path", "invoice", "pdf path", "source receipt", "source invoice"],
    "image": [
        "image",
        "image url",
        "image_url",
        "product image",
        "product image url",
        "product photo",
        "photo",
        "photo url",
        "thumbnail",
        "thumbnail url",
        "thumbnail path",
        "image path",
        "picture",
    ],
    "executive_reward_eligible": [
        "executive reward eligible",
        "reward eligible",
        "2% reward eligible",
        "2 percent reward eligible",
        "qualified executive spend",
        "executive qualified",
        "qualified spend",
    ],
    "item_is_savings_line": [
        "item is savings line",
        "item_is_savings_line",
        "is savings line",
        "savings line",
        "discount line",
        "is discount line",
    ],
}


CATEGORY_KEYWORDS = [
    ("Rewards & Credits", ["redeem rewards", "reward redemption"]),
    ("Promotions & Discounts", ["pick n mix"]),
    ("Warehouse Visit", ["costco wholesale", "costco warehouse", "warehouse purchase"]),
    ("Membership & Services", ["membership", "renewal", "executive upgrade", "shop card", "costco services"]),
    ("Fuel", ["fuel", "petrol", "diesel", "unleaded", "e10", "ulp91", "regular e10"]),
    ("Automotive", ["tyre", "tire", "michelin", "bridgestone", "motor oil"]),
    ("Electronics & Appliances", ["tv", "television", "laptop", "computer", "monitor", "iphone", "ipad", "appliance", "washer", "dryer", "fridge", "refrigerator", "vacuum", "air fryer", "camera"]),
    ("Pet", ["felix", "fussy cat", "fancy feast", "ffeast", "fncy fst", "dine mix", "catit", "dog food", "dog treat", "dog treats", "cat", "pet", "litter", "leash", "pet food"]),
    ("Health & Personal Care", ["sensodyne", "papaw", "protein", "vitamin", "supplement", "medicine", "pharmacy", "toothpaste", "shampoo", "soap", "conditioner", "razor", "sunscreen"]),
    ("Household Essentials", ["omo", "lndry", "laundry", "tissue", "toilet paper", "bath tissue", "paper towel", "detergent", "dishwasher", "cleaning", "garbage bag", "freez bag", "freezer bag", "zipper", "baby wipes", "wipes", "foil", "wrap", "nappy", "diaper", "brita", "battery", "batteries", "batters"]),
    ("Meat & Seafood", ["tomahawk", "steak", "beef", "short ribs", "karubi", "salmon", "snapper", "sashimi", "seafood", "fish", "basa", "squid", "whelk", "chicken breast", "chicken breasts", "chicken bl", "pork", "ham", "tuna", "norlax"]),
    ("Dairy & Eggs", ["free range", "egg", "eggs", "quail eggs", "tofu", "milk", "cheese", "yoghurt", "yogurt"]),
    ("Fresh Produce", ["mini roma", "cherry truss", "carrot", "carrots", "potato", "potatoes", "tomato", "tomatoes", "cucumber", "cucumbers", "cucmber", "mushroom", "mushrooms", "lettuce", "sweetcorn", "corn", "cauli", "cauliflower", "blueberries", "strawberry", "strawberries", "peach", "peaches", "spring onions", "garlic shoot", "wombok", "mesclun"]),
    ("Beverages", ["coke", "coca cola", "soda", "sparkling", "spark", "coconut water", "water", "coffee pods", "coffee", "lassi", "nu-pure", "np spark", "vittoria"]),
    ("Pantry & Snacks", ["ichiban", "ginseng", "noodle", "noodles", "rice", "pasta", "snack", "popcorn", "beef sticks", "pork floss", "seaweed", "dressing", "dressin", "wasabi", "beancurd", "egg roll", "phoenix egg roll", "butter egg roll", "pastry", "truffle", "doughlicious", "crunchies", "naan", "tortillas", "bread", "toast", "muff", "muffin", "muffins", "bagels", "ppr grndr", "grndr", "pepper grinder", "paprika", "sauce", "oil", "cereal", "thai savour", "mini shells"]),
    ("Prepared Foods", ["hot dog", "caesar salad", "chirashi", "sticky rice", "phoenix roll", "roll", "salad"]),
    ("Grocery", ["coffee", "tea", "food", "water", "milk", "sauce", "oil", "rice", "pasta", "cereal", "rotisserie", "bread", "bakery", "fruit", "vegetable", "meat", "seafood", "cheese", "yoghurt", "yogurt", "egg"]),
    ("Home & Furniture", ["furniture", "mattress", "sofa", "chair", "table", "storage", "shelf", "bedding", "towel", "kitchen", "cookware"]),
    ("Clothing", ["shirt", "shoe", "sock", "jacket", "pants", "dress", "hat", "glove", "underwear"]),
    ("Office", ["notebook", "paper", "pen", "pencil", "desk", "folder", "label", "printer", "ink", "stationery"]),
]


CATEGORY_LABELS = {
    "zh": {
        "Warehouse Visit": "仓库消费",
        "Promotions & Discounts": "促销折扣",
        "Membership & Services": "会员与服务",
        "Fuel": "燃油",
        "Automotive": "汽车用品",
        "Electronics & Appliances": "电子与电器",
        "Household Essentials": "日用品",
        "Meat & Seafood": "肉类海鲜",
        "Dairy & Eggs": "乳品鸡蛋",
        "Fresh Produce": "果蔬",
        "Beverages": "饮料",
        "Pantry & Snacks": "零食干货",
        "Prepared Foods": "熟食餐饮",
        "Grocery": "食品杂货",
        "Health & Personal Care": "健康个护",
        "Home & Furniture": "家居家具",
        "Clothing": "服饰",
        "Pet": "宠物",
        "Office": "办公",
        "Rewards & Credits": "Rewards 抵扣",
        "General Purchases": "其他消费",
    },
    "en": {
        "Warehouse Visit": "Warehouse Visit",
        "Promotions & Discounts": "Promotions & Discounts",
        "Membership & Services": "Membership & Services",
        "Fuel": "Fuel",
        "Automotive": "Automotive",
        "Electronics & Appliances": "Electronics & Appliances",
        "Household Essentials": "Household Essentials",
        "Meat & Seafood": "Meat & Seafood",
        "Dairy & Eggs": "Dairy & Eggs",
        "Fresh Produce": "Fresh Produce",
        "Beverages": "Beverages",
        "Pantry & Snacks": "Pantry & Snacks",
        "Prepared Foods": "Prepared Foods",
        "Grocery": "Grocery",
        "Health & Personal Care": "Health & Personal Care",
        "Home & Furniture": "Home & Furniture",
        "Clothing": "Clothing",
        "Pet": "Pet",
        "Office": "Office",
        "Rewards & Credits": "Rewards & Credits",
        "General Purchases": "General Purchases",
    },
}


LABELS = {
    "zh": {
        "report_title": "Costco 购买整理报告",
        "generated_at": "生成时间",
        "sources": "来源",
        "files": "个文件",
        "read_only_badge": "只读整理 · 不登录 · 不付款 · 不退货",
        "total_spend": "总花费",
        "order_count": "交易数",
        "transaction_count": "交易数",
        "item_count": "物品数",
        "date_range": "日期范围",
        "core_metrics": "核心指标",
        "membership_value": "Costco 会员价值判断",
        "year": "年份",
        "membership_cost": "会员费",
        "membership_plan": "会员类型",
        "member_savings": "已识别会员优惠",
        "executive_reward": "2% reward",
        "recognized_value": "已识别价值",
        "qualified_executive_spend": "Executive 合格消费",
        "executive_upgrade": "Executive 升级费",
        "upgrade_net_value": "升级净值",
        "net_value": "净值",
        "basis": "口径",
        "amount_top": "最高消费日",
        "amount_top5": "最高消费日 Top5",
        "monthly_ranking": "月度排序",
        "repeat_purchase_top": "复购最多",
        "category_top": "类别 Top",
        "warehouse_top": "仓库 Top",
        "order_details": "交易明细",
        "long_term_rules": "长期整理规则",
        "date": "日期",
        "item": "物品",
        "amount": "金额",
        "category": "类别",
        "month": "月份",
        "transactions": "交易",
        "items": "物品",
        "status": "状态",
        "warehouse": "仓库",
        "channel": "渠道",
        "item_number": "商品号",
        "member_savings_short": "会员优惠",
        "receipt": "凭证",
        "no_monthly_data": "暂无月度数据",
        "no_repeat_purchase_data": "暂无复购数据",
        "no_category_data": "暂无类别数据",
        "no_amount_data": "暂无金额数据",
        "no_orders_data": "暂无交易数据",
        "untitled": "未命名",
        "unrecognized": "未识别",
        "unknown_month": "未识别月份",
        "uncategorized": "其他消费",
        "safety_footer": "只读整理 · 原始 CSV/PDF 仍是追溯依据 · 不处理登录、付款、退货或账户设置",
        "html_footer": "costco-purchase-organizer · 原始购买文件优先 · 敏感账户动作必须人工确认",
    },
    "en": {
        "report_title": "Costco Purchase Report",
        "generated_at": "Generated",
        "sources": "Sources",
        "files": "files",
        "read_only_badge": "Read-only · No login · No payment · No returns",
        "total_spend": "Total Spend",
        "order_count": "Transactions",
        "transaction_count": "Transactions",
        "item_count": "Items",
        "date_range": "Date Range",
        "core_metrics": "Core Metrics",
        "membership_value": "Costco Membership Value",
        "year": "Year",
        "membership_cost": "Membership Cost",
        "membership_plan": "Membership Plan",
        "member_savings": "Member Savings Found",
        "executive_reward": "Executive 2% Reward",
        "recognized_value": "Recognized Value",
        "qualified_executive_spend": "Qualified Executive Spend",
        "executive_upgrade": "Executive Upgrade Cost",
        "upgrade_net_value": "Upgrade Net Value",
        "net_value": "Net Value",
        "basis": "Basis",
        "amount_top": "Top Spend Days",
        "amount_top5": "Top Spend Days 5",
        "monthly_ranking": "Monthly Ranking",
        "repeat_purchase_top": "Most Repurchased",
        "category_top": "Category Top",
        "warehouse_top": "Warehouse Top",
        "order_details": "Transaction Details",
        "long_term_rules": "Long-Term Rules",
        "date": "Date",
        "item": "Item",
        "amount": "Amount",
        "category": "Category",
        "month": "Month",
        "transactions": "Transactions",
        "items": "Items",
        "status": "Status",
        "warehouse": "Warehouse",
        "channel": "Channel",
        "item_number": "Item #",
        "member_savings_short": "Member Savings",
        "receipt": "Receipt",
        "no_monthly_data": "No monthly data",
        "no_repeat_purchase_data": "No repeat purchase data",
        "no_category_data": "No category data",
        "no_amount_data": "No amount data",
        "no_orders_data": "No transaction data",
        "untitled": "Untitled",
        "unrecognized": "Unrecognized",
        "unknown_month": "Unknown month",
        "uncategorized": "General Purchases",
        "safety_footer": "Read-only · Original CSV/PDF remains the source of truth · No login, payment, returns, or account changes",
        "html_footer": "costco-purchase-organizer · Original purchase files first · Sensitive account actions require manual confirmation",
    },
}


REGION_CONFIG = {
    "au": {
        "country": "Australia",
        "country_zh": "澳洲",
        "site_url": "https://www.costco.com.au",
        "currency": "AUD",
        "membership_cost": "65",
        "executive_upgrade_cost": "65",
        "executive_reward_cap": "1000",
        "executive_supported": True,
    },
    "us": {
        "country": "United States",
        "country_zh": "美国",
        "site_url": "https://www.costco.com",
        "currency": "USD",
        "membership_cost": "65",
        "executive_upgrade_cost": "65",
        "executive_reward_cap": "1250",
        "executive_supported": True,
    },
    "ca": {
        "country": "Canada",
        "country_zh": "加拿大",
        "site_url": "https://www.costco.ca",
        "currency": "CAD",
        "membership_cost": "65",
        "executive_upgrade_cost": "65",
        "executive_reward_cap": "1250",
        "executive_supported": True,
    },
    "uk": {
        "country": "United Kingdom",
        "country_zh": "英国",
        "site_url": "https://www.costco.co.uk",
        "currency": "GBP",
        "membership_cost": "42",
        "executive_upgrade_cost": "42",
        "executive_reward_cap": "500",
        "executive_supported": True,
    },
    "mx": {
        "country": "Mexico",
        "country_zh": "墨西哥",
        "site_url": "https://www.costco.com.mx",
        "currency": "MXN",
        "membership_cost": "600",
        "executive_upgrade_cost": "600",
        "executive_reward_cap": "10000",
        "executive_supported": True,
    },
    "kr": {
        "country": "South Korea",
        "country_zh": "韩国",
        "site_url": "https://www.costco.co.kr",
        "currency": "KRW",
        "membership_cost": "43000",
        "executive_upgrade_cost": "43000",
        "executive_reward_cap": "1200000",
        "executive_supported": True,
    },
    "tw": {
        "country": "Taiwan",
        "country_zh": "台湾",
        "site_url": "https://www.costco.com.tw",
        "currency": "TWD",
        "membership_cost": "1350",
        "executive_upgrade_cost": "1650",
        "executive_reward_cap": "30000",
        "executive_supported": True,
    },
    "jp": {
        "country": "Japan",
        "country_zh": "日本",
        "site_url": "https://www.costco.co.jp",
        "currency": "JPY",
        "membership_cost": "5280",
        "executive_upgrade_cost": "5280",
        "executive_reward_cap": "110000",
        "executive_supported": True,
    },
    "is": {
        "country": "Iceland",
        "country_zh": "冰岛",
        "site_url": "https://www.costco.is",
        "currency": "ISK",
        "membership_cost": "4800",
        "executive_upgrade_cost": "",
        "executive_reward_cap": "0",
        "executive_supported": False,
    },
    "fr": {
        "country": "France",
        "country_zh": "法国",
        "site_url": "https://www.costco.fr",
        "currency": "EUR",
        "membership_cost": "36",
        "executive_upgrade_cost": "",
        "executive_reward_cap": "0",
        "executive_supported": False,
    },
    "es": {
        "country": "Spain",
        "country_zh": "西班牙",
        "site_url": "https://www.costco.es",
        "currency": "EUR",
        "membership_cost": "36.30",
        "executive_upgrade_cost": "",
        "executive_reward_cap": "0",
        "executive_supported": False,
    },
    "nz": {
        "country": "New Zealand",
        "country_zh": "新西兰",
        "site_url": "https://www.costco.co.nz",
        "currency": "NZD",
        "membership_cost": "60",
        "executive_upgrade_cost": "",
        "executive_reward_cap": "0",
        "executive_supported": False,
    },
    "se": {
        "country": "Sweden",
        "country_zh": "瑞典",
        "site_url": "https://www.costco.se",
        "currency": "SEK",
        "membership_cost": "500",
        "executive_upgrade_cost": "",
        "executive_reward_cap": "0",
        "executive_supported": False,
    },
    "cn": {
        "country": "China",
        "country_zh": "中国大陆",
        "site_url": "https://www.costco.cn",
        "currency": "CNY",
        "membership_cost": "",
        "executive_upgrade_cost": "",
        "executive_reward_cap": "0",
        "executive_supported": False,
    },
}


REGION_ALIASES = {
    "australia": "au",
    "澳洲": "au",
    "au": "au",
    "aus": "au",
    "us": "us",
    "usa": "us",
    "united-states": "us",
    "united states": "us",
    "america": "us",
    "美国": "us",
    "ca": "ca",
    "canada": "ca",
    "加拿大": "ca",
    "uk": "uk",
    "gb": "uk",
    "united-kingdom": "uk",
    "united kingdom": "uk",
    "england": "uk",
    "英国": "uk",
    "mx": "mx",
    "mexico": "mx",
    "méxico": "mx",
    "墨西哥": "mx",
    "kr": "kr",
    "korea": "kr",
    "south-korea": "kr",
    "south korea": "kr",
    "韩国": "kr",
    "tw": "tw",
    "taiwan": "tw",
    "台湾": "tw",
    "jp": "jp",
    "japan": "jp",
    "日本": "jp",
    "is": "is",
    "iceland": "is",
    "冰岛": "is",
    "fr": "fr",
    "france": "fr",
    "法国": "fr",
    "es": "es",
    "spain": "es",
    "西班牙": "es",
    "nz": "nz",
    "new-zealand": "nz",
    "new zealand": "nz",
    "新西兰": "nz",
    "se": "se",
    "sweden": "se",
    "瑞典": "se",
    "cn": "cn",
    "china": "cn",
    "mainland-china": "cn",
    "mainland china": "cn",
    "中国": "cn",
    "中国大陆": "cn",
}


DATE_FORMATS = [
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%d-%m-%Y",
    "%m-%d-%Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%d %b %Y",
    "%d %B %Y",
]


def resolve_language(language: str | None = "auto") -> str:
    raw = (language or "auto").strip().lower().replace("_", "-")
    if raw in {"zh", "zh-cn", "zh-hans", "cn", "chinese", "中文"}:
        return "zh"
    if raw in {"en", "en-us", "en-au", "en-gb", "english"}:
        return "en"
    env_language = os.environ.get("COSTCO_REPORT_LANGUAGE", "")
    if raw == "auto" and env_language:
        return resolve_language(env_language)
    if raw == "auto":
        for key in ["LC_ALL", "LC_MESSAGES", "LANG"]:
            locale = os.environ.get(key, "").strip().lower().replace("_", "-")
            if locale.startswith("zh"):
                return "zh"
            if locale.startswith("en"):
                return "en"
    return "zh"


def normalize_region(region: str | None = "au") -> str:
    raw = (region or "au").strip().lower().replace("_", "-")
    if raw in REGION_CONFIG:
        return raw
    if raw in REGION_ALIASES:
        return REGION_ALIASES[raw]
    raise ValueError(f"Unsupported Costco region: {region}")


def region_config(region: str | None = "au") -> dict:
    code = normalize_region(region)
    return {"code": code, **REGION_CONFIG[code]}


def localized_region(region_info: dict, language: str) -> dict:
    return {
        "code": region_info["code"],
        "country": region_info["country_zh"] if language == "zh" else region_info["country"],
        "country_en": region_info["country"],
        "site_url": region_info["site_url"],
        "currency": region_info["currency"],
        "executive_supported": region_info.get("executive_supported", False),
    }


def region_default(value: str | Decimal | None, generic_default: str, region_info: dict, key: str):
    if value is None:
        return region_info.get(key, "") or value
    text_value = str(value).strip()
    if text_value == "":
        return region_info.get(key, "") or value
    if region_info["code"] != "au" and text_value == generic_default and region_info.get(key):
        return region_info[key]
    return value


def report_labels(language: str | None) -> dict:
    resolved = resolve_language(language)
    labels = dict(LABELS["zh"])
    labels.update(LABELS.get(resolved, {}))
    return labels


def normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9%#]+", " ", (value or "").strip().lower()).strip()


def normalize_row(row: dict) -> dict:
    return {normalize_header(k): (v or "").strip() for k, v in row.items()}


def pick(row: dict, field: str) -> str:
    for alias in FIELD_ALIASES[field]:
        value = row.get(normalize_header(alias), "")
        if value:
            return value
    return ""


def parse_quantity(value: str) -> int:
    if not value:
        return 1
    match = re.search(r"-?\d+", value.replace(",", ""))
    if not match:
        return 1
    return max(1, int(match.group(0)))


def parse_bool(value: str) -> bool:
    return truthy(value)


def parse_money(value: str, default_currency: str = "AUD") -> tuple[Decimal | None, str]:
    raw = (value or "").strip()
    if not raw:
        return None, default_currency
    currency = default_currency
    upper = raw.upper()
    if "AUD" in upper or "A$" in upper or "AU$" in upper:
        currency = "AUD"
    elif "USD" in upper or "US$" in upper:
        currency = "USD"
    elif "NZD" in upper or "NZ$" in upper:
        currency = "NZD"
    elif "GBP" in upper or "£" in raw:
        currency = "GBP"
    elif "EUR" in upper or "€" in raw:
        currency = "EUR"
    elif "CAD" in upper or "CA$" in upper or "C$" in upper:
        currency = "CAD"
    elif "JPY" in upper:
        currency = "JPY"
    elif "KRW" in upper:
        currency = "KRW"
    elif "TWD" in upper or "NT$" in upper:
        currency = "TWD"
    elif "MXN" in upper or "M.N" in upper:
        currency = "MXN"
    elif "ISK" in upper:
        currency = "ISK"
    elif "SEK" in upper:
        currency = "SEK"
    elif "CNY" in upper or "RMB" in upper:
        currency = "CNY"
    negative = "(" in raw and ")" in raw
    cleaned = re.sub(r"[^0-9.\-]", "", raw.replace(",", ""))
    if cleaned in {"", "-", "."}:
        return None, currency
    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        return None, currency
    if negative:
        amount = -amount
    return amount, currency


def format_money(amount: Decimal | None, currency: str) -> str:
    if amount is None:
        return ""
    quantized = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{currency} {quantized}"


def canonical_date(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            pass
    return raw


def record_year(value: str) -> int | None:
    if not value or not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        return None
    return int(value[:4])


def record_month(value: str, language: str = "zh") -> str:
    if value and re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        return value[:7]
    return report_labels(language)["unknown_month"]


def month_sort_key(month: str) -> str:
    return month if re.match(r"^\d{4}-\d{2}$", month or "") else "0000-00"


def format_date_range(dates: list[str], language: str) -> str:
    labels = report_labels(language)
    if not dates:
        return labels["unrecognized"]
    connector = " to " if language == "en" else " 至 "
    return f"{min(dates)}{connector}{max(dates)}"


def keyword_matches(text: str, keyword: str) -> bool:
    escaped = re.escape(keyword.lower()).replace(r"\ ", r"\s+")
    return re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", text) is not None


def infer_category(title: str) -> str:
    lower = (title or "").lower()
    normalized = normalize_lookup_key(lower)
    if keyword_matches(lower, "hot dog") or keyword_matches(normalized, "hot dog"):
        return "Prepared Foods"
    for category, keywords in CATEGORY_KEYWORDS:
        if any(keyword_matches(lower, keyword) or keyword_matches(normalized, keyword) for keyword in keywords):
            return category
    return "General Purchases"


def localized_category(category_key: str, language: str) -> str:
    resolved = resolve_language(language)
    labels = CATEGORY_LABELS.get(resolved, CATEGORY_LABELS["zh"])
    return labels.get(category_key, report_labels(resolved)["uncategorized"])


def truthy(value: str) -> bool:
    return (value or "").strip().lower() in {"1", "y", "yes", "true", "eligible", "qualified"}


def falsey(value: str) -> bool:
    return (value or "").strip().lower() in {"0", "n", "no", "false", "excluded", "ineligible", "not eligible"}


def file_to_data_uri(path: str) -> str:
    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
    with open(path, "rb") as handle:
        encoded = base64.b64encode(handle.read()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def normalize_product_image(
    raw: str,
    source_path: str,
    title: str,
    category_key: str,
    language: str,
    item_number: str = "",
    image_lookup: dict | None = None,
) -> dict:
    value = (raw or "").strip()
    if value:
        if value.startswith("data:") or re.match(r"^https?://", value, re.IGNORECASE):
            return {
                "product_image": value,
                "product_image_source": "provided",
                "product_image_alt": product_image_alt(title, language),
            }
        candidate = value if os.path.isabs(value) else os.path.join(os.path.dirname(os.path.abspath(source_path)), value)
        if os.path.exists(candidate):
            return {
                "product_image": file_to_data_uri(candidate),
                "product_image_source": "provided",
                "product_image_path": os.path.abspath(candidate),
                "product_image_alt": product_image_alt(title, language),
            }
        return {
            "product_image": value,
            "product_image_source": "provided",
            "product_image_alt": product_image_alt(title, language),
        }
    lookup_entry = lookup_product_image(image_lookup or {}, item_number, title)
    if lookup_entry:
        image_value = (lookup_entry.get("image") or "").strip()
        base_path = lookup_entry.get("lookup_file", source_path)
        if image_value:
            image_info = normalize_lookup_image_value(image_value, base_path, title, language)
            image_info["product_image_source"] = lookup_entry.get("image_source") or lookup_entry.get("source") or "real_photo_lookup"
            if lookup_entry.get("image_source_url"):
                image_info["product_image_source_url"] = lookup_entry["image_source_url"]
            if lookup_entry.get("title"):
                image_info["product_image_lookup_title"] = lookup_entry["title"]
            return image_info
    return {
        "product_image": "",
        "product_image_source": "missing",
        "product_image_missing": True,
        "product_image_alt": product_image_alt(title, language),
    }


def normalize_lookup_image_value(image_value: str, lookup_path: str, title: str, language: str) -> dict:
    if image_value.startswith("data:") or re.match(r"^https?://", image_value, re.IGNORECASE):
        return {
            "product_image": image_value,
            "product_image_alt": product_image_alt(title, language),
        }
    candidate = image_value if os.path.isabs(image_value) else os.path.join(os.path.dirname(os.path.abspath(lookup_path)), image_value)
    if os.path.exists(candidate):
        return {
            "product_image": file_to_data_uri(candidate),
            "product_image_path": os.path.abspath(candidate),
            "product_image_alt": product_image_alt(title, language),
        }
    return {
        "product_image": image_value,
        "product_image_alt": product_image_alt(title, language),
    }


def lookup_product_image(image_lookup: dict, item_number: str, title: str) -> dict | None:
    if not image_lookup:
        return None
    by_item = image_lookup.get("by_item_number", {})
    clean_item = (item_number or "").strip()
    if clean_item and clean_item in by_item:
        return by_item[clean_item]
    by_title = image_lookup.get("by_title", {})
    title_key = normalize_lookup_key(title)
    if title_key and title_key in by_title:
        return by_title[title_key]
    return None


def normalize_lookup_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").strip().lower()).strip()


def load_image_lookup(paths: list[str] | None) -> dict:
    lookup = {"by_item_number": {}, "by_title": {}}
    for path in paths or []:
        if not path:
            continue
        if path.lower().endswith(".json"):
            load_json_image_lookup(path, lookup)
        else:
            load_csv_image_lookup(path, lookup)
    return lookup


def load_json_image_lookup(path: str, lookup: dict) -> None:
    with open(path, "r", encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict) and ("by_item_number" in data or "by_title" in data):
        rows = []
        for item_number, entry in (data.get("by_item_number") or {}).items():
            row = dict(entry) if isinstance(entry, dict) else {"image": str(entry)}
            row["item_number"] = str(item_number)
            rows.append(row)
        for title, entry in (data.get("by_title") or {}).items():
            row = dict(entry) if isinstance(entry, dict) else {"image": str(entry)}
            row["title"] = str(title)
            rows.append(row)
    elif isinstance(data, dict):
        rows = []
        for key, entry in data.items():
            row = dict(entry) if isinstance(entry, dict) else {"image": str(entry)}
            if str(key).isdigit():
                row["item_number"] = str(key)
            else:
                row["title"] = str(key)
            rows.append(row)
    else:
        rows = []
    register_image_lookup_rows(rows, path, lookup)


def load_csv_image_lookup(path: str, lookup: dict) -> None:
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        rows = [normalize_row(row) for row in csv.DictReader(handle)]
    register_image_lookup_rows(rows, path, lookup)


def register_image_lookup_rows(rows: list[dict], path: str, lookup: dict) -> None:
    for row in rows:
        item_number = first_present(row, ["item_number", "item #", "item no", "sku", "costco item"])
        title = first_present(row, ["title", "name", "description", "item", "product name"])
        image = first_present(row, ["image", "image url", "image_url", "product image", "product photo", "photo", "thumbnail"])
        if not image:
            continue
        entry = {
            "item_number": item_number,
            "title": title,
            "image": image,
            "image_source": first_present(row, ["image_source", "image source", "source"]),
            "image_source_url": first_present(row, ["image_source_url", "image source url", "source_url", "source url", "url"]),
            "lookup_file": os.path.abspath(path),
        }
        if item_number:
            lookup["by_item_number"][item_number] = entry
        title_key = normalize_lookup_key(title)
        if title_key:
            lookup["by_title"][title_key] = entry


def first_present(row: dict, keys: list[str]) -> str:
    for key in keys:
        value = row.get(normalize_header(key), row.get(key, ""))
        if value:
            return str(value).strip()
    return ""


def product_image_alt(title: str, language: str) -> str:
    name = shorten_title(title, max_chars=38, language=language)
    return f"{name} product photo" if language == "en" else f"{name} 商品图片"


def generated_category_image_info(category_key: str, category_label: str, language: str) -> dict:
    return {
        "category_image": generated_category_image(category_key),
        "category_image_source": "generated_category_illustration",
        "category_image_alt": (
            f"{category_label} category illustration"
            if language == "en"
            else f"{category_label} 类别插图"
        ),
    }


def generated_category_image(category_key: str) -> str:
    bg, accent, secondary = category_image_palette(category_key)
    shapes = category_image_shapes(category_key, accent, secondary).replace('fill="#ffffff"', 'fill="url(#shapeGloss)"')
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="144" height="104" viewBox="0 0 144 104">
<defs>
  <linearGradient id="cardBg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{bg}"/>
    <stop offset="0.58" stop-color="#ffffff"/>
    <stop offset="1" stop-color="#f8fbff"/>
  </linearGradient>
  <radialGradient id="cornerGlow" cx="0.72" cy="0.2" r="0.72">
    <stop offset="0" stop-color="#ffffff" stop-opacity="0.98"/>
    <stop offset="0.48" stop-color="{bg}" stop-opacity="0.76"/>
    <stop offset="1" stop-color="{bg}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="shapeGloss" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff"/>
    <stop offset="1" stop-color="#f4f8ff"/>
  </linearGradient>
  <filter id="softShadow" x="-20%" y="-20%" width="140%" height="145%">
    <feDropShadow dx="0" dy="5" stdDeviation="4" flood-color="#0f172a" flood-opacity="0.16"/>
  </filter>
</defs>
<rect x="2" y="3" width="140" height="100" rx="20" fill="#cbd5e1" opacity="0.22"/>
<rect x="1" y="1" width="142" height="101" rx="20" fill="url(#cardBg)" stroke="#dbeafe" stroke-width="1.5"/>
<circle cx="113" cy="25" r="42" fill="url(#cornerGlow)"/>
<circle cx="28" cy="84" r="22" fill="#ffffff" opacity="0.58"/>
<path class="premium-highlight" d="M17 20c21-8 43-11 66-7" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round" opacity="0.62"/>
<path d="M18 88c20 4 43 4 70 0" fill="none" stroke="{accent}" stroke-width="3" stroke-linecap="round" opacity="0.12"/>
<g class="premium-category-mark" filter="url(#softShadow)">
{shapes}
</g>
<path class="premium-highlight" d="M100 19c10 2 18 8 23 17" fill="none" stroke="#ffffff" stroke-width="4" stroke-linecap="round" opacity="0.78"/>
</svg>"""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def category_image_palette(category_key: str) -> tuple[str, str, str]:
    palettes = {
        "Fuel": ("#eef6ff", "#0f5bd7", "#39a35b"),
        "Meat & Seafood": ("#fff1f2", "#c2410c", "#0f5bd7"),
        "Household Essentials": ("#eef6ff", "#0f5bd7", "#16a34a"),
        "Pantry & Snacks": ("#fff7ed", "#b45309", "#0f5bd7"),
        "Beverages": ("#eff6ff", "#0f5bd7", "#e31837"),
        "Dairy & Eggs": ("#f8fafc", "#2563eb", "#d97706"),
        "Fresh Produce": ("#f0fdf4", "#15803d", "#f97316"),
        "Pet": ("#f5f3ff", "#6d28d9", "#f59e0b"),
        "Health & Personal Care": ("#fdf2f8", "#be185d", "#0f5bd7"),
        "Prepared Foods": ("#fff7ed", "#c2410c", "#16a34a"),
        "Automotive": ("#eef2f5", "#344054", "#0f5bd7"),
        "Electronics & Appliances": ("#eef3ff", "#1d5ecb", "#64748b"),
        "Home & Furniture": ("#f2f5f7", "#2d65b3", "#475569"),
    }
    return palettes.get(category_key, ("#eef3ff", "#0f5bd7", "#64748b"))


def category_image_shapes(category_key: str, accent: str, secondary: str) -> str:
    if category_key == "Fuel":
        return f"""<rect x="42" y="24" width="38" height="58" rx="7" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<rect x="51" y="34" width="20" height="14" rx="3" fill="{accent}" opacity="0.18" stroke="{accent}" stroke-width="3"/>
<path d="M80 38h10l10 11v25c0 6 8 6 8 0V55" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M104 32c9 10 14 18 14 27a14 14 0 0 1-28 0c0-9 5-17 14-27Z" fill="{secondary}" opacity="0.18" stroke="{secondary}" stroke-width="4"/>"""
    if category_key == "Meat & Seafood":
        return f"""<path d="M36 58c0-18 18-32 38-28 18 4 28 18 22 34-7 17-31 21-48 12-8-4-12-10-12-18Z" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M56 48c11-7 25-6 32 4" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round" opacity="0.5"/>
<path d="M82 75c13-20 34-27 52-15-7 18-29 27-52 15Zm42-13 9-10v18Z" fill="#ffffff" stroke="{secondary}" stroke-width="5" stroke-linejoin="round"/>
<circle cx="115" cy="62" r="2.6" fill="{secondary}"/>"""
    if category_key == "Household Essentials":
        return f"""<rect x="42" y="24" width="38" height="62" rx="10" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M50 24v-8h22v8" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M51 44h20M51 58h20M51 72h14" stroke="{accent}" stroke-width="5" stroke-linecap="round"/>
<circle cx="102" cy="60" r="19" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>
<circle cx="102" cy="60" r="8" fill="{secondary}" opacity="0.2"/>"""
    if category_key == "Pantry & Snacks":
        return f"""<rect x="36" y="36" width="32" height="48" rx="8" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M42 28h20l3 10H39Z" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M82 30h30l8 52H74Z" fill="#ffffff" stroke="{secondary}" stroke-width="5" stroke-linejoin="round"/>
<path d="M84 46h28M82 61h32" stroke="{secondary}" stroke-width="4" stroke-linecap="round" opacity="0.58"/>"""
    if category_key == "Beverages":
        return f"""<path d="M45 20h25l-4 18v42c0 6-4 10-9 10s-9-4-9-10V38Z" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M47 50h20" stroke="{accent}" stroke-width="5" opacity="0.28"/>
<rect x="84" y="34" width="30" height="50" rx="8" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>
<path d="M89 49h20M89 65h20" stroke="{secondary}" stroke-width="4" stroke-linecap="round" opacity="0.58"/>"""
    if category_key == "Dairy & Eggs":
        return f"""<path d="M44 28h34l7 17v40H37V45Z" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M44 28 61 45h24M61 45v40" stroke="{accent}" stroke-width="4" opacity="0.52"/>
<ellipse cx="102" cy="68" rx="12" ry="16" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>
<ellipse cx="123" cy="68" rx="12" ry="16" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>"""
    if category_key == "Fresh Produce":
        return f"""<path d="M56 38c8-14 23-19 38-12-4 15-17 22-38 12Z" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M76 37c-16 10-24 25-24 46" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round"/>
<circle cx="93" cy="67" r="19" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>
<path d="M92 49c2-9 8-13 16-14" stroke="{accent}" stroke-width="5" stroke-linecap="round"/>"""
    if category_key == "Pet":
        return f"""<ellipse cx="72" cy="72" rx="42" ry="16" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M46 68c6 10 46 12 52 0" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round" opacity="0.48"/>
<circle cx="57" cy="39" r="8" fill="{secondary}"/><circle cx="87" cy="39" r="8" fill="{secondary}"/>
<circle cx="72" cy="36" r="10" fill="{secondary}"/>
<ellipse cx="72" cy="52" rx="19" ry="11" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>"""
    if category_key == "Health & Personal Care":
        return f"""<path d="M36 64 88 36l15 28-52 28Z" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M51 56 66 84M70 46l15 28" stroke="{accent}" stroke-width="4" opacity="0.45"/>
<rect x="94" y="25" width="30" height="38" rx="8" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>
<path d="M109 35v18M100 44h18" stroke="{secondary}" stroke-width="5" stroke-linecap="round"/>"""
    if category_key == "Prepared Foods":
        return f"""<rect x="34" y="48" width="76" height="30" rx="15" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M47 63h50" stroke="{secondary}" stroke-width="9" stroke-linecap="round"/>
<path d="M48 40h52" stroke="{accent}" stroke-width="5" stroke-linecap="round" opacity="0.45"/>
<path d="M101 31c12 5 19 15 19 29 0 14-8 25-20 30" fill="none" stroke="{secondary}" stroke-width="5" stroke-linecap="round"/>"""
    if category_key == "Automotive":
        return f"""<path d="M33 66c5-21 17-31 37-31h23c17 0 30 11 35 31" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<circle cx="55" cy="70" r="13" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>
<circle cx="108" cy="70" r="13" fill="#ffffff" stroke="{secondary}" stroke-width="5"/>
<path d="M56 35 66 20h28l12 15" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>"""
    if category_key == "Electronics & Appliances":
        return f"""<rect x="32" y="28" width="82" height="50" rx="9" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M61 82h25l7 12H54Z" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M46 45h54M46 60h30" stroke="{secondary}" stroke-width="5" stroke-linecap="round" opacity="0.62"/>"""
    if category_key == "Home & Furniture":
        return f"""<path d="M35 58c0-15 13-24 29-24h18c17 0 29 9 29 24v24H35Z" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M29 82h88M48 82v13M99 82v13" stroke="{secondary}" stroke-width="5" stroke-linecap="round"/>
<path d="M51 56h44" stroke="{accent}" stroke-width="5" opacity="0.38"/>"""
    return f"""<rect x="42" y="31" width="60" height="50" rx="10" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M42 50h60M62 31v50M84 31v50" stroke="{secondary}" stroke-width="4" opacity="0.55"/>"""


def generated_product_thumbnail(title: str, category_key: str, language: str) -> str:
    label = thumbnail_label(title, category_key)
    safe_label = html_module.escape(label)
    colors = {
        "Warehouse Visit": ("#eef6ff", "#0f5bd7"),
        "Automotive": ("#eef2f5", "#344054"),
        "Household Essentials": ("#eef6ff", "#0f5bd7"),
        "Grocery": ("#f0f8ec", "#267a39"),
        "Electronics & Appliances": ("#eef3ff", "#1d5ecb"),
        "Health & Personal Care": ("#fff3f0", "#b64b3c"),
        "Home & Furniture": ("#f2f5f7", "#2d65b3"),
    }
    bg, accent = colors.get(category_key, ("#eef3ff", "#1d5ecb"))
    illustration = thumbnail_illustration(category_key, accent)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="160" height="128" viewBox="0 0 160 128">
<rect width="160" height="128" rx="18" fill="{bg}"/>
<circle cx="127" cy="28" r="25" fill="#ffffff" opacity="0.58"/>
<circle cx="33" cy="98" r="24" fill="#ffffff" opacity="0.46"/>
{illustration}
<text x="80" y="116" text-anchor="middle" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="{accent}">{safe_label}</text>
</svg>"""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    style = "warehouse-illustration" if category_key == "Warehouse Visit" else "category-illustration"
    return f"data:image/svg+xml;name={style};base64,{encoded}"


def thumbnail_illustration(category_key: str, accent: str) -> str:
    if category_key == "Warehouse Visit":
        return f"""<path d="M28 75 H132" stroke="{accent}" stroke-width="6" stroke-linecap="round" opacity="0.18"/>
<path d="M38 37 H122 L132 76 H28 Z" fill="#ffffff" stroke="{accent}" stroke-width="4"/>
<path d="M47 47 H113 M42 60 H118 M36 73 H124" stroke="{accent}" stroke-width="4" stroke-linecap="round" opacity="0.82"/>
<path d="M55 37 V76 M80 37 V76 M105 37 V76" stroke="{accent}" stroke-width="3" opacity="0.28"/>
<path d="M52 84 H96 L91 98 H57 Z" fill="#ffffff" stroke="{accent}" stroke-width="4" stroke-linejoin="round"/>
<path d="M49 80 H57" stroke="{accent}" stroke-width="4" stroke-linecap="round"/>
<circle cx="61" cy="102" r="5" fill="{accent}"/><circle cx="88" cy="102" r="5" fill="{accent}"/>"""
    if category_key == "Automotive":
        return f"""<path d="M38 75 C43 58,51 50,66 50 H96 C111 50,119 58,124 75" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M56 50 L66 34 H94 L104 50" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<circle cx="59" cy="80" r="12" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<circle cx="105" cy="80" r="12" fill="#ffffff" stroke="{accent}" stroke-width="5"/>"""
    if category_key == "Grocery":
        return f"""<path d="M46 42 H116 L108 88 H54 Z" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M58 42 C60 30,71 28,80 38 C89 28,100 30,102 42" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round"/>
<path d="M61 56 H101 M58 70 H104" stroke="{accent}" stroke-width="5" stroke-linecap="round" opacity="0.72"/>"""
    if category_key == "Household Essentials":
        return f"""<rect x="52" y="32" width="56" height="70" rx="10" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M63 47 H97 M63 62 H97 M63 77 H88" stroke="{accent}" stroke-width="5" stroke-linecap="round"/>
<path d="M64 26 H96" stroke="{accent}" stroke-width="6" stroke-linecap="round"/>"""
    if category_key == "Electronics & Appliances":
        return f"""<rect x="38" y="34" width="84" height="54" rx="8" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M68 91 H92 L98 102 H62 Z" fill="#ffffff" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>
<path d="M52 50 H108 M52 64 H82" stroke="{accent}" stroke-width="5" stroke-linecap="round" opacity="0.72"/>"""
    if category_key == "Health & Personal Care":
        return f"""<rect x="56" y="30" width="48" height="72" rx="12" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M68 60 H92 M80 48 V72" stroke="{accent}" stroke-width="6" stroke-linecap="round"/>
<path d="M66 30 V22 H94 V30" fill="none" stroke="{accent}" stroke-width="5" stroke-linejoin="round"/>"""
    if category_key == "Home & Furniture":
        return f"""<path d="M44 65 C44 52,54 45,68 45 H92 C106 45,116 52,116 65 V88 H44 Z" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M38 88 H122 M52 88 V101 M108 88 V101" stroke="{accent}" stroke-width="5" stroke-linecap="round"/>"""
    return f"""<rect x="48" y="36" width="64" height="58" rx="10" fill="#ffffff" stroke="{accent}" stroke-width="5"/>
<path d="M48 56 H112 M66 36 V94 M94 36 V94" stroke="{accent}" stroke-width="4" opacity="0.72"/>"""


def thumbnail_label(title: str, category_key: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", title or "")
    if words:
        return " ".join(words[:2]).upper()[:18]
    return category_key.split("&", 1)[0].strip().upper()[:18] or "ITEM"


def read_csv(path: str, default_currency: str = "AUD", language: str = "zh", image_lookup: dict | None = None) -> list[dict]:
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    if rows and looks_like_headerless_bank_statement(rows[0]):
        return read_headerless_bank_statement(path, rows, default_currency, language, image_lookup)

    records = []
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for index, row in enumerate(reader, start=2):
            normalized = normalize_row(row)
            amount, currency = parse_money(pick(normalized, "amount"), default_currency)
            tax, tax_currency = parse_money(pick(normalized, "tax"), currency)
            member_savings, savings_currency = parse_money(pick(normalized, "member_savings"), currency)
            title = pick(normalized, "title")
            if is_reward_redemption_title(title):
                member_savings = None
            category_key = infer_category(title)
            item_number = pick(normalized, "item_number")
            image_info = normalize_product_image(pick(normalized, "image"), path, title, category_key, language, item_number, image_lookup)
            reward_eligible = pick(normalized, "executive_reward_eligible")
            is_savings_line = is_non_item_savings_line(
                pick(normalized, "item_is_savings_line"),
                title,
                amount,
                category_key,
            )
            record = {
                "source_file": os.path.abspath(path),
                "source_line": index,
                "order_date": canonical_date(pick(normalized, "order_date")),
                "order_id": pick(normalized, "order_id"),
                "item_number": item_number,
                "title": title,
                "quantity": parse_quantity(pick(normalized, "quantity")),
                "amount": format_money(amount, currency) if amount is not None else "",
                "amount_value": amount,
                "currency": currency,
                "tax": format_money(tax, tax_currency) if tax is not None else "",
                "tax_value": tax,
                "member_savings": format_money(member_savings, savings_currency) if member_savings is not None else "",
                "member_savings_value": member_savings,
                "member_savings_currency": savings_currency,
                "warehouse": pick(normalized, "warehouse"),
                "channel": pick(normalized, "channel"),
                "status": pick(normalized, "status"),
                "receipt_path": pick(normalized, "receipt_path"),
                "executive_reward_eligible": reward_eligible,
                "is_savings_line": is_savings_line,
                "category_key": category_key,
                "category": category_key,
                **image_info,
            }
            records.append(record)
    return records


def looks_like_headerless_bank_statement(row: list[str]) -> bool:
    if len(row) < 3:
        return False
    if not re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", (row[0] or "").strip()):
        return False
    amount, _ = parse_money(row[1])
    return amount is not None and bool((row[2] or "").strip())


def read_headerless_bank_statement(
    path: str,
    rows: list[list[str]],
    default_currency: str,
    language: str,
    image_lookup: dict | None = None,
) -> list[dict]:
    records = []
    for index, row in enumerate(rows, start=1):
        if len(row) < 3:
            continue
        description = (row[2] or "").strip()
        if not is_costco_bank_description(description):
            continue
        raw_amount, currency = parse_money(row[1], default_currency)
        if raw_amount is None:
            continue
        is_return = raw_amount > 0 or description.strip().lower().startswith("return ")
        amount = -abs(raw_amount) if is_return else abs(raw_amount)
        value_date = extract_value_date(description)
        order_date = canonical_date(value_date or row[0])
        title = clean_bank_description(description)
        warehouse = extract_warehouse(description)
        category_key = "Warehouse Visit"
        image_info = normalize_product_image("", path, title, category_key, language, "", image_lookup)
        record = {
            "source_file": os.path.abspath(path),
            "source_line": index,
            "source_type": "bank_statement",
            "order_date": order_date,
            "order_id": f"bank-{order_date or canonical_date(row[0])}-{index}",
            "item_number": "",
            "title": title,
            "quantity": 1,
            "amount": format_money(amount, currency),
            "amount_value": amount,
            "currency": currency,
            "tax": "",
            "tax_value": None,
            "member_savings": "",
            "member_savings_value": None,
            "member_savings_currency": currency,
            "warehouse": warehouse,
            "channel": "Card" if " card " in f" {description.lower()} " else "Bank",
            "status": "Return" if is_return else "Completed",
            "receipt_path": "",
            "executive_reward_eligible": "no",
            "is_savings_line": False,
            "category_key": category_key,
            "category": category_key,
            **image_info,
        }
        records.append(record)
    return records


def is_costco_bank_description(description: str) -> bool:
    lower = (description or "").lower()
    return "costco" in lower and "wholesale" in lower


def extract_value_date(description: str) -> str:
    match = re.search(r"Value Date:\s*(\d{1,2}/\d{1,2}/\d{4})", description, re.IGNORECASE)
    return match.group(1) if match else ""


def extract_warehouse(description: str) -> str:
    match = re.search(r"COSTCO\s+WHOLESALE\s+PTY\s+([A-Z][A-Z\s]+?)\s+AU\b", description, re.IGNORECASE)
    if not match:
        return ""
    words = [word.capitalize() for word in match.group(1).split()]
    return " ".join(words)


def clean_bank_description(description: str) -> str:
    text = re.sub(r"^Return\s+", "", description or "", flags=re.IGNORECASE).strip()
    text = re.sub(r"\s+Card\s+xx\d+.*$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+Value Date:\s*\d{1,2}/\d{1,2}/\d{4}.*$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+AU$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()
    return text.title() if text else "Costco Warehouse Purchase"


def display_record(record: dict, language: str = "zh") -> dict:
    clean = dict(record)
    for key in ["amount_value", "tax_value", "member_savings_value"]:
        clean.pop(key, None)
    category_key = clean.get("category_key") or clean.get("category") or "General Purchases"
    clean["category_key"] = category_key
    clean["category"] = localized_category(category_key, language)
    return clean


def shorten_title(title: str, max_chars: int = 52, language: str = "zh") -> str:
    text = " ".join((title or "").replace("–", "-").replace("—", "-").split())
    if not text:
        return report_labels(language)["untitled"]
    for delimiter in [",", "，", ";", "；", "|"]:
        if delimiter in text:
            text = text.split(delimiter, 1)[0].strip()
            break
    if len(text) > max_chars:
        cut = text[: max_chars + 1]
        text = cut.rsplit(" ", 1)[0] if " " in cut else text[:max_chars]
    text = re.sub(r"\s+(and|or|for|with|of|to|in|the|a|an)$", "", text, flags=re.IGNORECASE)
    return text.strip(" -,:;，；") or report_labels(language)["untitled"]


def display_top_record(record: dict, language: str = "zh") -> dict:
    clean = display_record(record, language)
    clean["display_title"] = shorten_title(clean.get("title", ""), language=language)
    return clean


def build_top_spend_days(records: list[dict], language: str, currency: str) -> list[dict]:
    buckets: dict[str, dict] = {}
    for record in records:
        date = record.get("order_date", "")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            continue
        bucket = buckets.setdefault(date, {
            "total": Decimal("0"),
            "order_ids": set(),
            "missing_order_id_count": 0,
            "item_count": 0,
            "line_count": 0,
            "records": [],
        })
        amount = record.get("amount_value")
        if amount is not None:
            bucket["total"] += amount
        if record.get("order_id"):
            bucket["order_ids"].add(record["order_id"])
        else:
            bucket["missing_order_id_count"] += 1
        bucket["item_count"] += countable_item_quantity(record)
        bucket["line_count"] += 1
        bucket["records"].append(record)

    rows = []
    for date, bucket in buckets.items():
        tx_count = len(bucket["order_ids"]) + bucket["missing_order_id_count"]
        if language == "en":
            subtitle = f"{tx_count} receipts, {bucket['item_count']} items"
        else:
            subtitle = f"{tx_count} 张小票，{bucket['item_count']} 件物品"
        rows.append({
            "is_day_summary": True,
            "date": date,
            "display_title": date,
            "title": date,
            "subtitle": subtitle,
            "amount": format_money(bucket["total"], currency),
            "amount_value": str(bucket["total"]),
            "transaction_count": tx_count,
            "order_count": tx_count,
            "item_count": bucket["item_count"],
            "line_count": bucket["line_count"],
            "representative_images": [],
            "category": "Daily Spend" if language == "en" else "日消费",
            "category_key": "Daily Spend",
        })
    return sorted(rows, key=lambda item: parse_decimal(item["amount_value"], Decimal("0")), reverse=True)[:5]


def repeat_purchase_key(record: dict) -> str:
    item_number = (record.get("item_number") or "").strip()
    if item_number:
        return f"item:{item_number}"
    return f"title:{normalize_lookup_key(record.get('title', ''))}"


def repeat_purchase_visit_key(record: dict) -> str:
    order_id = (record.get("order_id") or "").strip()
    if order_id:
        return order_id
    return f"{record.get('source_file', '')}:{record.get('source_line', '')}"


def is_repeat_purchase_candidate(record: dict) -> bool:
    if record.get("is_savings_line"):
        return False
    category_key = record.get("category_key") or ""
    if category_key in {"Fuel", "Rewards & Credits", "Promotions & Discounts", "Membership & Services", "Warehouse Visit"}:
        return False
    if record.get("amount_value") is not None and record["amount_value"] <= 0:
        return False
    return bool(repeat_purchase_key(record).split(":", 1)[1])


def parse_amount_value(value: str) -> Decimal:
    match = re.search(r"-?\d+(?:\.\d+)?", (value or "").replace(",", ""))
    if not match:
        return Decimal("0")
    return Decimal(match.group(0))


def build_repeat_purchase_top(records: list[dict], language: str, currency: str) -> list[dict]:
    buckets: dict[str, dict] = {}
    for record in records:
        if not is_repeat_purchase_candidate(record):
            continue
        key = repeat_purchase_key(record)
        bucket = buckets.setdefault(key, {
            "title": record.get("title") or report_labels(language)["untitled"],
            "item_number": record.get("item_number", ""),
            "category_key": record.get("category_key") or "General Purchases",
            "visits": set(),
            "line_count": 0,
            "item_count": 0,
            "totals": defaultdict(Decimal),
            "product_image": record.get("product_image", ""),
            "product_image_alt": record.get("product_image_alt", ""),
            "product_image_source": record.get("product_image_source", ""),
        })
        if not bucket["item_number"] and record.get("item_number"):
            bucket["item_number"] = record["item_number"]
        if not bucket.get("product_image") and record.get("product_image"):
            bucket["product_image"] = record.get("product_image", "")
            bucket["product_image_alt"] = record.get("product_image_alt", "")
            bucket["product_image_source"] = record.get("product_image_source", "")
        bucket["visits"].add(repeat_purchase_visit_key(record))
        bucket["line_count"] += 1
        bucket["item_count"] += countable_item_quantity(record)
        amount = record.get("amount_value")
        if amount is not None:
            bucket["totals"][record.get("currency", currency)] += amount

    rows = []
    for bucket in buckets.values():
        purchase_count = len(bucket["visits"])
        if purchase_count <= 1:
            continue
        subtitle = (
            f"{purchase_count} purchases, {bucket['item_count']} items"
            if language == "en"
            else f"{purchase_count} 次复购，{bucket['item_count']} 件物品"
        )
        rows.append({
            "title": bucket["title"],
            "display_title": shorten_title(bucket["title"], max_chars=40, language=language),
            "item_number": bucket["item_number"],
            "purchase_count": purchase_count,
            "line_count": bucket["line_count"],
            "item_count": bucket["item_count"],
            "amount": format_totals(bucket["totals"], language),
            "category_key": bucket["category_key"],
            "category": localized_category(bucket["category_key"], language),
            "subtitle": subtitle,
            "product_image": bucket.get("product_image", ""),
            "product_image_alt": bucket.get("product_image_alt", ""),
            "product_image_source": bucket.get("product_image_source", ""),
        })
    return sorted(
        rows,
        key=lambda item: (
            item["purchase_count"],
            item["item_count"],
            parse_amount_value(item["amount"]),
        ),
        reverse=True,
    )[:5]


def record_has_real_photo(record: dict) -> bool:
    source = (record.get("product_image_source") or "").strip().lower()
    image = (record.get("product_image") or "").strip()
    return bool(image) and source not in {"", "missing", "generated"}


def build_analysis(
    paths: list[str],
    default_currency: str = "AUD",
    report_year: int | None = None,
    membership_cost: str | Decimal = "65",
    language: str = "auto",
    membership_plan: str = "gold-star",
    executive_reward_rate: str | Decimal = "0.02",
    executive_reward_cap: str | Decimal = "1000",
    executive_upgrade_cost: str | Decimal = "65",
    executive_reward_observed: str | Decimal | None = None,
    membership_period_start: str = "",
    membership_period_end: str = "",
    membership_value_mode: str = "combined",
    image_lookup_paths: list[str] | None = None,
    region: str = "au",
) -> dict:
    if report_year is None:
        report_year = datetime.now().year
    language_code = resolve_language(language)
    labels = report_labels(language_code)
    region_info = region_config(region)
    if not str(default_currency or "").strip() or (region_info["code"] != "au" and str(default_currency).strip().upper() == "AUD"):
        default_currency = region_info["currency"]
    membership_cost = region_default(membership_cost, "65", region_info, "membership_cost")
    executive_reward_cap = region_default(executive_reward_cap, "1000", region_info, "executive_reward_cap")
    executive_upgrade_cost = region_default(executive_upgrade_cost, "65", region_info, "executive_upgrade_cost")
    image_lookup = load_image_lookup(image_lookup_paths)
    all_records = []
    for path in paths:
        all_records.extend(read_csv(path, default_currency, language_code, image_lookup))

    order_ids = {record["order_id"] for record in all_records if record.get("order_id")}
    missing_order_id_count = sum(1 for record in all_records if not record.get("order_id"))
    transaction_count = len(order_ids) + missing_order_id_count
    item_count = sum(countable_item_quantity(record) for record in all_records)

    currency_totals: dict[str, Decimal] = defaultdict(Decimal)
    category_totals: dict[str, Decimal] = defaultdict(Decimal)
    warehouse_totals: dict[str, Decimal] = defaultdict(Decimal)
    for record in all_records:
        amount = record.get("amount_value")
        if amount is None:
            continue
        currency_totals[record.get("currency", default_currency)] += amount
        category_totals[record.get("category_key") or record["category"]] += amount
        warehouse = record.get("warehouse") or labels["unrecognized"]
        warehouse_totals[warehouse] += amount

    dates = [record["order_date"] for record in all_records if re.match(r"^\d{4}-\d{2}-\d{2}$", record.get("order_date", ""))]
    top_purchases = sorted(
        [record for record in all_records if record.get("amount_value") is not None],
        key=lambda record: abs(record["amount_value"]),
        reverse=True,
    )[:5]
    top_spend_days = build_top_spend_days(all_records, language_code, guess_single_currency(currency_totals) or default_currency)
    repeat_purchase_top = build_repeat_purchase_top(all_records, language_code, guess_single_currency(currency_totals) or default_currency)
    top_categories = sorted(category_totals.items(), key=lambda item: abs(item[1]), reverse=True)[:8]
    top_warehouses = sorted(warehouse_totals.items(), key=lambda item: abs(item[1]), reverse=True)[:8]

    analysis = {
        "title": "Costco Purchase Organizer",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "language": language_code,
        "region": localized_region(region_info, language_code),
        "labels": labels,
        "sources": [os.path.abspath(path) for path in paths],
        "summary": {
            "overview": build_overview(transaction_count, item_count, currency_totals, language_code),
            "order_count": transaction_count,
            "transaction_count": transaction_count,
            "item_count": item_count,
            "date_range": format_date_range(dates, language_code),
            "total_spend": format_totals(currency_totals, language_code),
            "notes": build_notes(all_records, language_code),
            "long_term": build_long_term(language_code),
        },
        "orders": [display_record(record, language_code) for record in all_records],
        "top_purchases": [display_top_record(record, language_code) for record in top_purchases],
        "top_spend_days": top_spend_days,
        "repeat_purchase_top": repeat_purchase_top,
        "monthly_totals": build_monthly_totals(all_records, language_code),
        "category_totals": [
            {
                "category_key": category,
                "category": localized_category(category, language_code),
                "amount": format_money(total, guess_single_currency(currency_totals) or default_currency),
                **generated_category_image_info(category, localized_category(category, language_code), language_code),
            }
            for category, total in top_categories
        ],
        "warehouse_totals": [
            {
                "warehouse": warehouse,
                "amount": format_money(total, guess_single_currency(currency_totals) or default_currency),
            }
            for warehouse, total in top_warehouses
        ],
        "membership_value": build_membership_value(
            all_records,
            report_year,
            membership_cost,
            default_currency,
            language_code,
            membership_plan,
            executive_reward_rate,
            executive_reward_cap,
            executive_upgrade_cost,
            executive_reward_observed,
            membership_period_start,
            membership_period_end,
            membership_value_mode,
            region_info,
        ),
    }
    analysis["image_prompt"] = build_image_prompt(analysis)
    return analysis


def build_membership_value(
    records: list[dict],
    report_year: int,
    membership_cost: str | Decimal,
    default_currency: str,
    language: str,
    membership_plan: str,
    executive_reward_rate: str | Decimal,
    executive_reward_cap: str | Decimal,
    executive_upgrade_cost: str | Decimal,
    executive_reward_observed: str | Decimal | None,
    membership_period_start: str,
    membership_period_end: str,
    membership_value_mode: str = "combined",
    region_info: dict | None = None,
) -> dict:
    membership_amount, currency = parse_money(str(membership_cost), default_currency)
    membership_amount = membership_amount if membership_amount is not None else Decimal("65")
    rate = parse_decimal(executive_reward_rate, Decimal("0.02"))
    reward_cap = parse_decimal(executive_reward_cap, Decimal("1000"))
    upgrade_cost = parse_decimal(executive_upgrade_cost, Decimal("65"))
    plan = normalize_membership_plan(membership_plan)
    mode = normalize_membership_value_mode(membership_value_mode)
    labels = report_labels(language)

    period_records, period_label = membership_period_records(
        records,
        report_year,
        membership_period_start,
        membership_period_end,
        language,
    )
    membership_records = [
        record for record in period_records
        if is_membership_record(record) and record.get("amount_value") is not None and record["amount_value"] != 0
    ]
    if membership_records:
        membership_amount = sum((abs(record["amount_value"]) for record in membership_records), Decimal("0"))

    member_savings_total = Decimal("0")
    transactions_with_savings = 0
    for record in period_records:
        savings = record.get("member_savings_value")
        if savings is None:
            continue
        member_savings_total += abs(savings)
        if savings != 0:
            transactions_with_savings += 1

    qualified_spend = Decimal("0")
    for record in period_records:
        amount = record.get("amount_value")
        if amount is None or amount <= 0:
            continue
        if is_executive_reward_eligible(record):
            qualified_spend += amount

    executive_reward = min((qualified_spend * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), reward_cap)
    executive_reward_source = "estimated"
    observed_reward = parse_optional_decimal(executive_reward_observed)
    if plan == "executive" and observed_reward is not None:
        executive_reward = min(observed_reward.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), reward_cap)
        executive_reward_source = "official_rewards_page"
    if plan != "executive":
        executive_reward = Decimal("0")
        executive_reward_source = "not_applicable"

    recognized_value = member_savings_total + executive_reward
    comparison_amount = membership_amount
    comparison_label = labels["membership_cost"]
    net = recognized_value - comparison_amount
    upgrade_net = executive_reward - upgrade_cost if plan == "executive" else None
    basis = "member_savings_and_executive_reward"
    basis_display = localized_membership_basis(language, executive_reward_source)
    title = labels["membership_value"]
    visual_target = "membership"
    if mode == "executive-upgrade-rewards" and plan == "executive":
        recognized_value = executive_reward
        comparison_amount = upgrade_cost
        comparison_label = labels["executive_upgrade"]
        net = recognized_value - comparison_amount
        upgrade_net = net
        basis = "executive_upgrade_rewards_only"
        basis_display = localized_rewards_only_basis(language, executive_reward_source)
        title = "Costco Rewards 价值判断" if language != "en" else "Costco Rewards Value"
        visual_target = "executive_upgrade"

    if recognized_value <= 0:
        status = "insufficient_savings_evidence"
    elif net >= 0:
        status = "recovered"
    else:
        status = "not_yet_recovered"

    return {
        "year": period_label,
        "report_year": report_year,
        "membership_period_start": membership_period_start,
        "membership_period_end": membership_period_end,
        "basis": basis,
        "basis_display": basis_display,
        "title": title,
        "membership_plan": plan,
        "membership_plan_display": localized_membership_plan(plan, language),
        "membership_cost": format_money(membership_amount, currency),
        "comparison_label": comparison_label,
        "comparison_cost": format_money(comparison_amount, currency),
        "member_savings_identified": format_money(member_savings_total, currency),
        "transactions_with_member_savings": transactions_with_savings,
        "executive_reward_rate": f"{(rate * Decimal('100')).quantize(Decimal('0.01'))}%",
        "executive_reward_cap": format_money(reward_cap, currency),
        "executive_reward_estimate": format_money(executive_reward, currency),
        "executive_reward_source": executive_reward_source,
        "executive_upgrade_cost": format_money(upgrade_cost, currency),
        "executive_upgrade_net_value": format_money(upgrade_net, currency) if upgrade_net is not None else "",
        "qualified_executive_spend": format_money(qualified_spend, currency),
        "recognized_value": format_money(recognized_value, currency),
        "net_value": format_money(net, currency),
        "status": status,
        "visual": membership_visual(status, language, visual_target),
        "display_metrics": membership_display_metrics(
            language,
            period_label,
            plan,
            member_savings_total,
            executive_reward,
            recognized_value,
            membership_amount,
            comparison_amount,
            net,
            currency,
            mode if plan == "executive" else "combined",
        ),
        "verdict": localized_rewards_only_verdict(
            language,
            status,
            period_label,
            executive_reward,
            comparison_amount,
            net,
            currency,
            executive_reward_source,
        ) if mode == "executive-upgrade-rewards" and plan == "executive" else localized_membership_verdict(
            language,
            status,
            period_label,
            member_savings_total,
            executive_reward,
            recognized_value,
            membership_amount,
            net,
            upgrade_net,
            currency,
            plan,
            executive_reward_source,
        ),
        "pricing_source_note": localized_pricing_source(language, region_info),
    }


def parse_decimal(value: str | Decimal, fallback: Decimal) -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return fallback


def parse_optional_decimal(value: str | Decimal | None) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def normalize_membership_plan(value: str) -> str:
    raw = (value or "gold-star").strip().lower().replace("_", "-")
    if raw in {"executive", "gold-star-executive", "business-executive"}:
        return "executive"
    if raw in {"business", "business-standard"}:
        return "business"
    return "gold-star"


def normalize_membership_value_mode(value: str) -> str:
    raw = (value or "combined").strip().lower().replace("_", "-")
    if raw in {"executive-upgrade-rewards", "rewards-only", "executive-rewards-only", "upgrade-rewards"}:
        return "executive-upgrade-rewards"
    return "combined"


def membership_period_records(
    records: list[dict],
    report_year: int,
    period_start: str,
    period_end: str,
    language: str,
) -> tuple[list[dict], str]:
    start = canonical_date(period_start)
    end = canonical_date(period_end)
    has_period = bool(re.match(r"^\d{4}-\d{2}-\d{2}$", start or "") or re.match(r"^\d{4}-\d{2}-\d{2}$", end or ""))
    if not has_period:
        return [record for record in records if record_year(record.get("order_date")) == report_year], str(report_year)

    filtered = []
    for record in records:
        order_date = record.get("order_date", "")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", order_date):
            continue
        if start and re.match(r"^\d{4}-\d{2}-\d{2}$", start) and order_date < start:
            continue
        if end and re.match(r"^\d{4}-\d{2}-\d{2}$", end) and order_date > end:
            continue
        filtered.append(record)

    connector = " to " if language == "en" else " 至 "
    if start and end:
        label = f"{start}{connector}{end}"
    elif start:
        label = f"{start}{connector}{'present' if language == 'en' else '现在'}"
    else:
        label = f"{'through' if language == 'en' else '截至'} {end}"
    return filtered, label


def is_membership_record(record: dict) -> bool:
    title = (record.get("title") or "").lower()
    return "membership" in title or "executive upgrade" in title


def is_reward_redemption_title(title: str) -> bool:
    lower = (title or "").lower()
    return "redeem rewards" in lower or "reward redemption" in lower


def looks_like_discount_title(title: str) -> bool:
    lower = (title or "").strip().lower()
    return (
        lower.startswith("tpd")
        or lower.startswith("instant savings")
        or lower.startswith("coupon savings")
        or lower.startswith("member savings")
    )


def is_non_item_savings_line(source_flag: str, title: str, amount: Decimal | None, category_key: str) -> bool:
    if parse_bool(source_flag):
        return True
    if is_reward_redemption_title(title):
        return True
    if amount is not None and amount < 0:
        if looks_like_discount_title(title):
            return True
        if category_key in {"Promotions & Discounts", "Rewards & Credits"}:
            return True
    return False


def countable_item_quantity(record: dict) -> int:
    if record.get("is_savings_line"):
        return 0
    if record.get("category_key") == "Fuel":
        return 1
    return record.get("quantity", 1)


def is_executive_reward_eligible(record: dict) -> bool:
    raw = record.get("executive_reward_eligible", "")
    if truthy(raw):
        return True
    if falsey(raw):
        return False
    title = (record.get("title") or "").lower()
    category = record.get("category_key", "")
    if is_membership_record(record) or "fuel" in title or "petrol" in title or category == "Membership & Services":
        return False
    return True


def membership_visual(status: str, language: str = "zh", target: str = "membership") -> dict:
    recovered_label = "Membership recovered" if language == "en" else "已值回会员费"
    not_recovered_label = "Not recovered" if language == "en" else "未值回会员费"
    if target == "executive_upgrade":
        recovered_label = "Upgrade recovered" if language == "en" else "已值回黑卡差价"
        not_recovered_label = "Upgrade not recovered" if language == "en" else "未值回黑卡差价"
    if status == "recovered":
        return {
            "tone": "green",
            "emoji": "👍",
            "label": recovered_label,
        }
    return {
        "tone": "red",
        "emoji": "😭",
        "label": not_recovered_label,
    }


def membership_display_metrics(
    language: str,
    period_label: str,
    plan: str,
    member_savings: Decimal,
    executive_reward: Decimal,
    recognized_value: Decimal,
    membership_amount: Decimal,
    comparison_amount: Decimal,
    net: Decimal,
    currency: str,
    mode: str,
) -> list[dict]:
    labels = report_labels(language)
    if mode == "executive-upgrade-rewards":
        return [
            {"key": "year", "label": labels["year"], "value": period_label},
            {"key": "membership_plan", "label": labels["membership_plan"], "value": localized_membership_plan(plan, language)},
            {"key": "executive_reward", "label": labels["executive_reward"], "value": format_money(executive_reward, currency)},
            {"key": "executive_upgrade", "label": labels["executive_upgrade"], "value": format_money(comparison_amount, currency)},
            {"key": "net_value", "label": labels["net_value"], "value": format_money(net, currency)},
        ]
    return [
        {"key": "year", "label": labels["year"], "value": period_label},
        {"key": "membership_plan", "label": labels["membership_plan"], "value": localized_membership_plan(plan, language)},
        {"key": "membership_cost", "label": labels["membership_cost"], "value": format_money(membership_amount, currency)},
        {"key": "member_savings", "label": labels["member_savings"], "value": format_money(member_savings, currency)},
        {"key": "executive_reward", "label": labels["executive_reward"], "value": format_money(executive_reward, currency)},
        {"key": "net_value", "label": labels["net_value"], "value": format_money(net, currency)},
    ]


def localized_membership_plan(plan: str, language: str) -> str:
    if language == "en":
        return {
            "gold-star": "Gold Star",
            "business": "Business",
            "executive": "Executive",
        }.get(plan, "Gold Star")
    return {
        "gold-star": "Gold Star",
        "business": "Business",
        "executive": "Executive",
    }.get(plan, "Gold Star")


def localized_membership_basis(language: str, executive_reward_source: str = "estimated") -> str:
    if executive_reward_source == "official_rewards_page":
        if language == "en":
            return "Member-savings fields plus Executive 2% reward shown on Costco My Rewards"
        return "会员优惠字段；Executive 2% reward 使用 Costco My Rewards 官网显示值"
    if language == "en":
        return "Member-savings fields plus Executive 2% reward estimate when applicable"
    return "会员优惠字段；Executive 会员额外估算 2% reward"


def localized_rewards_only_basis(language: str, executive_reward_source: str = "estimated") -> str:
    if executive_reward_source == "official_rewards_page":
        if language == "en":
            return "Only the Executive 2% reward shown on Costco My Rewards is compared against the Executive upgrade difference"
        return "只用 Costco My Rewards 官网显示的 Executive 2% reward，对比 Executive 与普通会员差价"
    if language == "en":
        return "Only the Executive 2% reward estimate is compared against the Executive upgrade difference"
    return "只用 Executive 2% reward 估算值，对比 Executive 与普通会员差价"


def localized_rewards_only_verdict(
    language: str,
    status: str,
    period_label: str,
    executive_reward: Decimal,
    upgrade_cost: Decimal,
    net: Decimal,
    currency: str,
    executive_reward_source: str = "estimated",
) -> str:
    reward_text_en = (
        "Costco My Rewards shows"
        if executive_reward_source == "official_rewards_page"
        else "Estimated Executive Rewards are"
    )
    reward_text_zh = (
        "Costco My Rewards 官网显示"
        if executive_reward_source == "official_rewards_page"
        else "Executive Rewards 估算"
    )
    if language == "en":
        prefix = (
            f"{period_label}: {reward_text_en} {format_money(executive_reward, currency)}. "
            f"Compared only against the Executive upgrade difference of {format_money(upgrade_cost, currency)}"
        )
        if status == "insufficient_savings_evidence":
            return f"{prefix}; there is not enough Rewards evidence to judge upgrade payback."
        if net >= 0:
            return f"{prefix}; the upgrade difference is covered, with net value of {format_money(net, currency)}."
        return f"{prefix}; it is short of the Executive upgrade difference by {format_money(abs(net), currency)}."
    prefix = (
        f"{period_label}：{reward_text_zh} Rewards {format_money(executive_reward, currency)}，"
        f"只对比 Executive 与普通会员差价 {format_money(upgrade_cost, currency)}"
    )
    if status == "insufficient_savings_evidence":
        return f"{prefix}；当前缺少 Rewards 证据，不能判断黑卡差价是否值回。"
    if net >= 0:
        return f"{prefix}；已值回黑卡差价，净值约 {format_money(net, currency)}。"
    return f"{prefix}；还差 {format_money(abs(net), currency)}，暂未值回黑卡差价。"


def localized_membership_verdict(
    language: str,
    status: str,
    period_label: str,
    member_savings: Decimal,
    executive_reward: Decimal,
    recognized_value: Decimal,
    membership_amount: Decimal,
    net: Decimal,
    upgrade_net: Decimal | None,
    currency: str,
    plan: str,
    executive_reward_source: str = "estimated",
) -> str:
    reward_text_en = (
        "Executive 2% reward shown on Costco My Rewards is"
        if executive_reward_source == "official_rewards_page"
        else "Executive 2% reward estimate is"
    )
    reward_text_zh = (
        "Executive 2% reward 官网显示"
        if executive_reward_source == "official_rewards_page"
        else "Executive 2% reward 估算"
    )
    if language == "en":
        prefix = (
            f"{period_label} recognized member savings total {format_money(member_savings, currency)}. "
            f"{reward_text_en} {format_money(executive_reward, currency)}. "
            f"Recognized value totals {format_money(recognized_value, currency)} against membership cost {format_money(membership_amount, currency)}"
        )
        if status == "insufficient_savings_evidence":
            return f"{prefix}; there is not enough savings evidence to judge payback."
        if net >= 0:
            return f"{prefix}; it covers the membership cost, with net value of {format_money(net, currency)}."
        return f"{prefix}; it is short of the membership cost by {format_money(abs(net), currency)}."

    prefix = (
        f"{period_label} 已识别会员优惠 {format_money(member_savings, currency)}；"
        f"{reward_text_zh} {format_money(executive_reward, currency)}；"
        f"已识别价值合计 {format_money(recognized_value, currency)}，会员费 {format_money(membership_amount, currency)}"
    )
    upgrade_text = ""
    if plan == "executive" and upgrade_net is not None:
        if upgrade_net >= 0:
            upgrade_text = f"；Executive 升级净值 {format_money(upgrade_net, currency)}"
        else:
            upgrade_text = f"；Executive 升级还差 {format_money(abs(upgrade_net), currency)}"
    if status == "insufficient_savings_evidence":
        return f"{prefix}{upgrade_text}；当前缺少可量化会员优惠证据，不能判断是否回本。"
    if net >= 0:
        return f"{prefix}{upgrade_text}；已覆盖会员费，净值约 {format_money(net, currency)}。"
    return f"{prefix}{upgrade_text}；距离会员费还差 {format_money(abs(net), currency)}。"


def localized_pricing_source(language: str, region_info: dict | None = None) -> str:
    region_info = region_info or region_config("au")
    country = region_info["country"] if language == "en" else region_info["country_zh"]
    currency = region_info["currency"]
    membership = region_info.get("membership_cost") or "manual"
    upgrade = region_info.get("executive_upgrade_cost") or "manual"
    cap = region_info.get("executive_reward_cap") or "manual"
    if language == "en":
        return f"Defaults use Costco {country} region settings: standard membership {currency} {membership}, Executive upgrade {currency} {upgrade}, and 2% reward cap {currency} {cap}; override CLI values when your plan differs."
    return f"默认按 Costco {country} 区域设置计算：普通会员 {currency} {membership}、Executive 升级 {currency} {upgrade}、2% reward 上限 {currency} {cap}；实际方案不同时请用参数覆盖。"


def build_monthly_totals(records: list[dict], language: str = "zh") -> list[dict]:
    buckets: dict[str, dict] = {}
    for record in records:
        month = record_month(record.get("order_date", ""), language)
        bucket = buckets.setdefault(month, {
            "totals": defaultdict(Decimal),
            "order_ids": set(),
            "missing_order_id_count": 0,
            "item_count": 0,
        })
        amount = record.get("amount_value")
        if amount is not None:
            bucket["totals"][record.get("currency", "AUD")] += amount
        if record.get("order_id"):
            bucket["order_ids"].add(record["order_id"])
        else:
            bucket["missing_order_id_count"] += 1
        bucket["item_count"] += countable_item_quantity(record)

    rows = []
    for month in sorted(buckets.keys(), key=month_sort_key, reverse=True):
        bucket = buckets[month]
        rows.append({
            "month": month,
            "amount": format_totals(bucket["totals"], language),
            "order_count": len(bucket["order_ids"]) + bucket["missing_order_id_count"],
            "transaction_count": len(bucket["order_ids"]) + bucket["missing_order_id_count"],
            "item_count": bucket["item_count"],
        })
    return rows


def guess_single_currency(currency_totals: dict[str, Decimal]) -> str:
    if len(currency_totals) == 1:
        return next(iter(currency_totals.keys()))
    return "MIXED"


def format_totals(currency_totals: dict[str, Decimal], language: str = "zh") -> str:
    if not currency_totals:
        return report_labels(language)["unrecognized"]
    return " + ".join(format_money(total, currency) for currency, total in sorted(currency_totals.items()))


def build_overview(transaction_count: int, item_count: int, totals: dict[str, Decimal], language: str = "zh") -> str:
    total_text = format_totals(totals, language)
    if language == "en":
        return f"Organized {transaction_count} transactions and {item_count} items, with total spend of {total_text}."
    return f"已整理 {transaction_count} 笔交易、{item_count} 件物品，总花费 {total_text}。"


def build_notes(records: list[dict], language: str = "zh") -> list[str]:
    if not records:
        if language == "en":
            return ["No purchase records to organize yet; export or provide a Costco purchase CSV first."]
        return ["没有可整理的购买记录；先导出或提供 Costco 购买 CSV。"]
    if language == "en":
        notes = ["Read-only organization; original CSV/PDF receipts or order-detail pages remain the traceable source."]
        if any((record.get("status") or "").lower() in {"cancelled", "refunded"} for record in records):
            notes.append("Cancelled or refunded transactions are handled according to visible list amounts.")
        if not any(record.get("member_savings_value") for record in records):
            notes.append("No member-savings field was recognized; the membership payback view is evidence-limited.")
        notes.append("This report does not estimate external-retailer price differences unless they are present in your CSV.")
        return notes
    notes = ["购买列表只读整理，原始 CSV/PDF receipt 或订单详情页仍是追溯依据。"]
    if any((record.get("status") or "").lower() in {"cancelled", "refunded"} for record in records):
        notes.append("取消或退款交易按列表可见金额处理。")
    if not any(record.get("member_savings_value") for record in records):
        notes.append("未识别到会员优惠字段，会员是否回本只能标记为证据不足。")
    notes.append("本报告不估算和外部超市的价差，除非你的 CSV 已经提供这类字段。")
    return notes


def build_long_term(language: str = "zh") -> list[str]:
    if language == "en":
        return [
            "Keep original CSV/PDF receipts; the report is for reading, originals are for traceability.",
            "For tax, reimbursement, warranty, or returns, keep receipts or order-detail screenshots, not only product titles.",
            "Costco login, MFA, payment, returns, cancellations, membership renewal, and account changes must stay manual.",
        ]
    return [
        "固定保存原始 CSV/PDF receipt，不要只保留整理后的报告；报告用于阅读，原始文件用于追溯。",
        "税务、报销、保修、退货用途要保留 receipt 或订单详情页截图，不能只靠商品标题。",
        "Costco 登录、MFA、付款、退货、取消、会员续费和账户设置必须由用户自己完成。",
    ]


def build_image_prompt(analysis: dict) -> str:
    summary = analysis.get("summary", {})
    member = analysis.get("membership_value", {})
    labels = analysis.get("labels") or report_labels(analysis.get("language"))
    language = analysis.get("language", "zh")
    visual = member.get("visual") or membership_visual(member.get("status", ""), language)
    top = (analysis.get("top_spend_days") or analysis.get("top_purchases") or [])[:3]
    repeats = analysis.get("repeat_purchase_top", [])[:3]
    monthly = analysis.get("monthly_totals", [])[:6]
    categories = analysis.get("category_totals", [])[:4]

    top_lines = "\n".join(
        top_prompt_line(item, labels, language)
        for item in top
    ) or f"- {labels['no_amount_data']}"
    membership_metric_lines = "\n".join(
        f"- {metric.get('label')}: {metric.get('value', '')}"
        for metric in (member.get("display_metrics") or default_membership_prompt_metrics(member, labels))
    )
    category_lines = "\n".join(
        f"- {item.get('category', labels['uncategorized'])}: {item.get('amount', '')}"
        for item in categories
    ) or f"- {labels['no_category_data']}"
    monthly_lines = "\n".join(
        monthly_prompt_line(item, labels, language)
        for item in monthly
    ) or f"- {labels['no_monthly_data']}"
    repeat_lines = "\n".join(
        repeat_prompt_line(item, labels, language)
        for item in repeats
    ) or f"- {labels['no_repeat_purchase_data']}"
    upgrade_line = ""
    if member.get("executive_upgrade_net_value") and member.get("basis") != "executive_upgrade_rewards_only":
        upgrade_line = f"- {labels['upgrade_net_value']}: {member.get('executive_upgrade_net_value')}\n"

    visual_language = "Chinese" if language == "zh" else "English"

    return f"""Use case: infographic-diagram
Asset type: single shareable PNG report image, 3:2 landscape dashboard
Primary request: Create a polished {visual_language} Costco purchase summary infographic with exact text blocks below. The image should feel like a premium household spending dashboard, not a marketing poster.

Critical accuracy rule:
- Keep all numbers and labels exactly as written.
- Do not invent extra totals, discounts, transactions, dates, categories, warehouses, or advice.
- If a text block is too long, use line breaks rather than rewriting the values.
- The {labels['amount_top']} section must show the highest spend dates, not individual product lines.
- The {labels['amount_top']} section must be date-and-text only; do not add product photos, photo strips, generated thumbnails, or calendar thumbnails there.
- Do not show product photos anywhere in the visual report, even when real product image metadata exists.
- Category totals may use generated category illustrations; keep them visually distinct from real item-photo evidence.

Title:
{labels['report_title']}

{labels['core_metrics']}:
- {labels['total_spend']}: {summary.get('total_spend', labels['unrecognized'])}
- {labels['transaction_count']}: {summary.get('transaction_count', 0)}
- {labels['item_count']}: {summary.get('item_count', 0)}
- {labels['date_range']}: {summary.get('date_range', labels['unrecognized'])}

{member.get('title') or labels['membership_value']}:
{membership_metric_lines}
{upgrade_line}- {conclusion_label(language)}: {visual.get('emoji', '😭')} {visual.get('label', '')}

{labels['amount_top']}:
{top_lines}

{labels['repeat_purchase_top']}:
{repeat_lines}

{labels['monthly_ranking']}:
{monthly_lines}

{labels['category_top']}:
{category_lines}

Visual direction:
- Clean dashboard infographic, white and light grey base, restrained blue, green, and neutral accents.
- Use the same 3:2 local web report composition: centered title, four icon metric cards, wide membership value card, bottom four cards for highest spend days, most repurchased products, monthly ranking bars, and category totals with generated category illustrations.
- Membership value card must make the conclusion visually obvious: green with 👍 when recovered, red with 😭 when not recovered or evidence is insufficient.
- No payment card visuals, no fake UI browser chrome, no unsupported price-comparison claims.
- Output should be readable at desktop preview size.
"""


def top_prompt_line(item: dict, labels: dict, language: str) -> str:
    if item.get("is_day_summary"):
        subtitle = item.get("subtitle", "")
        return f"- {item.get('date', labels['unrecognized'])}: {item.get('amount', '')} ({subtitle})"
    return f"- {item.get('display_title') or item.get('title', labels['untitled'])}: {item.get('amount', '')} ({item.get('category', labels['uncategorized'])})"


def repeat_prompt_line(item: dict, labels: dict, language: str) -> str:
    title = item.get("display_title") or item.get("title", labels["untitled"])
    subtitle = item.get("subtitle", "")
    return f"- {title}: {item.get('amount', '')} ({subtitle})"


def default_membership_prompt_metrics(member: dict, labels: dict) -> list[dict]:
    return [
        {"label": labels["year"], "value": member.get("year", "")},
        {"label": labels["membership_plan"], "value": member.get("membership_plan_display") or member.get("membership_plan", "")},
        {"label": labels["membership_cost"], "value": member.get("membership_cost", "")},
        {"label": labels["member_savings"], "value": member.get("member_savings_identified", "")},
        {"label": labels["executive_reward"], "value": member.get("executive_reward_estimate", "")},
        {"label": labels["recognized_value"], "value": member.get("recognized_value", "")},
        {"label": labels["net_value"], "value": member.get("net_value", "")},
    ]


def monthly_prompt_line(item: dict, labels: dict, language: str) -> str:
    if language == "en":
        return f"- {item.get('month', labels['unknown_month'])}: {item.get('amount', '')}, {item.get('transaction_count', item.get('order_count', 0))} transactions, {item.get('item_count', 0)} items"
    return f"- {item.get('month', labels['unknown_month'])}: {item.get('amount', '')}，{item.get('transaction_count', item.get('order_count', 0))} 笔交易，{item.get('item_count', 0)} 件物品"


def conclusion_label(language: str) -> str:
    return "Conclusion" if language == "en" else "结论"


def calculation_label(language: str) -> str:
    return "Calculation" if language == "en" else "计算说明"


def write_json(analysis: dict, path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(analysis, handle, ensure_ascii=False, indent=2)
    return path


def write_text(text: str, path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Organize Costco purchase CSV exports into an interactive report.")
    parser.add_argument("inputs", nargs="+", help="CSV files exported or assembled from Costco receipts/order pages.")
    parser.add_argument("--json", default=os.path.expanduser("~/Desktop/costco-purchase-analysis.json"), help="Output analysis JSON path.")
    parser.add_argument("--html", default=os.path.expanduser("~/Desktop/costco-purchase-report.html"), help="Output local HTML report path. Pass an empty string to skip HTML.")
    parser.add_argument("--png", default=os.path.expanduser("~/Desktop/costco-purchase-report.png"), help="Output exact PNG report path.")
    parser.add_argument("--background", default="", help="Optional AI-generated no-text background PNG for the exact report image.")
    parser.add_argument("--image-prompt", default=os.path.expanduser("~/Desktop/costco-purchase-image-prompt.txt"), help="Output image prompt path.")
    parser.add_argument("--region", default="au", help="Costco region code or name, e.g. au, us, jp, ca, uk, mx, kr, tw, fr, es, is, nz, se, cn.")
    parser.add_argument("--currency", default="", help="Default currency when the CSV value only uses '$'. Defaults from --region.")
    parser.add_argument("--year", type=int, default=datetime.now().year, help="Year to use for membership value analysis.")
    parser.add_argument("--membership-cost", default="", help="Membership cost to compare against identified savings. Defaults from --region when known.")
    parser.add_argument("--membership-plan", default="gold-star", choices=["gold-star", "business", "executive"], help="Membership plan used for value analysis.")
    parser.add_argument("--membership-period-start", default="", help="Membership-year start date, for example 2026-01-01.")
    parser.add_argument("--membership-period-end", default="", help="Membership-year end date, for example 2026-12-31.")
    parser.add_argument("--executive-reward-rate", default="", help="Executive reward rate. Defaults to 2% where Executive is supported.")
    parser.add_argument("--executive-reward-cap", default="", help="Executive reward cap to apply to the estimate. Defaults from --region when known.")
    parser.add_argument("--executive-upgrade-cost", default="", help="Incremental annual upgrade cost from Gold Star/Business to Executive. Defaults from --region when known.")
    parser.add_argument("--executive-reward-observed", default="", help="Official Executive reward amount read from Costco My Rewards, when available.")
    parser.add_argument("--membership-value-mode", default="combined", choices=["combined", "executive-upgrade-rewards"], help="Use combined value or compare Executive Rewards only against the upgrade difference.")
    parser.add_argument("--image-lookup", action="append", default=[], help="CSV/JSON mapping Costco item numbers or titles to real product image URLs/paths.")
    parser.add_argument("--language", default="auto", choices=["auto", "zh", "en"], help="Report label language. Use the user's operating/conversation language when known.")
    args = parser.parse_args(argv)
    apply_region_arg_defaults(args, parser)
    return args


def apply_region_arg_defaults(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    try:
        region_info = region_config(args.region)
    except ValueError as exc:
        parser.error(str(exc))
    args.region = region_info["code"]
    if not args.currency:
        args.currency = region_info["currency"]
    if not args.membership_cost:
        if not region_info.get("membership_cost"):
            parser.error(f"--membership-cost is required for Costco region {args.region}; no verified regional default is bundled.")
        args.membership_cost = region_info["membership_cost"]
    if not args.executive_reward_rate:
        args.executive_reward_rate = "0.02"
    if not args.executive_reward_cap:
        args.executive_reward_cap = region_info.get("executive_reward_cap") or "0"
    if not args.executive_upgrade_cost:
        args.executive_upgrade_cost = region_info.get("executive_upgrade_cost") or "0"


def main(argv: list[str] | None = None) -> int:
    args = parse_args(list(sys.argv[1:] if argv is None else argv))
    analysis = build_analysis(
        args.inputs,
        args.currency,
        args.year,
        args.membership_cost,
        args.language,
        args.membership_plan,
        args.executive_reward_rate,
        args.executive_reward_cap,
        args.executive_upgrade_cost,
        args.executive_reward_observed,
        args.membership_period_start,
        args.membership_period_end,
        args.membership_value_mode,
        args.image_lookup,
        args.region,
    )
    write_json(analysis, args.json)
    write_text(analysis["image_prompt"], args.image_prompt)
    build_image_report.render_png(analysis, args.png, args.background or None)
    if args.html:
        build_report.render_report(analysis, args.html)
    print(args.html or args.png)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Report Schema

`scripts/organize_orders.py` emits analysis JSON with this shape:

```json
{
  "title": "Costco Purchase Organizer",
  "generated_at": "2026-06-03T12:00:00",
  "language": "zh",
  "region": {
    "code": "au",
    "country": "澳洲",
    "country_en": "Australia",
    "site_url": "https://www.costco.com.au",
    "currency": "AUD",
    "executive_supported": true
  },
  "labels": {
    "report_title": "Costco 购买整理报告",
    "membership_value": "Costco 会员价值判断",
    "amount_top": "最高消费日"
  },
  "sources": ["/path/costco-purchases.csv"],
  "summary": {
    "overview": "one-sentence insight",
    "order_count": 12,
    "transaction_count": 12,
    "item_count": 18,
    "date_range": "2026-01-01 至 2026-06-01",
    "total_spend": "AUD 123.45",
    "notes": ["internal data coverage note"],
    "long_term": ["preservation rule"]
  },
  "top_purchases": [
    {
      "title": "full product title from source",
      "display_title": "shortened title for fallback item visuals",
      "warehouse": "Lidcombe",
      "channel": "Warehouse",
      "item_number": "12345",
      "category_key": "Household Essentials",
      "category": "日用品",
      "product_image": "https://example.com/real-product.jpg",
      "product_image_source": "real_photo_lookup",
      "product_image_alt": "Kirkland Bath Tissue 商品图片",
      "amount": "AUD 49.98",
      "member_savings": "AUD 6.00"
    }
  ],
  "top_spend_days": [
    {
      "is_day_summary": true,
      "date": "2026-01-17",
      "display_title": "2026-01-17",
      "subtitle": "2 张小票，20 件物品",
      "amount": "AUD 369.14",
      "transaction_count": 2,
      "item_count": 20,
      "line_count": 24,
      "representative_images": []
    }
  ],
  "repeat_purchase_top": [
    {
      "title": "COKE NO SUGAR 6X1.25L P96 (954525)",
      "display_title": "COKE NO SUGAR 6X1.25L P96",
      "item_number": "44745",
      "purchase_count": 5,
      "line_count": 8,
      "item_count": 13,
      "amount": "AUD 151.37",
      "category_key": "Beverages",
      "category": "饮料",
      "subtitle": "5 次复购，13 件物品",
      "product_image": "https://example.com/real-product.jpg",
      "product_image_source": "real_photo_lookup"
    }
  ],
  "monthly_totals": [
    {
      "month": "2026-06",
      "amount": "AUD 42.00",
      "order_count": 2,
      "transaction_count": 2,
      "item_count": 3
    }
  ],
  "category_totals": [
    {
      "category_key": "Household Essentials",
      "category": "日用品",
      "amount": "AUD 42.00",
      "category_image": "data:image/svg+xml;base64,...",
      "category_image_source": "generated_category_illustration",
      "category_image_alt": "日用品 类别插图"
    }
  ],
  "warehouse_totals": [
    {
      "warehouse": "Lidcombe",
      "amount": "AUD 42.00"
    }
  ],
  "membership_value": {
    "year": 2026,
    "basis": "member_savings_and_executive_reward",
    "basis_display": "会员优惠字段；Executive 会员额外估算 2% reward",
    "membership_plan": "executive",
    "membership_plan_display": "Executive",
    "membership_cost": "AUD 130.00",
    "member_savings_identified": "AUD 120.00",
    "transactions_with_member_savings": 6,
    "executive_reward_rate": "2.00%",
    "executive_reward_cap": "AUD 1000.00",
    "executive_reward_estimate": "AUD 40.00",
    "executive_upgrade_cost": "AUD 65.00",
    "executive_upgrade_net_value": "AUD -25.00",
    "qualified_executive_spend": "AUD 2000.00",
    "recognized_value": "AUD 160.00",
    "net_value": "AUD 30.00",
    "status": "recovered",
    "visual": {
      "tone": "green",
      "emoji": "👍",
      "label": "已值回会员费"
    },
    "verdict": "one-sentence judgment"
  },
  "image_prompt": "prompt to use with image generation",
  "orders": []
}
```

Membership value comparison:

- Main comparison is `recognized_value - membership_cost`.
- `recognized_value` is explicit member-savings fields plus Executive reward estimate when `membership_plan` is `executive`.
- `member_savings_identified` comes from visible fields such as `Member Savings`, `Instant Savings`, `Coupon Savings`, `Warehouse Savings`, or `Online Savings`.
- `executive_reward_estimate` uses eligible spend times the configured reward rate, capped by the configured reward cap.
- `executive_upgrade_net_value` is populated for Executive plans as `executive_reward_estimate - executive_upgrade_cost`.

Membership value status:

- `recovered`: recognized value exceeds membership cost.
- `not_yet_recovered`: recognized value is below membership cost.
- `insufficient_savings_evidence`: no usable savings or Executive reward evidence was recognized.

Membership value visual:

- `recovered`: `visual.tone = green`, `visual.emoji = 👍`.
- Any other status: `visual.tone = red`, `visual.emoji = 😭`.

Localization:

- `category_key` is the stable internal English category key.
- `category` is the user-visible localized category label.
- `product_image` is a provided or lookup-matched real image URL/path/data URI when available; otherwise it is empty.
- `product_image_source` is `provided`, a lookup source label, or `missing`.
- `product_image_alt` is localized for the report language.
- Product-image fields are metadata only; visual HTML, PNG, and image prompts should not display product photos.
- `category_image` is a generated category illustration data URI, not product-photo evidence.
- `top_spend_days[].representative_images` is intentionally empty in visual reports; highest-spend days are date-and-text only.
- `top_spend_days[].line_count` may exist for traceability, but visual reports should not display line counts.
- `repeat_purchase_top` ranks products by distinct receipt/order count, then item count and amount. It excludes savings/Rewards rows, fuel, membership/service rows, and warehouse-visit placeholders.
- `region` records the Costco country/region used for default currency, membership defaults, and browser source selection.
- `date_range` uses `至` for Chinese and `to` for English.
- All visible labels in HTML, PNG, and image prompt text should follow `language`.

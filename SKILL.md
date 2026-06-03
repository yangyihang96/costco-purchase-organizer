---
name: costco-purchase-organizer
description: Use when the user wants to organize Costco purchase history, warehouse receipts, online orders, Costco CSV exports, purchased items, warranty/tax/reimbursement evidence, member savings, Executive 2% reward estimates, or a GPT-image2-style image report for Costco purchases.
---

# Costco Purchase Organizer

Create a read-only Costco purchase summary and local HTML/PNG report from user-provided purchase data. The report should feel like `storage-analyzer`: overview cards, monthly ordering, Top lists, categories, warehouse/channel details, and a Costco membership-value judgment.

## Hard Boundaries

- Do not save or request Costco passwords, MFA codes, cookies, session tokens, card details, addresses, membership numbers, or gift-card codes.
- Do not automate checkout, returns, refunds, cancellations, membership renewal, payment changes, address changes, or account security settings.
- If Costco login is needed, open the page and let the user complete login/MFA manually. Continue only after the user confirms the page is logged in.
- Prefer exported files, receipt PDFs, screenshots, and local evidence over browser scraping. If browser reading is necessary, keep it read-only and label unverified fields as partial.
- Preserve original file paths and row numbers so every report item can be traced back to the source.
- Do not create Excel files unless the user explicitly asks for Excel.

## Source Order

1. User-provided Costco purchase CSV, receipt PDFs, screenshots, or local receipt folders.
2. Already logged-in Costco order/receipt pages for read-only inspection.
3. Manually assembled CSV from receipts when no stable export exists.

Read [references/source-policy.md](references/source-policy.md) before using a browser.

## Workflow

### Step 1 Gather Inputs

Ask for or locate purchase data. Good inputs include:

- A CSV built from Costco receipts or online order pages.
- A folder containing receipt PDFs/screenshots plus a CSV that references them.
- Existing local exports from prior runs.

Do not promise a stable official Costco export unless the user already has one. If no export exists, guide the user to manually download receipts/order details or use an already logged-in browser session for visible read-only fields.

### Step 2 Normalize, Analyze, and Output Assets

Run the organizer script from the skill directory:

```bash
python3 scripts/organize_orders.py /path/to/costco-purchases.csv \
  --json ~/Desktop/costco-purchase-analysis.json \
  --html ~/Desktop/costco-purchase-report.html \
  --png ~/Desktop/costco-purchase-report.png \
  --image-prompt ~/Desktop/costco-purchase-image-prompt.txt \
  --region au \
  --currency AUD \
  --year 2026 \
  --language zh \
  --membership-plan gold-star \
  --membership-cost 65
```

For Executive members:

```bash
python3 scripts/organize_orders.py /path/to/costco-purchases.csv \
  --membership-plan executive \
  --membership-cost 130 \
  --executive-upgrade-cost 65 \
  --executive-reward-rate 0.02 \
  --executive-reward-cap 1000
```

Use `--image-lookup images.csv` to map Costco item numbers or item titles to real product photos. Use `--membership-value-mode executive-upgrade-rewards --executive-reward-observed 120.00` when the user wants to compare only Costco Rewards against the Executive upgrade difference.

Use `--region` to select the Costco country/region before reading receipts or choosing defaults. Supported region codes are `au`, `us`, `ca`, `uk`, `mx`, `kr`, `tw`, `jp`, `is`, `fr`, `es`, `nz`, `se`, and `cn`. The region controls the official Costco domain, default currency, and bundled membership defaults where verified. Examples: `--region us` uses `https://www.costco.com` and USD defaults; `--region jp` uses `https://www.costco.co.jp` and JPY defaults. If a region's membership pricing is not bundled or the user's plan differs, pass `--membership-cost`, `--executive-upgrade-cost`, and `--executive-reward-cap` explicitly.

The script accepts one or more CSV files. It maps common Costco/receipt-style headers into:

- `order_date`, `order_id`, `item_number`, `title`, `quantity`, `amount`, `currency`
- `warehouse`, `channel`, `member_savings`, `executive_reward_eligible`, `tax`, `status`, `receipt_path`, `image`
- `source_file`, `source_line`

It infers categories and preserves visible warehouse/channel/status fields, but does not grade purchases. If a row has a real product image URL/path/data URI, keep it available as metadata only; do not show product photos anywhere in the visual report. Highest-spend days are date-and-text rows with no thumbnails or photo strips. Transaction details are text-only for easier mobile reading. Use `--image-lookup` to map Costco item numbers or titles to real product-photo metadata when needed. If no real image is available, mark it as missing; do not invent product photos. Category totals may use generated category illustrations because they are not product-photo evidence.

Membership value logic:

- Compare the membership cost against quantified value found in the source file.
- Prefer explicit `member savings`, `instant savings`, `coupon savings`, `warehouse savings`, or `online savings` fields.
- For `--membership-plan executive`, estimate Executive reward as eligible spend multiplied by `--executive-reward-rate`, capped by `--executive-reward-cap`.
- When the user wants to judge whether Executive is worth it, use `--membership-value-mode executive-upgrade-rewards` and compare only Executive Rewards against the Executive upgrade difference.
- If a CSV includes an `Executive Reward Eligible` / `Qualified Spend` field, respect it. If absent, the script excludes membership/fuel/service-like rows and treats other positive purchases as eligible.
- Track external-retailer price differences only when the user's CSV explicitly provides them. Do not invent price comparisons.
- Default Costco Australia comparison is Gold Star/Business AU$65, Executive AU$130, upgrade AU$65, Executive reward 2% capped at AU$1,000. Override these when the user's plan differs. See [references/membership-pricing.md](references/membership-pricing.md).
- Set `--language zh` or `--language en` from the user's current operating/conversation language.
- Membership visual status is binary: recovered membership value uses green + 👍; not recovered or insufficient evidence uses red + 😭.

### Step 3 Generate the Local Web Report

Use the generated local HTML report as the primary user-facing artifact. The same HTML link must auto-adapt by viewport width: phones use a single-column mobile reading layout, narrow desktop/tablet windows use a two-column layout, and wide desktop windows visually match the 3:2 PNG report image layout. It should show:

1. Total spend, transaction count, item count, and date range.
2. Costco membership-value judgment. In Executive upgrade mode, show only Rewards, Executive upgrade difference, net value, and green 👍 / red 😭 status; do not show a calculation-explanation paragraph in the visual report.
3. Monthly totals sorted from newest to oldest.
4. Highest-spend days as date-only rows with amounts and receipt/item counts, with no line-count text, product photos, or thumbnails.
5. Most-repurchased products by distinct receipt count, excluding discounts, Rewards, fuel, membership, and warehouse-visit rows.
6. Category totals with generated category illustrations, category names, and amounts.
7. Evidence and safety note.

The script also writes `costco-purchase-report.png` and `costco-purchase-image-prompt.txt`. Use the PNG when the user needs a static share image. Use the prompt with GPT-image2 / the built-in image generation tool only when the user wants an AI-styled infographic.

For better financial accuracy, prefer this two-stage image flow:

1. Use GPT-image2 to create a no-text dashboard background from the prompt direction.
2. Render exact numbers over that background:

```bash
python3 scripts/build_image_report.py ~/Desktop/costco-purchase-analysis.json ~/Desktop/costco-purchase-report.png /path/to/gpt-image2-background.png
```

If no generated background is available, `organize_orders.py` still creates a clean exact PNG locally.

Open the local HTML report for the user when appropriate:

```bash
open ~/Desktop/costco-purchase-report.html
```

### Step 4 Explain the Result

In the conversation, give a short conclusion-first summary:

- Total recognized spend and transaction count.
- Membership-value conclusion and evidence caveat.
- The first 2-3 useful follow-up checks, especially missing savings or receipt evidence.
- The local HTML report path and, if generated, the PNG report path.

Do not paste the whole report into chat.

## References

- [references/source-policy.md](references/source-policy.md): safe source and account-action boundaries.
- [references/report-schema.md](references/report-schema.md): analysis JSON shape used by the HTML template.
- [references/image-report.md](references/image-report.md): GPT-image2 and exact PNG image workflow.
- [references/membership-pricing.md](references/membership-pricing.md): Costco membership benchmark and override rules.

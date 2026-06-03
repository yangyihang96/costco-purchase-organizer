# Source Policy

Use sources in this order:

1. User-provided Costco purchase CSV, receipt PDF paths, screenshots, or local receipt files.
2. Already logged-in Costco order/receipt pages for read-only inspection after the user completes login and MFA manually.
3. Manually assembled CSV from receipt screenshots/PDFs when no stable export exists.

Before opening Costco in a browser, choose the correct region. Use the official region domains from `--region`:

- `us`: `https://www.costco.com`
- `ca`: `https://www.costco.ca`
- `uk`: `https://www.costco.co.uk`
- `mx`: `https://www.costco.com.mx`
- `kr`: `https://www.costco.co.kr`
- `tw`: `https://www.costco.com.tw`
- `jp`: `https://www.costco.co.jp`
- `au`: `https://www.costco.com.au`
- `is`: `https://www.costco.is`
- `fr`: `https://www.costco.fr`
- `es`: `https://www.costco.es`
- `nz`: `https://www.costco.co.nz`
- `se`: `https://www.costco.se`
- `cn`: `https://www.costco.cn`

Do not use a different country's Costco site merely because it is familiar. For U.S. receipts use the U.S. site; for Japan receipts use the Japan site; for Australia receipts use the Australia site. If a country has warehouses but limited online account access, keep the workflow to local receipts or manually visible pages and mark browser coverage as partial.

Do not store passwords, cookies, MFA codes, payment details, card numbers, addresses, membership numbers, gift-card codes, or session tokens in the skill.

Do not automate checkout, returns, refunds, cancellations, payment changes, membership renewal, address changes, gift-card redemption, or account security settings. Stop at a prepared report or draft instructions and ask the user to complete any sensitive account action manually.

If the source is a browser page rather than an export, preserve what was actually visible: page title, date/time, URL when safe, and the fields read. If the data cannot be verified, label it as partial instead of filling gaps from assumptions.

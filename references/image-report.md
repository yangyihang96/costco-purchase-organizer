# Local Web and Image Report Workflow

Default output is a local HTML information report, not Excel. PNG and image-prompt assets are secondary outputs.

Use this sequence:

1. Run `scripts/organize_orders.py` to produce:
   - `costco-purchase-analysis.json`
   - `costco-purchase-report.html`
   - `costco-purchase-report.png`
   - `costco-purchase-image-prompt.txt`
2. Open `costco-purchase-report.html` locally. The same link should automatically adapt by viewport width: phones use a single-column reading layout, narrow desktop/tablet windows use two columns, and wide desktop windows mirror the 3:2 PNG report with centered title, icon metric cards, membership value card, highest-spend days as date-only rows without images or line counts, most-repurchased products, monthly ranking bars, category totals with generated category illustrations, and safety footer.
3. For a stylized version, use `costco-purchase-image-prompt.txt` with the built-in image generation tool.
   The prompt should include monthly totals sorted from newest to oldest.
   All visible report labels, category names, date connectors, membership verdict text, and prompt text blocks should match the user's operating language (`--language zh` or `--language en`).
   Product photos should not appear anywhere in the visual report, even when the JSON has product-image metadata.
   Highest-spend days should not show product photos, generated thumbnails, calendar thumbnails, or photo strips.
   Highest-spend days should not show source line counts; show receipt count and item count only.
   Most-repurchased products should rank by distinct receipt/order count and exclude discounts, Rewards, fuel, membership/service rows, and warehouse-visit placeholders.
   Transaction details should be text-only and should not include a photo column.
   Category totals may show generated category illustrations because they are summary visuals, not product-photo evidence.
   Membership value should show the active comparison mode. In Executive upgrade mode, show Rewards, Executive upgrade cost, and net value only.
   Do not show the membership calculation-explanation paragraph in the visual report or image prompt.
   Membership value visual should be green with 👍 when recovered, otherwise red with 😭.
4. If generated text accuracy matters, generate a no-text background with an image model and then run:

```bash
python3 scripts/build_image_report.py costco-purchase-analysis.json costco-purchase-report.png generated-background.png
```

This keeps the final visual AI-generated while preserving exact totals, dates, and membership value numbers through deterministic text overlay.

Do not create Excel files unless the user explicitly asks for Excel.

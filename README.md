# Costco Purchase Organizer / Costco 购买整理报告生成器

中文：一个只读的 Costco 购买记录整理 skill。它从用户提供的 Costco receipt/订单 CSV 生成本地网页报告、精确 PNG 报告和图片提示词，重点展示总花费、月度排序、最高消费日、复购最多、类别 Top、仓库/渠道，以及 Costco 会员是否值回会员费。

English: A read-only Costco purchase organizer skill. It turns user-provided Costco receipt/order CSV files into a local web report, an exact PNG report, and an image prompt, with total spend, monthly ranking, highest-spend days, most repurchased products, category totals, warehouse/channel fields, and a Costco membership value check.

## What It Does / 功能

- 中文：生成类似 `storage-analyzer report` 的本地网页和图片报告。
- English: Generates a local web and image report in a `storage-analyzer report` style.
- 中文：同一个网页链接会自动按屏幕宽度切换：手机单列、窄桌面两列、宽屏桌面 3:2 仪表盘。
- English: The same HTML link automatically adapts by screen width: single-column mobile, two-column narrow desktop, and 3:2 wide desktop dashboard.
- 中文：按月份倒序整理购买金额、交易数和物品数。
- English: Sorts monthly spend, transactions, and items from newest to oldest.
- 中文：按不同小票次数统计复购最多的商品；优惠、Rewards、燃油和会员服务不进入复购榜。
- English: Ranks most repurchased products by distinct receipt count; discounts, Rewards, fuel, and membership-service rows are excluded.
- 中文：视觉报告不展示商品照片；商品图片 URL、本地图片路径或按商品号/标题匹配的真实图片只作为商品级资料保留。类别 Top 使用生成的类别插图。
- English: Visual reports do not show product photos; product image URLs, local image paths, or real photos matched by item number/title remain product-level metadata only. Category Top uses generated category illustrations.
- 中文：按 `Member Savings` / `Instant Savings` 等字段统计已识别会员优惠。
- English: Totals recognized member value from fields like `Member Savings` and `Instant Savings`.
- 中文：Executive 会员可按合格消费或官网 Rewards 数字判断升级费是否值回。
- English: Executive members can use estimated qualified-spend rewards or the official Rewards amount to judge upgrade payback.
- 中文：支持 `--region` 选择 Costco 官方地区站点和默认币种，例如美国 `us` 使用 `costco.com`，日本 `jp` 使用 `costco.co.jp`。
- English: Supports `--region` for official Costco country sites and default currencies, e.g. `us` uses `costco.com` and `jp` uses `costco.co.jp`.
- 中文：可根据用户操作语言输出中文或英文表头、类别、结论和图片提示词。
- English: Localizes labels, categories, conclusions, and image prompts in Chinese or English.

## Safety / 安全边界

中文：本项目只处理用户主动提供的购买文件。不要提交真实 receipt、订单 CSV、截图、地址、支付信息、会员号或生成出的私人报告到公开仓库。Costco 登录、MFA、付款、退货、取消订单、续费、改地址、改账户安全设置都必须人工完成。

English: This project only processes purchase files that the user provides. Do not commit real receipts, order CSVs, screenshots, addresses, payment details, membership numbers, or private generated reports to a public repository. Costco login, MFA, payment, returns, cancellations, renewal, address changes, and account security changes must remain manual.

## Install / 安装

```bash
python3 -m pip install -r requirements.txt
```

To install as a Codex skill, copy this folder into your Codex skills directory:

```bash
mkdir -p ~/.codex/skills
cp -R costco-purchase-organizer ~/.codex/skills/
```

中文：如果你已经在 Codex skill 目录里开发，可以直接保留这个目录结构使用。

English: If you are developing directly inside the Codex skills directory, keep this folder structure as-is.

## CSV Input / CSV 输入

The script accepts one or more CSV files. Common headers are mapped automatically:

```csv
Transaction Date,Transaction ID,Item Number,Description,Qty,Item Total,Warehouse,Channel,Instant Savings,Executive Reward Eligible,Receipt Path
2026-01-17,T100,12345,Kirkland Signature Bath Tissue,2,49.98,Lidcombe,Warehouse,6.00,yes,receipts/T100.pdf
```

中文：字段名可以不完全一样，脚本会识别常见 Costco/receipt 风格表头，例如 `transaction date`、`receipt number`、`item number`、`warehouse`、`instant savings`、`member savings`、`executive reward eligible`、`product image url`。

English: Header names do not need to match exactly. The script recognizes common Costco/receipt-style headers such as `transaction date`, `receipt number`, `item number`, `warehouse`, `instant savings`, `member savings`, `executive reward eligible`, and `product image url`.

## Quick Start / 快速开始

Run the included synthetic sample:

```bash
mkdir -p examples/output
python3 scripts/organize_orders.py examples/sample_orders.csv \
  --json examples/output/costco-purchase-analysis-sample.json \
  --html examples/output/costco-purchase-report-sample.html \
  --png examples/output/costco-purchase-report-sample.png \
  --image-prompt examples/output/costco-purchase-image-prompt-sample.txt \
  --currency AUD \
  --year 2026 \
  --language zh \
  --membership-plan executive \
  --membership-cost 130 \
  --executive-upgrade-cost 65 \
  --executive-reward-rate 0.02 \
  --executive-reward-cap 1000
```

中文：打开 `examples/output/costco-purchase-report-sample.html` 查看本地网页报告。PNG 与网页使用同一套数据和布局口径。

English: Open `examples/output/costco-purchase-report-sample.html` to view the local web report. The PNG uses the same data and layout logic as the web report.

Use `--image-lookup images.csv` to map item numbers or titles to real product photos. Use `--membership-value-mode executive-upgrade-rewards --executive-reward-observed 120.00` when you want to compare only Costco Rewards against the Executive upgrade difference.

## Image Workflow / 图片流程

中文：推荐先让图片模型生成“无文字背景图”，再用脚本叠加精确数字和文字，避免 AI 图片把金额、日期或表头写错。

English: The recommended flow is to generate a no-text background with an image model, then overlay exact numbers and labels with the script so the image does not distort amounts, dates, or headings.

```bash
python3 scripts/build_image_report.py \
  examples/output/costco-purchase-analysis-sample.json \
  examples/output/costco-purchase-report-sample.png \
  /path/to/generated-background.png
```

## Membership Value Logic / 会员价值口径

中文：主判断公式是：

```text
已识别价值 = 会员优惠字段合计 + Executive 2% reward 估算
净值 = 已识别价值 - 会员费
```

English: The main comparison is:

```text
Recognized value = member-savings fields + Executive 2% reward estimate
Net value = recognized value - membership cost
```

中文：如果 CSV 里有 `Member Savings`、`Instant Savings`、`Coupon Savings`、`Warehouse Savings` 或 `Online Savings` 字段，优先使用。Executive reward 只在 `--membership-plan executive` 时加入；如果 CSV 有 `Executive Reward Eligible` 字段，脚本会尊重该字段。

English: `Member Savings`, `Instant Savings`, `Coupon Savings`, `Warehouse Savings`, or `Online Savings` fields are preferred. The Executive reward is included only with `--membership-plan executive`; if the CSV has an `Executive Reward Eligible` field, the script respects it.

中文：如果只想判断黑卡差价是否值回，用 `--membership-value-mode executive-upgrade-rewards`。这个模式只显示 Rewards、Executive 升级费和净值，不把即时优惠算进去。

English: Use `--membership-value-mode executive-upgrade-rewards` when judging only the Executive upgrade difference. This mode shows Rewards, upgrade cost, and net value without counting instant/member savings.

## Repository Privacy / 仓库隐私

中文：`.gitignore` 已经忽略常见输出目录和私人购买文件名，但公开发布前仍应检查 `git status`，确认没有真实购买数据。

English: `.gitignore` excludes common output folders and private purchase filenames, but always check `git status` before publishing to make sure no real purchase data is included.

## Test / 测试

```bash
python3 scripts/test_organize_orders.py
```

## License / 许可证

MIT License.

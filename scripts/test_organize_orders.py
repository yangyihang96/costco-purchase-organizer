import base64
import json
import os
import tempfile
import unittest

from PIL import Image

import organize_orders


class CostcoOrganizeOrdersTests(unittest.TestCase):
    def write_csv(self, content):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        self.addCleanup(lambda: os.path.exists(handle.name) and os.unlink(handle.name))
        handle.write(content)
        handle.close()
        return handle.name

    def test_costco_rows_are_normalized_with_warehouse_channel_and_categories(self):
        csv_path = self.write_csv(
            "Transaction Date,Transaction ID,Item Number,Description,Qty,Item Total,Warehouse,Channel,Instant Savings,Receipt Path\n"
            "2026-01-05,T100,12345,Kirkland Signature Bath Tissue,2,$49.98,Lidcombe,Warehouse,$6.00,receipts/T100.pdf\n"
            "2026-01-06,T101,22222,Michelin Tyre Installation,1,$220.00,Marsden Park,Tyres,$20.00,receipts/T101.pdf\n"
            "2026-01-07,T102,33333,Rotisserie Chicken,1,$6.99,Lidcombe,Warehouse,$0.00,receipts/T102.pdf\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026)

        self.assertEqual(analysis["title"], "Costco Purchase Organizer")
        self.assertEqual(analysis["summary"]["transaction_count"], 3)
        self.assertEqual(analysis["summary"]["item_count"], 4)
        self.assertEqual([item["order_id"] for item in analysis["orders"]], ["T100", "T101", "T102"])
        self.assertEqual(analysis["orders"][0]["warehouse"], "Lidcombe")
        self.assertEqual(analysis["orders"][0]["channel"], "Warehouse")
        self.assertEqual(analysis["orders"][0]["item_number"], "12345")
        self.assertEqual(analysis["orders"][0]["receipt_path"], "receipts/T100.pdf")
        self.assertEqual(
            [item["category_key"] for item in analysis["orders"]],
            ["Household Essentials", "Automotive", "Grocery"],
        )
        self.assertEqual(
            [item["category"] for item in analysis["orders"]],
            ["日用品", "汽车用品", "食品杂货"],
        )
        self.assertEqual(analysis["membership_value"]["member_savings_identified"], "AUD 26.00")

    def test_category_totals_include_generated_category_images(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total\n"
            "2026-01-01,M1,KS ANGUS TOMAHAWK STEAK VAC PKD SELL ITEM,1,$99.02\n"
            "2026-01-01,F1,KIRKLAND SIGNATURE E10 REGULAR E10,1,$102.79\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026)

        first_category = analysis["category_totals"][0]
        self.assertTrue(first_category["category_image"].startswith("data:image/svg+xml;base64,"))
        self.assertEqual(first_category["category_image_source"], "generated_category_illustration")
        self.assertIn(first_category["category"], first_category["category_image_alt"])
        svg = base64.b64decode(first_category["category_image"].split(",", 1)[1]).decode("utf-8")
        self.assertIn('filter id="softShadow"', svg)
        self.assertIn('radialGradient id="cornerGlow"', svg)
        self.assertIn('class="premium-category-mark"', svg)
        self.assertIn('class="premium-highlight"', svg)

    def test_headerless_cba_bank_statement_filters_costco_transactions(self):
        csv_path = self.write_csv(
            '24/03/2026,"-118.73","AMAZON MARKETPLACE AU SYDNEY AU Card xx0201 Value Date: 19/03/2026","+10248.80"\n'
            '21/03/2026,"-236.96","COSTCO WHOLESALE PTY LIDCOMBE AU Card xx0201 Value Date: 18/03/2026","+10383.03"\n'
            '12/03/2026,"-204.72","COSTCO WHOLESALE PTY LIDCOMBE AU Card xx0201 Value Date: 09/03/2026","+15500.76"\n'
            '01/03/2026,"+20.00","Return COSTCO WHOLESALE PTY LIDCOMBE AU Card xx0201 Value Date: 28/02/2026","+15520.76"\n'
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026)

        self.assertEqual(analysis["summary"]["transaction_count"], 3)
        self.assertEqual(analysis["summary"]["total_spend"], "AUD 421.68")
        self.assertEqual(analysis["orders"][0]["title"], "Costco Wholesale Pty Lidcombe")
        self.assertEqual(analysis["orders"][0]["warehouse"], "Lidcombe")
        self.assertEqual(analysis["orders"][0]["channel"], "Card")
        self.assertEqual(analysis["orders"][0]["order_date"], "2026-03-18")
        self.assertEqual(analysis["orders"][0]["category_key"], "Warehouse Visit")
        self.assertEqual(analysis["orders"][0]["category"], "仓库消费")
        self.assertEqual(analysis["orders"][2]["status"], "Return")

    def test_item_count_excludes_savings_lines_and_counts_fuel_as_one_purchase_item(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total,Item Is Savings Line\n"
            "2026-01-01,F1,KIRKLAND SIGNATURE E10 REGULAR E10,47,$102.79,no\n"
            "2026-01-01,P1,ROKEBY BERRY PROTEIN 6PK,2,$39.98,no\n"
            "2026-01-01,D1,TPD MINI ROMA $3.5 FY 26 29/12-18/1 129874,1,$-3.50,yes\n"
            "2026-01-02,C1,COKE NO SUGAR 6X1.25L P96,3,$35.97,no\n"
            "2026-01-02,R1,REDEEM REWARDS,1,$-20.00,no\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026)

        self.assertEqual(analysis["summary"]["transaction_count"], 5)
        self.assertEqual(analysis["summary"]["item_count"], 6)
        self.assertEqual(analysis["monthly_totals"][0]["item_count"], 6)
        jan_1 = next(item for item in analysis["top_spend_days"] if item["date"] == "2026-01-01")
        self.assertEqual(jan_1["line_count"], 3)
        self.assertEqual(jan_1["item_count"], 3)
        self.assertEqual(jan_1["subtitle"], "3 张小票，3 件物品")
        self.assertNotIn("行", jan_1["subtitle"])
        savings_row = next(item for item in analysis["orders"] if item["order_id"] == "D1")
        self.assertTrue(savings_row["is_savings_line"])
        reward_row = next(item for item in analysis["orders"] if item["order_id"] == "R1")
        self.assertTrue(reward_row["is_savings_line"])

    def test_repeat_purchase_top_groups_products_by_item_number_and_excludes_non_products(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Item Number,Description,Quantity,Total,Item Is Savings Line\n"
            "2026-01-01,R1,44745,COKE NO SUGAR 6X1.25L P96,1,$11.99,no\n"
            "2026-01-01,R1,44745,COKE NO SUGAR 6X1.25L P96,1,$11.99,no\n"
            "2026-01-05,R2,44745,COKE NO SUGAR 6X1.25L P96 (954525),1,$11.99,no\n"
            "2026-01-09,R3,44745,COKE NO SUGAR 6X1.25L P96,2,$23.98,no\n"
            "2026-01-10,P1,1888240,KS LAUNDRY PACS 140CT P136,1,$23.99,no\n"
            "2026-01-11,D1,129874,TPD MINI ROMA $3.5 FY 26 29/12-18/1 129874,1,$-3.50,yes\n"
            "2026-01-12,F1,999,KIRKLAND SIGNATURE E10 REGULAR E10,47,$102.79,no\n"
            "2026-01-13,RW1,,REDEEM REWARDS,1,$-20.00,no\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026)

        self.assertEqual(analysis["labels"]["repeat_purchase_top"], "复购最多")
        self.assertEqual(analysis["labels"]["no_repeat_purchase_data"], "暂无复购数据")
        self.assertEqual(len(analysis["repeat_purchase_top"]), 1)
        top = analysis["repeat_purchase_top"][0]
        self.assertEqual(top["item_number"], "44745")
        self.assertEqual(top["display_title"], "COKE NO SUGAR 6X1.25L P96")
        self.assertEqual(top["purchase_count"], 3)
        self.assertEqual(top["line_count"], 4)
        self.assertEqual(top["item_count"], 5)
        self.assertEqual(top["amount"], "AUD 59.95")
        self.assertEqual(top["subtitle"], "3 次复购，5 件物品")
        self.assertNotIn("Fuel", [item["category_key"] for item in analysis["repeat_purchase_top"]])
        self.assertNotIn("Rewards & Credits", [item["category_key"] for item in analysis["repeat_purchase_top"]])

    def test_cli_writes_costco_json_html_png_and_prompt(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total,Warehouse,Member Savings\n"
            "2026-02-01,C200,Kirkland Colombian Coffee Beans,3,$59.97,Lidcombe,$8.00\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            json_path = os.path.join(tmp, "costco-analysis.json")
            html_path = os.path.join(tmp, "costco-report.html")
            image_prompt_path = os.path.join(tmp, "costco-image-prompt.txt")
            png_path = os.path.join(tmp, "costco-report.png")

            exit_code = organize_orders.main([
                csv_path,
                "--json",
                json_path,
                "--html",
                html_path,
                "--image-prompt",
                image_prompt_path,
                "--png",
                png_path,
                "--year",
                "2026",
                "--membership-cost",
                "65",
            ])

            self.assertEqual(exit_code, 0)
            self.assertTrue(os.path.exists(json_path))
            self.assertTrue(os.path.exists(html_path))
            self.assertTrue(os.path.exists(png_path))
            self.assertGreater(os.path.getsize(png_path), 10_000)
            with Image.open(png_path) as image:
                self.assertEqual(image.size, (1536, 1024))
            with open(json_path, "r", encoding="utf-8") as handle:
                analysis = json.load(handle)
            self.assertEqual(analysis["summary"]["transaction_count"], 1)
            self.assertEqual(analysis["membership_value"]["membership_cost"], "AUD 65.00")
            self.assertEqual(analysis["membership_value"]["member_savings_identified"], "AUD 8.00")
            self.assertEqual(analysis["membership_value"]["net_value"], "AUD -57.00")
            self.assertEqual(analysis["labels"]["total_spend"], "总花费")
            self.assertEqual(analysis["labels"]["membership_value"], "Costco 会员价值判断")
            with open(html_path, "r", encoding="utf-8") as handle:
                html = handle.read()
            self.assertIn("Costco Purchase Organizer", html)
            self.assertIn("Kirkland Colombian Coffee Beans", html)
            self.assertIn("Costco 会员价值判断", html)
            self.assertNotIn("计算说明", html)
            self.assertNotIn("Calculation", html)
            self.assertIn("月度排序", html)
            self.assertIn("复购最多", html)
            self.assertIn("repeat-list", html)
            self.assertIn("repeat_purchase_top", html)
            self.assertIn("${icon('trophy')}${esc(label('amount_top','Top Spend Days'))}", html)
            self.assertNotIn("photoCell", html)
            self.assertNotIn("product-photo", html)
            self.assertNotIn("with-photo", html)
            self.assertIn("category-image", html)
            self.assertIn("generated_category_illustration", html)
            self.assertNotIn("photo-strip", html)
            self.assertNotIn("day-photo", html)
            self.assertIn("details-table", html)
            self.assertNotIn("<th>${esc(lang === 'en' ? 'Photo' : '图片')}</th>", html)
            self.assertNotIn("<td>${photoCell(item)}</td>", html)
            self.assertIn(".metric-card > div:last-child{min-width:0}", html)
            self.assertIn(".metric-date_range .metric-value{font-size:22px;line-height:1.12;white-space:nowrap}", html)
            self.assertIn("@media (min-width:981px) and (max-width:1360px){", html)
            self.assertIn(".metric-date_range .metric-value{white-space:normal;overflow-wrap:anywhere}", html)
            self.assertIn(".content-grid{grid-template-columns:repeat(2,minmax(0,1fr))}", html)
            self.assertIn(".member-result{grid-column:1 / -1;border-left:0;border-top:1px solid rgba(179,38,30,.18);padding-left:0;padding-top:16px}", html)
            self.assertIn(".page{padding:8px;overflow-x:hidden}", html)
            self.assertIn(".frame-title{font-size:26px;line-height:1.1;white-space:normal;overflow-wrap:anywhere}", html)
            self.assertIn(".report-frame{width:100%;min-width:0;max-width:100%;height:auto;aspect-ratio:auto;grid-template-rows:auto;gap:14px;padding:14px;overflow:visible}", html)
            self.assertIn(".metric-card{grid-template-columns:64px minmax(0,1fr);padding:16px;gap:12px}", html)
            self.assertIn(".member-metrics{grid-template-columns:1fr;gap:10px;border-left:0}", html)
            self.assertIn(".member-metrics.metric-count-5{grid-template-columns:1fr}", html)
            self.assertIn(".member-metric{border-right:0;border-bottom:1px solid rgba(8,117,47,.16);padding:8px 0}", html)
            self.assertIn(".member-k,.member-v{white-space:normal;overflow-wrap:anywhere}", html)
            self.assertIn(".member-v{font-size:20px;font-weight:850;color:var(--green);white-space:normal;overflow-wrap:anywhere;line-height:1.18}", html)
            self.assertIn(".member-title{font-size:24px;line-height:1.15;margin-bottom:14px;overflow-wrap:anywhere}", html)
            self.assertIn(".member-main,.member-result{min-width:0}", html)
            self.assertIn(".member-badge span:last-child{display:block;max-width:100%;overflow-wrap:anywhere;word-break:break-word;line-height:1.2}", html)
            self.assertIn(".month-row{display:grid;grid-template-columns:70px minmax(0,1fr) minmax(92px,auto);gap:8px 10px;align-items:center;font-size:16px}", html)
            self.assertIn(".month-count{grid-column:2 / 4;color:var(--muted);font-size:14px;white-space:normal;text-align:left}", html)
            self.assertIn(".month-row{grid-template-columns:1fr;gap:6px;align-items:start}", html)
            self.assertIn(".month-amount,.month-count{text-align:left;white-space:normal}", html)
            self.assertIn("const layoutQuery = window.matchMedia('(max-width: 980px)');", html)
            self.assertIn("document.documentElement.dataset.layout = layoutQuery.matches ? 'mobile' : 'desktop';", html)
            self.assertIn("layoutQuery.addEventListener('change', syncResponsiveLayout);", html)
            self.assertIn(".category-row{grid-template-columns:70px minmax(0,1fr);gap:12px}", html)
            self.assertIn(".category-amount{grid-column:2;text-align:left;white-space:normal}", html)
            self.assertIn("warehouse", html)
            self.assertNotIn("Amazon", html)
            self.assertNotIn("Prime", html)
            with open(image_prompt_path, "r", encoding="utf-8") as handle:
                prompt = handle.read()
            self.assertIn("Costco purchase summary infographic", prompt)
            self.assertIn("3:2", prompt)
            self.assertIn("Costco 会员价值判断", prompt)
            self.assertIn("总花费", prompt)
            self.assertIn("复购最多", prompt)
            self.assertIn("Do not show product photos", prompt)
            self.assertNotIn("Product photos must only be shown", prompt)
            self.assertNotIn("计算说明", prompt)
            self.assertNotIn("Calculation", prompt)
            self.assertNotIn("Prime", prompt)

    def test_missing_product_images_are_marked_without_fake_product_thumbnail(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total\n"
            "2026-02-01,C200,Costco Warehouse Purchase Lidcombe,1,$59.97\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            png_path = os.path.join(tmp, "costco-report.png")
            analysis = organize_orders.build_analysis([csv_path], report_year=2026)

            organize_orders.build_image_report.render_png(analysis, png_path)

            self.assertTrue(os.path.exists(png_path))
            with open(png_path, "rb") as handle:
                self.assertNotIn(b"ITEM", handle.read())
            self.assertEqual(analysis["top_purchases"][0]["product_image_source"], "missing")
            self.assertEqual(analysis["top_purchases"][0]["product_image"], "")

    def test_image_lookup_applies_real_product_photos_by_item_number(self):
        image_path = self.write_csv(
            "item_number,title,image,image_source,image_source_url\n"
            "1888240,Kirkland Signature Laundry Detergent 140 Pacs,https://example.com/laundry.jpg,costco_product_page,https://www.costco.com.au/p/1888240\n"
        )
        csv_path = self.write_csv(
            "Date,Transaction ID,Item Number,Description,Quantity,Total\n"
            "2026-02-01,C200,1888240,KS LAUNDRY PACS 140CT P136,1,$23.99\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026, image_lookup_paths=[image_path])

        order = analysis["orders"][0]
        self.assertEqual(order["product_image"], "https://example.com/laundry.jpg")
        self.assertEqual(order["product_image_source"], "costco_product_page")
        self.assertEqual(order["product_image_source_url"], "https://www.costco.com.au/p/1888240")

    def test_costco_receipt_abbreviations_are_classified_without_other_bucket(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total\n"
            "2026-01-01,F1,KIRKLAND SIGNATURE E10 REGULAR E10,1,$102.79\n"
            "2026-01-01,M1,KS ANGUS TOMAHAWK STEAK VAC PKD SELL ITEM,1,$99.02\n"
            "2026-01-01,E1,CS CAGE EGGS 3X30PK 4.5KG L16 P80 D80 SL31,1,$32.99\n"
            "2026-01-01,P1,CHERRY TRUSS TOMATOES 1KG C8/L48/P240 SL10,1,$12.99\n"
            "2026-01-01,B1,COKE NO SUGAR 6X1.25L P96 (954525),1,$11.99\n"
            "2026-01-01,H1,OMO ULT SENSITVE LQD 6.6L L28/P84/D168,1,$51.99\n"
            "2026-01-01,PT1,FELIX JUMBO 48X85G L12/P84/D168,1,$35.99\n"
            "2026-01-01,HP1,SENSODYNE REPAIR&PROTECT 4PACK SL365P720,1,$33.99\n"
            "2026-01-01,R1,REDEEM REWARDS,1,$-36.83\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026)

        self.assertEqual(
            [item["category_key"] for item in analysis["orders"]],
            [
                "Fuel",
                "Meat & Seafood",
                "Dairy & Eggs",
                "Fresh Produce",
                "Beverages",
                "Household Essentials",
                "Pet",
                "Health & Personal Care",
                "Rewards & Credits",
            ],
        )
        self.assertNotIn("其他消费", [item["category"] for item in analysis["category_totals"]])

    def test_more_costco_receipt_abbreviations_are_not_left_as_general_purchases(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total\n"
            "2026-01-01,A1,KS PPR GRNDR + REFILL L165/P825/D700,1,$13.99\n"
            "2026-01-01,A2,176073 KS BATTERS AAA 48PK P432 MDL:5006787 DISPLAY 750,1,$14.99\n"
            "2026-01-01,A3,TPD MINI ROMA $3.5 FY 26 29/12-18/1 129874,1,$-3.50\n"
            "2026-01-01,A4,FNCY FST BF/PT 36X85G #227451 05/11-11/11,1,$-3.50\n"
            "2026-01-01,A5,PF FREE RANGE 1.75KG 45521 - 30/9-26/10,1,$-3.00\n"
            "2026-01-01,A6,TPD -PICK 'N' MIX,1,$-7.89\n"
            "2026-01-01,A7,TIPTOP ENG MUFF SINGLE PK,1,$7.89\n"
            "2026-01-01,A8,TPD DAISHO WASABI DRESSIN ITEM 193415,1,$-2.00\n"
            "2026-01-01,A9,KS HOT DOG AND SODA,1,$1.99\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026)

        self.assertEqual(
            [item["category_key"] for item in analysis["orders"]],
            [
                "Pantry & Snacks",
                "Household Essentials",
                "Fresh Produce",
                "Pet",
                "Dairy & Eggs",
                "Promotions & Discounts",
                "Pantry & Snacks",
                "Pantry & Snacks",
                "Prepared Foods",
            ],
        )

    def test_executive_membership_includes_two_percent_reward_and_upgrade_payback(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Qty,Total,Instant Savings,Executive Reward Eligible\n"
            "2026-01-05,T100,Kirkland Signature Bath Tissue,2,$1000.00,$20.00,yes\n"
            "2026-02-10,T101,Costco Fuel Unleaded,1,$120.00,$5.00,no\n"
        )

        analysis = organize_orders.build_analysis(
            [csv_path],
            report_year=2026,
            membership_plan="executive",
            membership_cost="130",
            executive_upgrade_cost="65",
        )

        value = analysis["membership_value"]
        self.assertEqual(value["membership_plan"], "executive")
        self.assertEqual(value["member_savings_identified"], "AUD 25.00")
        self.assertEqual(value["executive_reward_estimate"], "AUD 20.00")
        self.assertEqual(value["recognized_value"], "AUD 45.00")
        self.assertEqual(value["net_value"], "AUD -85.00")
        self.assertEqual(value["executive_upgrade_net_value"], "AUD -45.00")
        self.assertEqual(value["qualified_executive_spend"], "AUD 1000.00")
        self.assertEqual(value["status"], "not_yet_recovered")
        self.assertIn("Executive 2% reward", value["verdict"])

    def test_executive_rewards_only_mode_compares_against_upgrade_difference(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Qty,Total,Instant Savings,Executive Reward Eligible\n"
            "2026-09-05,T100,KS ANGUS TOMAHAWK STEAK VAC PKD SELL ITEM,1,$1000.00,$248.32,yes\n"
        )

        analysis = organize_orders.build_analysis(
            [csv_path],
            report_year=2026,
            membership_plan="executive",
            membership_cost="130",
            executive_upgrade_cost="65",
            executive_reward_observed="72.50",
            membership_period_start="2026-01-01",
            membership_period_end="2026-12-31",
            membership_value_mode="executive-upgrade-rewards",
        )

        value = analysis["membership_value"]
        self.assertEqual(value["basis"], "executive_upgrade_rewards_only")
        self.assertEqual(value["member_savings_identified"], "AUD 248.32")
        self.assertEqual(value["executive_reward_estimate"], "AUD 72.50")
        self.assertEqual(value["recognized_value"], "AUD 72.50")
        self.assertEqual(value["comparison_cost"], "AUD 65.00")
        self.assertEqual(value["net_value"], "AUD 7.50")
        self.assertEqual(value["status"], "recovered")
        self.assertEqual(value["visual"]["label"], "已值回黑卡差价")
        self.assertIn("黑卡差价", value["verdict"])
        self.assertNotIn("已识别会员优惠", [metric["label"] for metric in value["display_metrics"]])
        self.assertIn("Rewards", analysis["image_prompt"])
        self.assertIn("Executive 升级费: AUD 65.00", analysis["image_prompt"])
        self.assertNotIn("已识别会员优惠", analysis["image_prompt"])
        self.assertNotIn("升级净值", analysis["image_prompt"])

    def test_amount_top_uses_highest_spend_days_not_single_items(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total,Image\n"
            "2026-01-01,D1,Kirkland Coffee Beans,1,$80.00,https://example.com/coffee.jpg\n"
            "2026-01-01,D1,Kirkland Bath Tissue,1,$70.00,https://example.com/tissue.jpg\n"
            "2026-01-02,D2,KS ANGUS TOMAHAWK STEAK VAC PKD SELL ITEM,1,$200.00,https://example.com/steak.jpg\n"
            "2026-01-03,D3,COKE NO SUGAR 6X1.25L P96,1,$20.00,https://example.com/coke.jpg\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026)

        self.assertEqual(analysis["labels"]["amount_top"], "最高消费日")
        self.assertEqual(analysis["top_spend_days"][0]["date"], "2026-01-02")
        self.assertEqual(analysis["top_spend_days"][0]["amount"], "AUD 200.00")
        self.assertEqual(analysis["top_spend_days"][1]["date"], "2026-01-01")
        self.assertEqual(analysis["top_spend_days"][1]["amount"], "AUD 150.00")
        self.assertEqual(analysis["top_spend_days"][1]["transaction_count"], 1)
        self.assertEqual(analysis["top_spend_days"][1]["item_count"], 2)
        self.assertEqual(analysis["top_spend_days"][0]["representative_images"], [])

    def test_recovered_membership_value_uses_green_visual(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Qty,Total,Instant Savings\n"
            "2026-01-05,T100,Kirkland Dishwasher Tablets,1,$38.99,$40.00\n"
            "2026-02-10,T101,Kirkland Paper Towel,1,$32.99,$30.00\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026, membership_cost="65")

        self.assertEqual(analysis["membership_value"]["status"], "recovered")
        self.assertEqual(analysis["membership_value"]["visual"], {
            "tone": "green",
            "emoji": "👍",
            "label": "已值回会员费",
        })
        self.assertIn("结论: 👍 已值回会员费", analysis["image_prompt"])

    def test_cli_defaults_to_local_costco_html_report(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total\n"
            "2026-02-01,C200,Kirkland Coffee Beans,3,$59.97\n"
        )

        args = organize_orders.parse_args([csv_path])

        self.assertTrue(args.html.endswith("costco-purchase-report.html"))
        self.assertEqual(args.membership_cost, "65")

    def test_report_headers_follow_requested_language(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total,Member Savings\n"
            "2026-02-01,C200,Kirkland Coffee Beans,3,$59.97,$8.00\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026, language="en")

        self.assertEqual(analysis["language"], "en")
        self.assertEqual(analysis["labels"]["amount_top"], "Top Spend Days")
        self.assertEqual(analysis["labels"]["monthly_ranking"], "Monthly Ranking")
        self.assertEqual(analysis["labels"]["membership_value"], "Costco Membership Value")
        self.assertEqual(analysis["summary"]["date_range"], "2026-02-01 to 2026-02-01")
        self.assertIn("Costco Membership Value:", analysis["image_prompt"])
        self.assertIn("Top Spend Days:", analysis["image_prompt"])
        self.assertNotIn("Costco 会员价值判断:", analysis["image_prompt"])

    def test_full_english_month_dates_are_parsed(self):
        self.assertEqual(organize_orders.canonical_date("31 January 2026"), "2026-01-31")
        self.assertEqual(organize_orders.canonical_date("7 February 2026"), "2026-02-07")

    def test_region_defaults_apply_for_united_states_cli(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total\n"
            "2026-01-01,U1,Kirkland Coffee Beans,1,$65.00\n"
        )

        args = organize_orders.parse_args([csv_path, "--region", "us"])

        self.assertEqual(args.region, "us")
        self.assertEqual(args.currency, "USD")
        self.assertEqual(args.membership_cost, "65")
        self.assertEqual(args.executive_upgrade_cost, "65")
        self.assertEqual(args.executive_reward_cap, "1250")

    def test_region_defaults_apply_for_japan_analysis(self):
        csv_path = self.write_csv(
            "Date,Transaction ID,Description,Quantity,Total\n"
            "2026-01-01,J1,KS HOT DOG AND SODA,1,1980\n"
        )

        analysis = organize_orders.build_analysis([csv_path], report_year=2026, region="japan")

        self.assertEqual(analysis["region"]["code"], "jp")
        self.assertEqual(analysis["region"]["site_url"], "https://www.costco.co.jp")
        self.assertEqual(analysis["region"]["currency"], "JPY")
        self.assertEqual(analysis["summary"]["total_spend"], "JPY 1980.00")
        self.assertEqual(analysis["membership_value"]["membership_cost"], "JPY 5280.00")
        self.assertEqual(analysis["membership_value"]["executive_reward_cap"], "JPY 110000.00")


if __name__ == "__main__":
    unittest.main()

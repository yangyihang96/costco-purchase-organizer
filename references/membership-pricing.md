# Costco Region and Membership Defaults

`--region` chooses the official Costco site, default currency, and bundled membership defaults where they have been verified.

Snapshot checked on 2026-06-03 from official Costco region pages and Costco investor disclosures. Membership fees can change; override CLI values when the user's visible account or receipt differs.

| Region | Official site | Currency | Standard default | Executive upgrade default | Executive reward cap |
| --- | --- | --- | ---: | ---: | ---: |
| `au` Australia | `https://www.costco.com.au` | AUD | 65 | 65 | 1000 |
| `us` United States | `https://www.costco.com` | USD | 65 | 65 | 1250 |
| `ca` Canada | `https://www.costco.ca` | CAD | 65 | 65 | 1250 |
| `uk` United Kingdom | `https://www.costco.co.uk` | GBP | 42 | 42 | 500 |
| `mx` Mexico | `https://www.costco.com.mx` | MXN | 600 | 600 | 10000 |
| `kr` South Korea | `https://www.costco.co.kr` | KRW | 43000 | 43000 | 1200000 |
| `tw` Taiwan | `https://www.costco.com.tw` | TWD | 1350 | 1650 | 30000 |
| `jp` Japan | `https://www.costco.co.jp` | JPY | 5280 | 5280 | 110000 |
| `is` Iceland | `https://www.costco.is` | ISK | 4800 | 0 | 0 |
| `fr` France | `https://www.costco.fr` | EUR | 36 | 0 | 0 |
| `es` Spain | `https://www.costco.es` | EUR | 36.30 | 0 | 0 |
| `nz` New Zealand | `https://www.costco.co.nz` | NZD | 60 | 0 | 0 |
| `se` Sweden | `https://www.costco.se` | SEK | 500 | 0 | 0 |
| `cn` China mainland | `https://www.costco.cn` | CNY | manual override | 0 | 0 |

Notes:

- Region defaults are not a substitute for the user's visible account page. If the receipt, account, promotion, or renewal page shows a different fee, use explicit CLI overrides.
- `cn` does not bundle a membership-fee default because the current public site did not expose a stable verified fee in the same way as the other regions.
- Executive-style rewards are not exposed in every region. For regions with `0` upgrade/cap defaults, do not use Executive reward comparison unless the user provides region-specific evidence.
- UK has different Business and Gold Star Executive details; the bundled default is the Gold Star path. Business users should override.
- Taiwan default uses Gold Star standard membership and black-card Executive-style upgrade difference.

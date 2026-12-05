# Supporter funding previews

These local previews were captured with sample listings, mocked Stripe checkout, and the initial US$2.00 funding snapshot. The release base is `54031834`.

| View | Viewport |
| --- | --- |
| [Edge-to-edge dark red funding banner with page-width content and a seven-day dismiss button](website-progress-strip.png) | 1440 × 960 |
| [Centered Support page with the default one-time option and a custom US$7.25 amount](website-support.png) | 1440 × 960 |
| [Mobile Support page with WeChat Pay selected and the ¥10 minimum](website-support-narrow.png) | 390 × 844 |

Browser checks covered the centered desktop and mobile layout, preset and custom amounts, server amount validation, and simulated Stripe sessions for monthly card, PayPal, Alipay, and WeChat Pay. The earlier banner check covered dismissal across reloads and expiry after seven days. See the [Stripe owner handoff](../../support-funding.md) for live wallet setup.

# RSMM supporter funding

The Support page shows the annual hosting goal and cost breakdown beside one-time and monthly contribution options. Eligible users can make a one-time contribution in CNY through Alipay or WeChat Pay. Checkout opens on the Support page. Wallet authorization can require the wallet's app or a redirect. [Stripe payment method support](https://docs.stripe.com/payments/payment-methods/payment-method-support)

## Set up Stripe

Ovilli should use the Stripe account that will receive RSMM's payouts. Confirm the account and settlement bank, and check that Stripe accepts RSMM's voluntary hosting support model. Use test credentials first and enter secrets directly in the website project's environment settings. [Stripe tips and donations](https://support.stripe.com/questions/requirements-for-accepting-tips-or-donations)

| Website environment variable | Value |
| --- | --- |
| `RSMM_STRIPE_PUBLISHABLE_KEY` | Stripe publishable key. Match its test or live mode to the server key. |
| `RSMM_STRIPE_SECRET_KEY` | Stripe server key, or a restricted key with Checkout Sessions read and write access. |
| `RSMM_STRIPE_ORIGIN` | Exact website origin. Set it for staging and local tests. Defaults to `https://rsmm.me`. |
| `RSMM_STRIPE_BILLING_PORTAL_URL` | Stripe customer portal login link. Enable subscription cancellation in the portal before accepting monthly support. |
| `RSMM_STRIPE_CNY_AMOUNT` | Optional one-time amount in fen. Set it after Alipay and WeChat Pay are enabled in the corresponding Stripe account. |
| `RSMM_FUNDING_SNAPSHOT` | Optional JSON object with net USD cents received and an ISO reporting date. |

The Vercel website project is `ravenswatch-mod-manager`. Build a preview with test credentials first. Verify card checkout, subscription cancellation, and wallet authorization and return on the preview. Have a mainland China player check the wallet options from a mainland connection before launching them. When verified, configure Production separately and deploy a fresh build. [Vercel environment variables](https://vercel.com/docs/environment-variables/managing-environment-variables) · [Stripe customer portal](https://docs.stripe.com/customer-management/activate-no-code-customer-portal)

For Apple Pay, register each HTTPS hostname that serves embedded checkout, including `rsmm.me` and any staging hostname used to test it, under Stripe's Payment Method Domains. Verify it on Safari 17 or later with an eligible card in Apple Wallet. Stripe decides when to display the wallet in the card checkout. [Stripe Apple Pay](https://docs.stripe.com/apple-pay?platform=web)

## Update progress

The current annual goal is **US$292.15**, or about **US$24.35 per month**. It includes website and API hosting, the domain, and estimated file storage electricity.

Use Stripe records to reconcile RSMM's cleared net receipts for the calendar year of the reporting date. Deduct fees and refunds and use USD for the published total. Leave balances from other projects and test payments out. Set `RSMM_FUNDING_SNAPSHOT` to the resulting amount in cents and the date it covers, then build again. For example, `{"receivedCents":11850,"asOf":"2026-12-05"}` displays **$118.50**. That value is illustrative. The same snapshot drives the Support page and the compact strip above public browsing navigation. An omitted snapshot displays the hosting goal while funding data is pending. An explicit zero displays zero received.

Progress is updated manually from verified receipts.

[Local supporter funding screenshots](pr-previews/supporter-funding/README.md)

# RSMM supporter funding

The Support page shows the annual hosting goal above the contribution form. Supporters can choose a preset or enter a custom amount. Checkout opens on the Support page, and wallet authorization can require the wallet's app or a redirect. [Stripe payment method support](https://docs.stripe.com/payments/payment-methods/payment-method-support)

## Set up Stripe

Ovilli should use the Stripe account that will receive RSMM's payouts. Confirm the account and settlement bank, and check that Stripe accepts RSMM's voluntary hosting support model. Use test credentials first and enter secrets directly in the website project's environment settings. [Stripe tips and donations](https://support.stripe.com/questions/requirements-for-accepting-tips-or-donations)

| Website environment variable | Value |
| --- | --- |
| `RSMM_STRIPE_PUBLISHABLE_KEY` | Stripe publishable key. Match its test or live mode to the server key. |
| `RSMM_STRIPE_SECRET_KEY` | Stripe server key, or a restricted key with Checkout Sessions write and Balance read access. Balance read lets the site total the year's receipts. |
| `RSMM_STRIPE_ORIGIN` | Exact website origin. Set it for staging and local tests. Defaults to `https://rsmm.me`. |
| `RSMM_STRIPE_BILLING_PORTAL_URL` | Stripe customer portal login link. Enable subscription cancellation in the portal before accepting monthly support. |
| `RSMM_STRIPE_CNY_ENABLED` | Set to `true` after enabling Alipay and WeChat Pay in Stripe. The minimum one-time contribution is ¥10. Existing `RSMM_STRIPE_CNY_AMOUNT` settings still enable these wallets at the new minimum. |
| `RSMM_STRIPE_PAYPAL` | Set to `true` to offer one-time USD contributions after connecting and testing PayPal in an eligible Stripe account. |
| `RSMM_FUNDING_SNAPSHOT` | Optional fallback: JSON with net USD cents received and an ISO reporting date. Used only when Stripe can't be read. |

The Vercel website project is `ravenswatch-mod-manager`. Build a preview with test credentials first. Verify card checkout, subscription cancellation, and wallet authorization and return on the preview. Have a mainland China player check the wallet options from a mainland connection before launching them. When verified, configure Production separately and deploy a fresh build. [Vercel environment variables](https://vercel.com/docs/environment-variables/managing-environment-variables) · [Stripe customer portal](https://docs.stripe.com/customer-management/activate-no-code-customer-portal)

Enable Apple Pay and Google Pay in Stripe and register each HTTPS checkout hostname, including `rsmm.me` and any staging hostname, under Payment Method Domains. Test Apple Pay in Safari with an eligible card in Apple Wallet, and test Google Pay on a supported browser or device. Stripe displays these options inside card checkout when the customer is eligible. Stripe's native PayPal integration is limited to eligible European Stripe accounts. The RSMM form currently offers PayPal, Alipay, and WeChat Pay for one-time contributions. [Stripe Apple Pay](https://docs.stripe.com/apple-pay?platform=web) · [Stripe Google Pay](https://docs.stripe.com/google-pay?platform=web) · [Stripe PayPal eligibility](https://docs.stripe.com/payments/paypal#paypal-business-locations)

## Update progress

The current annual goal is **US$292.15**, or about **US$24.35 per month**. It includes website and API hosting, the domain, and estimated file storage electricity.

Progress updates on its own. Every hour the site adds up this calendar year's Stripe balance activity: charges, minus fees, refunds and disputes. Payouts are left out. It converts the total to USD at the latest ECB rate from frankfurter.dev. This counts everything in the account, so the account must be used for RSMM only.

If Stripe or the rate service can't be reached, the site falls back to `RSMM_FUNDING_SNAPSHOT`, and without that to the initial **US$2.00** reported on December 5, 2026.

The desktop sidebar reads the same public snapshot from `/support/progress`. The card appears in the expanded sidebar when the website returns valid progress. Deploy the website endpoint before distributing the desktop change.

[Local supporter funding screenshots](pr-previews/supporter-funding/README.md)

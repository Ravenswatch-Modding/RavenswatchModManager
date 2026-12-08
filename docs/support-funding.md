# RSMM supporter funding

The Support page (rsmm.me/support) shows the annual hosting goal, a cost breakdown and a link to Ko-fi, where contributions are made. RSMM takes no payments itself.

Stripe card checkout was removed after Stripe closed the RSMM account on 2026-12-08. Don't add a payment provider back without a captcha and limits on attempts per checkout session.

## Update progress

The current annual goal is **US$292.15**, or about **US$24.35 per month**. It includes website and API hosting, the domain, and estimated file storage electricity. The budget lives in `apps/www/src/lib/funding.ts`.

The funding meter reads `RSMM_FUNDING_SNAPSHOT` in the website project: JSON with net USD cents received this calendar year and an ISO reporting date, for example `{"receivedCents":1500,"asOf":"2026-12-31"}`. Without it, or when the date is from an earlier year, the page shows the annual goal and "The first funding update is pending." Update it by hand from Ko-fi's totals and redeploy.

# RSMM supporter funding

RSMM does not take contributions. Neither the website nor the desktop app asks for them. The Support page (rsmm.me/support) lists the running costs, which live in `apps/www/src/lib/funding.ts`.

Stripe card checkout was removed after Stripe closed the RSMM account on 2026-12-08. Don't add a payment provider back without a captcha and limits on attempts per checkout session.

`/support/progress` returns `null`. Desktop apps up to 6.2.2 read it and hide their funding bar on that answer, so keep the route.

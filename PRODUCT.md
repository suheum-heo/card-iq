# CardIQ

CardIQ estimates which card earns the most on a purchase and how a year's spending could be allocated across a wallet. A statement comparison helps explain differences between modeled and recorded rewards.

## Choose a build

- [Try the walkthrough](https://suheum-heo.github.io/card-iq/?tour=1) with fictional purchases. The full demo runs Python and HiGHS in a browser worker. Saved wallets use tab session storage. Issuer checks are a dated snapshot.
- [Run locally](docs/guide.md) for persistent wallets, daily source monitoring and OR-Tools CP-SAT optimization. The single-user API has no authentication. Keep it bound to loopback.

Both builds share the Python rules engine. Estimates depend on merchant classification, card eligibility, dates and the point values you choose. Use the [validation report](validation/REPORT.md) to see which scenarios have public evidence.

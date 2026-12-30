# CardIQ public validation

Issuer review on December 30, 2026. All 67 test methods passed. The running local HTTP endpoint matched all 130 independently entered rate expectations on 30 cards. Each case is a $100 eligible purchase on October 12, 2026, with no prior cap usage. [Per-case results](results.csv) show native rewards. The [reference table](reference.py) is separate from the application catalog. A replay tests that snapshot offline and does not refresh issuer pages.

**Scope.** No private account data or posted rewards were used. This validates modeled rules and calculations. It cannot measure real-world merchant classification accuracy, fulfillment, issuer rounding or individual eligibility. Where no product-specific numerical example was found, the purchase amount and expected total are our arithmetic using the linked issuer rate. The annual fee checks use recurring fees, excluding introductory waivers. Redemption assumptions are not issuer guarantees.

## Issuer examples and calculator checks

| Independent comparison | Expected | CardIQ |
|---|---:|---:|
| [REI calculator](https://www.capitalone.com/credit-cards/rei/) default monthly $200 general and $1,300 REI, before separate membership rewards | $816 REI rewards per year | $816 |
| [U.S. Bank](https://www.usbank.com/credit-cards/altitude-connect-visa-signature-credit-card.html) monthly $100 prepaid portal, $200 travel, $500 gas, $300 dining and $400 other | 45,600 points per year | 45,600 |
| Same calculator, $300 monthly gas only | 14,400 | 14,400 |
| Same calculator, $400 monthly gas only | 16,800 | 16,800 |
| Same calculator, $100 monthly other only | 1,200 | 1,200 |
| [Bilt](https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview) $2,000 housing plus $1,500 everyday spend during March 28–April 27, applied to all three cards | 2,000 housing points | 2,000 |
| Bilt flexible option, $60 available for a $2,000 payment, all three cards | 2,000 housing points | 2,000 |
| Bilt Palladium, $500 eligible Rent Day spend | 1,000 extra points | 1,000 |
| [Chase Sapphire Preferred](https://www.chase.com/sapphire-cards/personal/preferred), 1,000 points transferred to World of Hyatt | 750 Hyatt points | 750 |
| [Capital One flat-rate example](https://www.capitalone.com/learn-grow/money-management/how-do-cash-back-credit-cards-work/), $1,000 at 1.5%, applied to four Quicksilver variants | $15 | $15 |
| [Capital One percentage example](https://www.capitalone.com/learn-grow/money-management/how-do-you-redeem-credit-card-rewards-and-points/), $100 at 3%, applied to three Savor variants | $3 | $3 |

The U.S. Bank inputs are synthetic and the yearly figures were read from the issuer's interactive calculator. The displayed potential bonus is conditional. With monthly purchases on the 12th starting January 1, the mixed case and $400 gas case meet the $1,000 threshold within 90 days. The other two do not. CardIQ separately tested and awarded 20,000 points only in the qualifying cases. The Capital One percentage examples demonstrate general math. They are not product-specific statements.

## Refunds and rounding

- [Bilt Card Offer Terms](https://www.bilt.com/terms/bilt-card-offer-terms) specify posting-cycle treatment of everyday returns, reversal at the original housing multiplier for prior cycles, and restoration of redeemed Bilt Cash for reversed flexible housing payments. Synthetic checks include a payment between sale and reversal and a same-day payment after restoration. Same-day events use input order. Housing calculations assume complete cycles and the selected option. Prior minimum awards require review.
- [Bilt Cash terms](https://www.bilt.com/terms/bilt-cash) govern original expiration and forfeiture. Synthetic checks cover returns on and after expiry, mixed awards, multiple partial returns, fractional-cent boundaries, explicit redemption elections, option transitions and balance conservation. Partial allocation is uncertain. Proportional mode rounds cumulative reversed points half up. Remaining-rent mode limits retained points to whole remaining housing dollars. Returning latest or earliest award slices first can change forfeiture. Everyday cash debits are supplied inputs, applied to the original expiry month under an explicit model assumption.
- [Freedom Unlimited](https://creditcards.chase.com/cash-back-credit-cards/freedom/unlimited) tracks cash back at 100 points per dollar of rewards. The statement checker accepts either denomination. Use the same unit for purchases, reversals and totals. The conversion does not establish a rounding rule. Per-row match counts, separate base and bonus rounding and separate sale and refund rounding are diagnostics.
- Gas cap and hotel credit cases test two assumptions about when availability returns. Neither mode transfers unused capacity across reset dates. The issuer may use a different treatment. The audit records the return date, original ID, refund ID and original-rate reversal before rounding. Housing reversals are compared at cycle level.

## Merchant and posting evidence

- [Visa merchant codes](https://www.visa.com/vcom-assets/content/dam/VCOM/download/merchants/visa-merchant-data-standards-manual.pdf), [Chase category definitions](https://www.chase.com/personal/credit-cards/rewards-category-faq) and [Capital One Savor exclusions](https://www.capitalone.com/credit-cards/savor/) inform the mapping. Store-number aliases are synthetic. A brand alone cannot establish a portal booking or online order.
- All 30 cards exercise three rounding conventions. Nine totals per report compare purchase, category and period rounding. These are sensitivity checks. Issuer-specific rounding remains unconfirmed. Linked refunds assume the original rate applies to remaining spend.
- [Bilt Cash](https://support.biltrewards.com/hc/en-us/articles/40132420650509-Bilt-Cash) supplies two published expiry examples. Synthetic tests check partial redemption, earliest expiry first and month-end availability. [Sapphire Preferred](https://www.chase.com/sapphire-cards/personal/preferred) supplies the Hyatt opening and transfer date cutoffs. Other transfer edges use snapshot ratios.

## Additional independent checks

- 90 seeded annual histories, with 48 purchases each, compare separate arithmetic with the simulator and optimizer at three point valuations. The dates avoid Rent Day. Bilt-specific behavior is checked separately.
- 16 portfolios of six purchases across three cards, limited to two active cards. All 189 valid assignments per portfolio were enumerated. Both the reported objective and the returned allocation attained the maximum.
- The [Chase](https://www.chase.com/sapphire-cards/personal/preferred) and [Bilt](https://support.biltrewards.com/hc/en-us/articles/19086448638989-Bilt-s-Transfer-Partners) checks cover all 24 configured edges, transfer increments and status minimums. [Capital One’s foreign fee policy](https://www.capitalone.com/learn-grow/money-management/no-foreign-transaction-fee-credit-card/) supports its zero-fee cases. Other estimated foreign fees remain outside this assurance.
- Synthetic exclusions, rounding, shared caps, opening dates, CSV signs and joins, anniversary resets, missing records and offers are tested separately. A hypothetical hotel purchase on Sapphire Preferred consumes $100 of statement credit and earns zero points on that portion.
- Two corrections resulted from this review. REI now reports store reward dollars, and eligible Capital One Entertainment portal spend uses 8% on the three Savor products. Ordinary eligible entertainment stays at 3%.

## Per-card evidence

Every row also has rate-derived checks. The final column contains observed, conditional spending offers. They can vary by channel and date. Each was tested one cent below its threshold, exactly at the threshold and outside its window. The first three use the catalog's stored offer. The remaining 20 use temporary copies of the cards and do not change recommendations. Only the main purchase-triggered award is tested. The United Quest case uses the linked channel. A dash indicates no offer test.

| Official product or comparison page | Additional benchmark or basis | Rate cases | Spend → award |
|---|---|---:|---|
| [Chase Sapphire Preferred](https://creditcards.chase.com/rewards-credit-cards/sapphire/preferred) | Hyatt transfer example | 8 | $5,000 → 75,000 points |
| [Chase Freedom Unlimited](https://creditcards.chase.com/cash-back-credit-cards/freedom/unlimited) | Published rates | 5 | $500 → 200 USD |
| [U.S. Bank Altitude Connect](https://www.usbank.com/credit-cards/altitude-connect-visa-signature-credit-card.html) | Bank calculator | 8 | $1,000 → 20,000 points |
| [Bilt Blue](https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview) | Bilt housing examples | 1 | — |
| [Capital One Venture X](https://www.capitalone.com/credit-cards/compare/) | Published rates | 4 | $4,000 → 75,000 miles |
| [Capital One Venture](https://www.capitalone.com/credit-cards/compare/) | Published rates | 3 | $4,000 → 75,000 miles |
| [Capital One VentureOne](https://www.capitalone.com/credit-cards/compare/) | Published rates | 3 | $500 → 20,000 miles |
| [Capital One Quicksilver](https://www.capitalone.com/credit-cards/compare/) | 1.5% illustration | 3 | $500 → 200 USD |
| [Capital One QuicksilverOne](https://www.capitalone.com/credit-cards/compare/) | 1.5% illustration | 3 | — |
| [Capital One Quicksilver Student](https://www.capitalone.com/credit-cards/compare/) | 1.5% illustration | 3 | $300 → 100 USD |
| [Capital One Quicksilver Secured](https://www.capitalone.com/credit-cards/compare/) | 1.5% illustration | 3 | — |
| [Capital One Savor](https://www.capitalone.com/credit-cards/compare/) | 3% illustration | 9 | $500 → 200 USD |
| [Capital One SavorOne](https://www.capitalone.com/credit-cards/compare/) | 3% illustration | 9 | — |
| [Capital One Savor Student](https://www.capitalone.com/credit-cards/compare/) | 3% illustration | 9 | $300 → 100 USD |
| [REI Co-op Mastercard](https://www.capitalone.com/credit-cards/rei/) | REI calculator | 2 | — |
| [Bilt Obsidian](https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview) | Bilt housing examples | 3 | — |
| [Bilt Palladium](https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview) | Bilt housing examples | 1 | — |
| [United Explorer](https://creditcards.chase.com/travel-credit-cards/united/united-explorer) | Published rates | 4 | $3,000 → 70,000 miles |
| [United Quest](https://creditcards.chase.com/travel-credit-cards/united/united-quest?iCELL=61FY) | Published rates | 5 | $4,000 → 80,000 miles |
| [United Club](https://creditcards.chase.com/travel-credit-cards/united/club-infinite) | Published rates | 4 | $5,000 → 90,000 miles |
| [Southwest Rapid Rewards Premier](https://creditcards.chase.com/travel-credit-cards/southwest/premier?iCELL=61FY) | Published rates | 4 | $1,500 → 55,000 points |
| [Southwest Rapid Rewards Priority](https://creditcards.chase.com/travel-credit-cards/southwest/priority) | Published rates | 4 | $2,000 → 60,000 points |
| [IHG One Rewards Premier Select](https://creditcards.chase.com/travel-credit-cards/ihg-rewards-club/premier-select) | Published rates | 4 | $4,000 → 150,000 points |
| [IHG One Rewards](https://creditcards.chase.com/travel-credit-cards/ihg-rewards-club/one-rewards) | Published rates | 5 | $2,000 → 80,000 points |
| [Marriott Bonvoy Bountiful](https://creditcards.chase.com/travel-credit-cards/marriott-bonvoy/bountiful) | Published rates | 4 | $4,000 → 85,000 points |
| [Marriott Bonvoy Bold](https://creditcards.chase.com/travel-credit-cards/marriott-bonvoy/bold) | Published rates | 4 | $1,000 → 45,000 points |
| [British Airways Visa Signature](https://creditcards.chase.com/travel-credit-cards/british-airways) | Published rates | 3 | $5,000 → 75,000 Avios |
| [Aer Lingus Visa Signature](https://creditcards.chase.com/travel-credit-cards/aer-lingus) | Published rates | 3 | $5,000 → 75,000 Avios |
| [Iberia Visa Signature](https://creditcards.chase.com/travel-credit-cards/iberia) | Published rates | 3 | $5,000 → 75,000 Avios |
| [Aeroplan Card](https://creditcards.chase.com/travel-credit-cards/aircanada/aeroplan) | Published rates | 6 | $3,000 → 60,000 points |

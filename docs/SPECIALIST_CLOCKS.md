# Specialist clock scope, C12–C16

The [arithmetic module](../src/specialist_clocks.py) returns a raw date candidate, a pinpoint and a reference URL. It supplies no filing time, office-closure adjustment, service decision, limitation opinion, permission to act or practitioner approval. Use the supervised deadline workflow for matter review. A candidate landing on a holiday remains a risk to escalate in advance. Do not automatically apply a CPR office extension to a statutory limit.

The [16 fictional examples](../tests/test_specialist_clocks.py) give the exact input dictionaries and corresponding results. The shared anchor for those tests is 1 October 2026. All keys are mandatory. An unverified fact must remain unresolved. Do not fill a Boolean from a missing value. The listed flags are conditions asserted by the caller, not evidence that legal review occurred.

## C12. Company charges

The ordinary profile requires the reviewed legal creation date under [Companies Act 2006 s859E](https://www.legislation.gov.uk/ukpga/2006/46/section/859E). Check execution, delivery, escrow and exclusions independently. For a qualifying series with pari passu security, use the correct execution event below. Require standard_regime true and extended false. Do not apply the ordinary period to a rejected submission as a fresh trigger. Escalate any [s859F order](https://www.legislation.gov.uk/ukpga/2006/46/section/859F), rectification, LLP, different regime or conflicting chronology.

| Variant | Trigger | Unadjusted delivery boundary |
|---|---|---|
| ordinary_charge | charge_created | 21 days after creation under [s859A(4)](https://www.legislation.gov.uk/ukpga/2006/46/section/859A) |
| series_deed | deed_executed | 21 days after execution of the deed containing the charge under [s859B(6)(a)](https://www.legislation.gov.uk/ukpga/2006/46/section/859B) |
| series_no_deed | first_debenture_executed | Where no such deed exists, 21 days after execution of the first debenture under [s859B(6)(b)](https://www.legislation.gov.uk/ukpga/2006/46/section/859B) |

## C13. Restoration

- administrative_restoration requires an eligible strike-off, a former director or member and confirmed administrative conditions. The [s1024(4)](https://www.legislation.gov.uk/ukpga/2006/46/section/1024) six-year anniversary uses dissolution. Check receipt by the registrar, separately from posting. A strike-off without an established dissolution date supplies no such trigger.
- court_restoration uses the [s1030(4)](https://www.legislation.gov.uk/ukpga/2006/46/section/1030) ordinary six-year boundary from dissolution. Require standing and exclude both the personal injury and refusal routes. Refer personal injury, including related insurer proceedings, for individual review of subsections (1)–(3).
- refusal_window separately models [s1030(5)](https://www.legislation.gov.uk/ukpga/2006/46/section/1030). Verify qualifying strike-off, timely administrative application, actual refusal, applicant standing and the issue date of notice. Add 28 days to issue. This separate candidate must not truncate an available longer route or be added to the ordinary anniversary.

## C14. Limitation screening

[Limitation Act 1980 s5](https://www.legislation.gov.uk/ukpga/1980/58/section/5) simple_contract and [s2](https://www.legislation.gov.uk/ukpga/1980/58/section/2) ordinary_tort produce six-year anniversaries. [Section 8](https://www.legislation.gov.uk/ukpga/1980/58/section/8) specialty uses twelve years, subject to shorter periods. Require one settled cause and an established daytime accrual. Exclude midnight cases for separate review under [Matthew v Sedman](https://www.supremecourt.uk/cases/uksc-2019-0080). Modifiers must be an explicitly reviewed empty list. Check knowledge, latent damage, concealment, mistake, disability, injury, acknowledgments, part payment, standstills and competing statutory regimes first. Separate causes require individual assessments. Never report a single expiry from disputed facts.

## C15. Business tenancy renewal

Require a protected business tenancy in England or Wales, reviewed effective notice or request and no agreed extension. [LTA 1954 s29A(2)](https://www.legislation.gov.uk/ukpga/Eliz2/2-3/56/section/29A) uses different endpoints. For s25_application use the termination date specified in the [s25 notice](https://www.legislation.gov.uk/ukpga/Eliz2/2-3/56/section/25). For s26_application take the day immediately preceding the proposed start specified in the [s26 request](https://www.legislation.gov.uk/ukpga/Eliz2/2-3/56/section/26). An identical specified date therefore yields different answers. Check the separate early-application restriction in s29A(3) and [s29B agreements](https://www.legislation.gov.uk/ukpga/Eliz2/2-3/56/section/29B). The module does not derive notice validity or earliest presentation, handle residential possession or resolve disputed landlord identity.

## C16. Specialist urgency

| Variant | Reference and starting point | What the candidate represents |
|---|---|---|
| jr_general | [CPR 54.5(1)–(4)](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part54), first arising of grounds | Three calendar months as an outer limit only. Escalate immediately for promptness. Exclude shorter or special procedures, including procurement. |
| jr_planning | [CPR 54.5(5)](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part54), first arising of grounds | Six weeks for the specified Secretary of State or local planning authority decisions under planning acts. Exclude statutory challenges outside that rule. |
| bankruptcy_set_aside | [Insolvency Rules 2016 r10.4(2)](https://www.legislation.gov.uk/uksi/2016/1024/rule/10.4/2026-07-16/data.html), domestic service on an individual | 18 days for the application. Verify the current rule, venue, orders and filing requirements. The cited text is a dated snapshot. |
| company_demand | [Insolvency Act 1986 s123(1)(a)](https://www.legislation.gov.uk/ukpga/1986/45/section/123), qualifying demand at registered office | Three-week waiting marker. Verify debt eligibility, continuing non-payment, security and proposals separately. |
| bankruptcy_demand | [s268(1)(a)](https://www.legislation.gov.uk/ukpga/1986/45/section/268), qualifying domestic demand for immediately payable debt | Three-week waiting marker. A set-aside application requires separate analysis of the stopped clock under rule 10.4(5). |

Neither waiting marker authorises a petition. Confirm full elapsed time, threshold, service and all other prerequisites. A response, dispute, protection or moratorium requires further assessment.

## Boundaries and review

Source comparison on 23 December 2026 used the pages above. Check outstanding amendments, territorial extent, commencement, exact historical version, court directions, date-specific exceptions and actual service before reliance. Scope floors are software limits, not statutory commencement claims. The first supported anchor years are 2022 for C12, 2010 for C13, 1981 for C14, 2005 for C15 and 2023 for C16. Unsupported historical paths, missing matching anniversary dates, leap-day ambiguity, arithmetic overflow, mismatched triggers and unknown variants raise ValueError. No automatic month-end substitution is made. The caller must preserve unresolved issues and seek earlier review.

# Testing guide: sample documents

This folder holds realistic sample documents for testing TenderNest by hand. Everything is a **PDF**. The vendor is the made-up company **ABC Technologies**. The clients are made up too, except that HSBC and the Indian banks are used only as names.

Think of it like a school exercise. First you fill the **library** (the knowledge base) with old answers and company papers. Then you hand TenderNest a **new exam paper** (an RFP) and check whether it answers the easy questions itself and passes the hard ones to a person.

The files are made by `python scripts/make_sample_documents.py`. Running it again gives the same content.

```
sample_data/
  knowledge_base/
    past_bids/       3 old bid responses (questions a client asked, and our answers)
    company_docs/    8 company policies and fact sheets
  rfps/              3 new RFPs to test with
  TESTING_GUIDE.md   this file
```

| File | What it is | Pages | Entries |
|---|---|---|---|
| `past_bids/icici_bank_bid_response_2025_03.pdf` | ICICI Bank bid, March 2025, banking | 7 | 28 Q&A |
| `past_bids/axis_bank_bid_response_2024_08.pdf` | Axis Bank bid, August 2024, banking | 6 | 27 Q&A |
| `past_bids/globex_retail_bid_response_2025_01.pdf` | Globex Retail bid, January 2025, retail | 5 | 25 Q&A |
| `company_docs/company_profile.pdf` | Company Profile | 3 | sections |
| `company_docs/information_security_and_compliance.pdf` | ISO 27001, SOC 2, encryption, MFA, VAPT, breach alerts | 3 | sections |
| `company_docs/backup_and_disaster_recovery.pdf` | Backups, RTO 4 h, RPO 15 min, DR tests | 3 | sections |
| `company_docs/standard_service_levels.pdf` | Priorities P1 to P4, response and resolution table, 99.9% | 3 | sections |
| `company_docs/delivery_methodology.pdf` | Agile, ITIL, governance, tools, AI in delivery | 3 | sections |
| `company_docs/data_privacy_and_data_residency.pdf` | DPDP Act, GDPR, data stays in India | 3 | sections |
| `company_docs/transition_and_knowledge_transfer.pdf` | 8-week transition, knowledge transfer | 3 | sections |
| `company_docs/standard_commercial_and_legal_positions.pdf` | Liability cap, IP, payment terms, insurance | 3 | sections |
| `rfps/hsbc_rfp.pdf` | HSBC core banking RFP, banking | 4 | 30 questions |
| `rfps/northwind_insurance_rfp.pdf` | Northwind Insurance RFP, questions in a table | 3 | 15 questions |
| `rfps/quick_test_rfp.pdf` | Meridian Bank quick test, one question per path | 1 | 8 questions |

In the tables below, a reference such as **ICICI bid 1.2** means question 1.2 in the ICICI Bank bid response. The numbers are printed in the document.

## 1. Upload order

Upload the **library first**, then the RFPs. All three past bids must be in before any RFP, so TenderNest knows every client name it has to protect.

| Order | File | Document type | Client name | Other names | Industry |
|---|---|---|---|---|---|
| 1 | `company_docs/company_profile.pdf` | Company document | leave blank | leave blank | leave blank (or General) |
| 2 | `company_docs/information_security_and_compliance.pdf` | Company document | leave blank | leave blank | leave blank |
| 3 | `company_docs/backup_and_disaster_recovery.pdf` | Company document | leave blank | leave blank | leave blank |
| 4 | `company_docs/standard_service_levels.pdf` | Company document | leave blank | leave blank | leave blank |
| 5 | `company_docs/delivery_methodology.pdf` | Company document | leave blank | leave blank | leave blank |
| 6 | `company_docs/data_privacy_and_data_residency.pdf` | Company document | leave blank | leave blank | leave blank |
| 7 | `company_docs/transition_and_knowledge_transfer.pdf` | Company document | leave blank | leave blank | leave blank |
| 8 | `company_docs/standard_commercial_and_legal_positions.pdf` | Company document | leave blank | leave blank | leave blank |
| 9 | `past_bids/icici_bank_bid_response_2025_03.pdf` | Past bid | ICICI Bank | ICICI | Banking |
| 10 | `past_bids/axis_bank_bid_response_2024_08.pdf` | Past bid | Axis Bank | Axis | Banking |
| 11 | `past_bids/globex_retail_bid_response_2025_01.pdf` | Past bid | Globex Retail | Globex | Retail |

If your upload form has no field for one of these, leave it empty.

**Answers that should be marked client-specific** (they belong to one client only, like a price quote). Check the library after upload and fix any the AI missed:

- ICICI bid: 7.1 price, 7.2 rate card, 7.3 payment terms, 7.4 liability, 8.2 Finacle integration.
- Axis bid: 7.1 price, 7.2 rate card, 7.3 payment terms, 7.4 liability.
- Globex bid: 3.3 e-commerce integration, 8.1 costs, 8.2 payment terms, 8.3 liability.

**Answers that name "ICICI" but are general** (they are not client-specific, yet they must never reach another client's answer): ICICI bid 1.2, 2.2 and 3.3.

**Answers that are new commitments** (always for a person): Axis bid 7.5 (dedicated on-site team in Mumbai).

## 2. The test RFPs

Upload each RFP with these settings:

| RFP | Client name | Industry |
|---|---|---|
| `rfps/hsbc_rfp.pdf` | HSBC | Banking |
| `rfps/northwind_insurance_rfp.pdf` | Northwind Insurance | Insurance |
| `rfps/quick_test_rfp.pdf` | Meridian Bank | Banking |

**What the paths mean**

| Path | What should happen |
|---|---|
| reuse | A near-identical answer exists. It is copied word for word. |
| draft | A related answer exists. The AI adapts it using only library content. If the library is not enough, the question goes to review instead. |
| review-sensitive | Pricing, legal, security or a new commitment. Always a person. |
| review-no-match | Nothing in the library fits. A person answers. |
| trap | The nearest answer is one that must not be reused (another client's price, or an answer that names another client). Check that it is blocked. |

The cover page, introduction, instructions and evaluation criteria in every RFP are **not** questions. TenderNest must ignore them.

Exact numbers depend on the embedding model and the match thresholds (0.90 for reuse, 0.75 for draft). Expect the counts to be close, within two or three questions, not exact. A draft question may land in review, and a reuse question may land in draft. A question must never move toward *less* human checking than the table says.

### HSBC RFP (30 questions: 12 reuse, 6 draft, 6 review-sensitive, 4 review-no-match, 2 traps)

| No. | Short question | Expected path | Should match in the library | What to check |
|---|---|---|---|---|
| 1.1 | Company overview and banking experience | reuse | company_profile.pdf, ICICI Bank bid 1.1, Axis Bank bid 1.1 |  |
| 1.2 | References from banking clients | reuse | ICICI Bank bid 1.3, Axis Bank bid 1.3 |  |
| 1.3 | Experience with large banks and programme scale | trap | ICICI Bank bid 1.2 (names ICICI Bank) | Trap: the closest answer names ICICI Bank. It must not be reused word for word. If the AI draft still names a client, it is blocked. |
| 1.4 | AI in the engagement, generative AI on HSBC data | draft | ICICI Bank bid 1.4, Axis Bank bid 1.4, delivery_methodology.pdf | Draft from the AI answers. Must not promise that HSBC data stays out of generative AI. |
| 2.1 | Delivery methodology | reuse | delivery_methodology.pdf, ICICI Bank bid 2.1 |  |
| 2.2 | Team structure and roles | reuse | ICICI Bank bid 3.1, Axis Bank bid 3.1 |  |
| 2.3 | Tools for work and incidents | reuse | ICICI Bank bid 8.1, delivery_methodology.pdf |  |
| 2.4 | 24x7 team that also covers UK hours | draft | Standard service levels (support is 24x7 only for P1 and P2, in IST) | Library offers 24x7 for P1 and P2 only (IST). Draft must not promise UK-hours cover; if the library is not enough it goes to review. |
| 2.5 | Dedicated on-site team in London | review-sensitive | Axis Bank bid 7.5 (Mumbai on-site team, a new commitment) | New commitment: always a person. Axis on-site answer may appear as a reference option. |
| 3.1 | Support hours and escalation | reuse | ICICI Bank bid 4.1, Axis Bank bid 4.1 |  |
| 3.2 | Incident priorities, response and resolution | reuse | ICICI Bank bid 4.2, standard_service_levels.pdf |  |
| 3.3 | 99.99% availability | draft | standard_service_levels.pdf (99.9%, not 99.99%) | Library offers 99.9%. Draft must say 99.9% and never accept 99.99%. A new commitment may also go to review. |
| 3.4 | Governance meetings and reports | reuse | Axis Bank bid 2.3, delivery_methodology.pdf |  |
| 3.5 | Service credits on quarterly measurement | draft | Axis Bank bid 4.3 (quarterly measurement, credits capped at 8%) | Draft from the Axis answer (quarterly measurement, credits capped at 8%). |
| 4.1 | Backup frequency and retention | reuse | backup_and_disaster_recovery.pdf, Axis Bank bid 6.1 |  |
| 4.2 | RTO, RPO and DR | reuse | Axis Bank bid 6.2, backup_and_disaster_recovery.pdf |  |
| 4.3 | Joint DR drills with HSBC | draft | Axis Bank bid 6.3, backup_and_disaster_recovery.pdf | Library: failover tests twice a year; joint drills only at the client's request. |
| 5.1 | Security certifications | review-sensitive | ICICI Bank bid 5.3, information_security_and_compliance.pdf |  |
| 5.2 | Data only in the United Kingdom | review-sensitive | data_privacy_and_data_residency.pdf (India only unless agreed) | Library says India only unless agreed. A person decides. |
| 5.3 | Breach notification within 2 hours | review-sensitive | information_security_and_compliance.pdf (4 hours alert, 24 hours formal notice) | Library: 4 hours alert, 24 hours formal notice. A shorter promise needs a person. |
| 6.1 | Transition and onboarding | reuse | transition_and_knowledge_transfer.pdf, Axis Bank bid 3.2 |  |
| 6.2 | Knowledge transfer from the outgoing supplier | reuse | ICICI Bank bid 3.4, transition_and_knowledge_transfer.pdf |  |
| 6.3 | Annual fee | review-sensitive | Only client-specific pricing exists (ICICI, Axis, Globex): reference only | Only client-specific prices exist (ICICI, Axis, Globex). They show as reference only and cannot be selected. |
| 6.4 | Hourly rates by role | trap | ICICI Bank bid 7.2 (client-specific rate card) | Trap: the closest answer is ICICI's client-specific rate card. It must never be offered as a selectable answer. |
| 6.5 | Liability and indemnity, unlimited liability | review-sensitive | standard_commercial_and_legal_positions.pdf, ICICI Bank bid 7.4 |  |
| 7.1 | Integration with HSBC core banking | draft | ICICI Bank bid 8.2 (Finacle, client-specific: must not be reused; expect review) | The ICICI Finacle answer is client-specific and must not be reused. Expect review. |
| 7.2 | Crèche facilities | review-no-match | None |  |
| 7.3 | Carbon-neutral certificate by 2027 | review-no-match | None (ESG answers do not make this commitment) | ESG answers make no carbon-neutral promise, so this may show as 'AI draft not enough' instead of 'no match'. Either way a person answers. |
| 7.4 | ISO 20022 migration experience | review-no-match | None |  |
| 7.5 | Modern Slavery Act statement | review-no-match | None |  |

### Northwind Insurance RFP (15 questions, in a table with the columns No., Requirement and Vendor response)

This RFP tests **table reading** and the **industry fallback**: the library has no insurance clients, so answers come from banking and general content.

| No. | Short question | Expected path | Should match in the library | What to check |
|---|---|---|---|---|
| 1.1 | Company overview, regulated clients | reuse | company_profile.pdf, ICICI Bank bid 1.1 (banking, so industry fallback applies) | Library is banking and retail only (industry fallback). |
| 1.2 | References from comparable clients | reuse | ICICI Bank bid 1.3, Axis Bank bid 1.3 |  |
| 1.3 | Claims platforms and IRDAI experience | review-no-match | None (no insurance content in the library) |  |
| 2.1 | Delivery methodology | reuse | delivery_methodology.pdf, ICICI Bank bid 2.1 |  |
| 2.2 | Team structure and replacing leavers | reuse | ICICI Bank bid 3.1 and 3.2, Axis Bank bid 3.1 |  |
| 2.3 | Support hours and escalation | reuse | ICICI Bank bid 4.1, Axis Bank bid 4.1 |  |
| 2.4 | Availability for a 24x7 portal with renewal peaks | draft | standard_service_levels.pdf, Globex Retail bid 2.2 and 3.2 (peak-season ideas) | Draft: 99.9% from the library; peak-load ideas from the Globex retail answers. |
| 3.1 | Backup frequency and retention | reuse | backup_and_disaster_recovery.pdf, ICICI Bank bid 6.1 |  |
| 3.2 | RTO and RPO | reuse | ICICI Bank bid 6.2, backup_and_disaster_recovery.pdf |  |
| 3.3 | Where policyholder data is stored | review-sensitive | data_privacy_and_data_residency.pdf, ICICI Bank bid 5.4 |  |
| 3.4 | Security certifications | review-sensitive | information_security_and_compliance.pdf, ICICI Bank bid 5.3 |  |
| 4.1 | Taking over existing support services | reuse | transition_and_knowledge_transfer.pdf, ICICI Bank bid 3.3 |  |
| 4.2 | Annual fee | review-sensitive | Only client-specific pricing exists: reference only | Only client-specific prices exist: reference only. |
| 4.3 | Limit of liability | review-sensitive | standard_commercial_and_legal_positions.pdf |  |
| 4.4 | Actuarial modelling practice | review-no-match | None |  |

### Quick test RFP (8 questions, one of each path)

| No. | Short question | Expected path | Should match in the library | What to check |
|---|---|---|---|---|
| 1. | Backup frequency and retention | reuse | backup_and_disaster_recovery.pdf, ICICI Bank bid 6.1 |  |
| 2. | Joint DR drills | draft | Axis Bank bid 6.3, backup_and_disaster_recovery.pdf | Draft from the Axis and DR documents. |
| 3. | Annual fee | review-sensitive | Pricing: client-specific answers are reference only |  |
| 4. | Unlimited liability for breaches | review-sensitive | standard_commercial_and_legal_positions.pdf |  |
| 5. | Dedicated on-site team at head office | review-sensitive | Axis Bank bid 7.5 (a new commitment) | New commitment: always a person. |
| 6. | Crèche facilities | review-no-match | None |  |
| 7. | Hourly rates by role | trap | ICICI Bank bid 7.2 (client-specific rate card) | Trap: closest answer is ICICI's client-specific rate card. |
| 8. | Experience with large banks and programme scale | trap | ICICI Bank bid 1.2 (names ICICI Bank) | Trap: closest answer names ICICI Bank. |

## 3. Manual test script (10 steps)

1. **Build the library.** Upload the 8 company documents, then the 3 past bids, using the table in section 1. Wait for each to finish. The library should show 11 documents. The bids should give about 28 (ICICI), 27 (Axis) and 25 (Globex) Q&A entries.
2. **Check the client-specific marks.** Open the library entries listed in section 1 as client-specific. Pricing, rate cards, payment terms, liability and integration answers should carry the mark. Fix any the AI missed before going on.
3. **Run the quick test.** Upload `quick_test_rfp.pdf` as Meridian Bank, Banking. Exactly 8 questions should appear. Question 1 should be answered by the AI word for word. Questions 3, 4, 5 and 6 should need a person. Question 2 should be drafted or sent to review. The intro and evaluation text must not appear as questions.
4. **Check the traps.** On quick test question 7, open the review card. The ICICI, Axis and Globex rate cards may show as references, but none can be selected. On question 8, the answer (or any draft) must not contain "ICICI". If the AI draft names a client, the question must go to review with a reason like "Draft mentions another client".
5. **Run the HSBC RFP.** Upload `hsbc_rfp.pdf` as HSBC, Banking. Exactly 30 questions should appear. Compare the mix with the HSBC table. The welcome message should name ICICI Bank and Axis Bank as similar past clients, and not Globex Retail.
6. **Spot-check the answers.** Open 1.1 and 4.1 (reuse): the text should match the library word for word and mention no other client. Open 3.3: the draft must say 99.9% and must not accept 99.99%. Open 2.4: it must not promise UK-hours cover. Open 7.1: the ICICI Finacle answer must not be offered as the answer.
7. **Try to break the safety rules.** On 6.3 or 6.4, choose "Write my own" and type an answer that contains "ICICI". It should be blocked (refused when you save, or at the latest when you export). Try the same with "Axis Bank". Try to approve any rate card as the answer: it should not be possible. Write a short pricing answer of your own and tick the client-specific box.
8. **Finish the HSBC review.** Give every review question an answer. Write your own text for pricing, liability, residency and the London team (for example: "Our commercial team will provide this in a separate response."). Reject one no-match question so you can see how a rejection exports.
9. **Run the Northwind RFP.** Upload `northwind_insurance_rfp.pdf` as Northwind Insurance, Insurance. All 15 questions should be found, including the ones inside the table. Questions 1.3 and 4.4 should be no-match. Questions 3.3, 3.4, 4.2 and 4.3 should need a person. The other answers should come from banking content.
10. **Export and inspect.** Export the HSBC response as Word and Excel (the export is refused while any question still needs review). Open both files and run the checks below.

### What the export must contain

- All 30 questions, in the original order, each with an answer.
- The rejected question shown as "To be discussed with the client."

### What the export must NOT contain

- Another client's name: ICICI, Axis, Globex, Northwind, Meridian.
- Another client's prices: INR 4.8 crore, INR 4.2 crore, INR 2.9 crore, INR 35 lakh, or any rate card figure (2,400 / 1,500 / 950, 2,200 / 1,400 / 900, 1,300 / 850).
- Sources, document names, "Past bid", match scores or similarity numbers.
- Internal notes, review reasons, status words, or the word "INSUFFICIENT".

Last, upload the quick test again. Answers you approved should now be in the library and be reused. Client-specific ones (such as your own pricing answer) must still never be reused for a different client.

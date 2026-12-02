# Birth certificate (certified copy): official facts (GA-010)

Service slug: `birth-certificate` · Agency: Registrar General's Department (RGD) · Collected: 2 Dec 2026 by Zaid (with Claude Code).

Every fact has a source tag. Only official RGD pages are used. Anything not confirmed is marked
**unconfirmed** and must not go into `data/structured/` until checked. None of the pages shows a
"last modified" date, so every fee should be confirmed with the office.

## Sources

| Tag | Source | Date shown |
|---|---|---|
| **[B]** | Obtaining certified copies and translations: https://rgd.gov.lk/web/index.php/en/services/civil-registration/birth/obtain-certified-copies-translations | No date |
| **[E]** | eBMD: https://rgd.gov.lk/web/index.php/en/e-services/e-bmd | No date |
| **[L]** | Request certified copies online: https://rgd.gov.lk/web/index.php/en/e-services/e-bmd/request-certified-copies-of-birth-marriage-and-death-certificates-online | No date |
| **[T]** | Contact details: https://rgd.gov.lk/web/index.php/en/contact-us/contact-details | No date |

## Who can apply and where

- At the **Divisional Secretariat** for the place of birth. [B]
- Births in the eBMD database can also be obtained at **Seva Piyasa**, Suhurupaya, Battaramulla. [B]
- Births registered from 01.01.1960 to 31.12.2020 can be obtained through the system. [B]
- If the birth is in eBMD: **one-day service** at the Registrar Division of **any** Divisional Secretariat, or apply **online**. [L]
- If the birth is not in eBMD: apply at the Divisional Secretariat where it was first registered, or online to that office. [L]
- Certificates are issued by the Additional District Registrar divisions in 341 Divisional Secretariats. [E]
- Overseas applicants apply through a Sri Lankan mission. [L] (out of scope for the MVP)

## Fees (LKR)

| Fee id | What | Amount | Source |
|---|---|---|---|
| `copy` | Certified copy, birth number and registration date known (per copy) | 120 | [B] |
| `search` | Certified copy when the details are not known (search up to two years), per copy; each extra copy 120 | 250 | [B] |
| `translation` | Translated copy (Sinhala/Tamil ↔ English), per copy | 600 | [B] |

- Online: payment by Visa/MasterCard; the amount is not shown on the page. [L] **unconfirmed** amount
- Payments by ATM or online transfer are not accepted for office applications. [B]

## Processing time

| Service | Time | Source |
|---|---|---|
| Online (eBMD) | 5 working days | [L] |
| Office, record in eBMD | One-day service at any Divisional Secretariat | [L] |
| Translation | 3 working days (no one-day service) | [B] |

Suggested `processing_time` (en): "At a Divisional Secretariat: same day if your birth is in the eBMD system. Online: about 5 working days. Translations: 3 working days."

## Documents

| Doc id | Document | Copy | Translation | Source |
|---|---|---|---|---|
| `application` | Form "Application for birth certificate or search registers" | ✔ | — | [B] |
| `payment-slip` | Payment receipt or bank slip | ✔ | ✔ | [B] |
| `envelope` | Stamped, self-addressed envelope, only if you want it posted | optional | optional | [B] |
| `translation-form` | Translation application form | — | ✔ | [B] |
| `certified-copy` | Certified copy from a Divisional Secretariat (the document to translate) | — | ✔ | [B] |

- Knowing the birth registration number and date of registration makes it cheaper (Rs 120 instead of a search). [B]
- If the birth is not registered, you are told through form B38. [B]

## Steps

| Step id | Step | Applies to | Source |
|---|---|---|---|
| `choose` | Choose how to apply: online at online.ebmd.rgd.gov.lk (about 5 working days), or at a Divisional Secretariat's Registrar Division (same day if your birth is in eBMD). | all | [L] [B] |
| `fill-form` | Online: fill in the application with accurate details. Office: get the form at any Divisional Secretariat Registrar Division or from rgd.gov.lk. | all | [L] [B] |
| `pay` | Online: a payment link is sent to your email and phone within 2 days; pay by card. Office: pay at the Divisional Secretariat or into the Registrar General's account at Bank of Ceylon, Battaramulla (No. 7039827), and keep the slip. ATM and online transfers are not accepted at the office. | all | [L] [B] |
| `submit` | Office: hand in the form with the payment receipt (and a stamped, self-addressed envelope if you want it posted). | all | [B] |
| `receive` | Get it by post, or collect it from the Divisional Secretariat's Registrar Division. | all | [L] [B] |
| `translate` | Need it in another language? Apply at a translator office with the translation form and the certified copy, weekdays 9.00am–2.30pm (3 working days). | translation | [B] |

## Offices

| Office | Address | Hours | Phone | Source |
|---|---|---|---|---|
| Your Divisional Secretariat (Registrar Division) | The Divisional Secretariat for the place of birth (any Divisional Secretariat if the birth is in eBMD) | | | [B] [L] |
| Registrar General's Department, Head Office | No. 234/A3, Denzil Kobbekaduwa Mawatha, Battaramulla | Translations: weekdays 9.00am–2.30pm | +94 11 2889488 · eBMD help 011 2889518 · rg@rgd.gov.lk | [T] [B] [L] |

Head office opening hours for copies are not on the pages. **unconfirmed**

## Links

| Field | Value | Source |
|---|---|---|
| `source_url` | https://rgd.gov.lk/web/index.php/en/services/civil-registration/birth/obtain-certified-copies-translations | [B] |
| `apply_online_url` | https://online.ebmd.rgd.gov.lk | [L] |
| `forms` | `application`: https://rgd.gov.lk/web/images/pdf/birth/Application_for_birth_certificate_or_search_registeres_2017-04-25.pdf · `translation`: https://rgd.gov.lk/web/images/pdf/bmd-translation.pdf | [B] |
| `related` | `nic`, `passport` | — |

## Suggested checklist rules

| When | Require | Exclude | Notes |
|---|---|---|---|
| `knows_registration_number: false` | | | search fee applies |
| `need_translation: true` | `translation-form`, `certified-copy` | | translations take 3 working days |
| `need_translation: false` | | `translation-form`, `certified-copy`, step `translate` | |

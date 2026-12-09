# National Identity Card: official facts (GA-010)

Service slug: `nic` · Agency: Department for Registration of Persons (DRP) · Collected: 2 Dec 2026 by Zaid (with Claude Code).

Every fact has a source tag. Only official DRP pages are used. Anything not confirmed is marked
**unconfirmed** and must not go into `data/structured/` until checked.

## Sources

| Tag | Source | Date shown |
|---|---|---|
| **[N]** | Obtaining the NIC (service page): https://drp.gov.lk/en/normal.php | Footer "Last update 02 December 2026" |
| **[Q]** | FAQ: https://drp.gov.lk/en/faq.php | Footer "Last update 02 December 2026" |
| **[R]** | Notice on revision of fees (PDF): https://drp.gov.lk/en/assets/downloads/fees-english.pdf | Fees in effect from 01.11.2022 |
| **[I]** | ICAO photographs: https://drp.gov.lk/en/icao.php | Footer "Last update 02 December 2026" |
| **[D]** | One-day service branch: https://drp.gov.lk/en/oneday_branch.php | Footer "Last update 02 December 2026" |
| **[C]** | Contact us: https://drp.gov.lk/en/contact.php | Footer "Last update 02 December 2026" |
| **[W]** | Downloads (forms): https://drp.gov.lk/en/downloads.php | Footer "Last update 02 December 2026" |

## Who can apply

- Every Sri Lankan citizen who is 15 or older must apply for an NIC. [N]
- The application is certified by a **certifying officer**: [N]
  - school applicants: the school Principal (or Parivenadhipathi);
  - estate residents: the Estate Superintendent;
  - everyone else: the Grama Niladhari of the area where you live. The Divisional Secretary must counter-sign.
- **Lost NIC:** report it to the nearest police station first, then apply for a duplicate. [N]
- **Change (amendment):** apply when the card is damaged or unreadable, or when your details have changed or are wrong. [N]
- Dual citizens (section 19(2)) get a new NIC number; 19(3) holders keep their number. [N] (out of scope for the MVP checklist)

## Fees (LKR)

| Fee id | What | Amount | Source |
|---|---|---|---|
| `first` | First NIC | 200 | [R] |
| `amended` | Amended copy (changed details, damaged card) | 500 | [R] |
| `lost` | Duplicate of a lost NIC | 1,000 | [R] |
| `one-day` | One-day service, on top of the application fee | 2,000 | [R] [N] |
| `post` | Registered post (lost or amended card, normal service) | 120 | [N] |
| `late` | Fine for not applying within a year of turning 15 | 2,500 | [N] |
| `translation` | English translation of an NIC | 2,000 | [R] |
| `studio-photo` | Highest fee a studio may charge for the NIC photo (gazette, 18 Dec 2023) | 400 | [I] |

## Processing time

| Service | Time | Source |
|---|---|---|
| Normal | Card is posted to your home address within 3 months of handing in the application | [Q] |
| One-day | Card ready within 3 hours of handing in the application | [Q] |
| One-day service locations | Head office, Battaramulla (9th floor) and the Galle (Southern) provincial office | [N] [D] |

Suggested `processing_time` (en): "Normal: posted to you within about 3 months. One-day service: within about 3 hours, at the head office in Battaramulla or the Galle provincial office."

## Documents

| Doc id | Document | First | Lost | Change | Source |
|---|---|---|---|---|---|
| `application` | Application form DRP/1,7,8, filled in and certified | ✔ | ✔ | ✔ | [N] [W] |
| `birth-cert` | Birth certificate, or an extract certified by the Additional District Registrar | ✔ | ✔ | ✔ | [N] |
| `photo-slip` | Photo Reference Slip from a DRP-registered photo studio (ICAO photo, taken within 6 months) | ✔ | ✔ | ✔ | [N] [I] |
| `fee-receipt` | Receipt for the fee | ✔ | ✔ | ✔ | [N] |
| `police-complaint` | Original police complaint about the lost NIC | — | ✔ | — | [N] |
| `old-nic` | The NIC you used before | — | — | ✔ | [N] |

- One-day service: bring the **originals** of all documents. [N]
- No birth certificate: a probable-age certificate or the result of a search of the registers, with a supporting document. [N]
- Buddhist monks need the Samanera/Upasampada certificate from the Department of Buddhist Affairs; clergy of other religions need certificates from the relevant departments. [N]

## Steps

| Step id | Step | Applies to | Source |
|---|---|---|---|
| `photo` | Get your photo taken at a DRP-registered photo studio. The studio enters the ICAO-standard photo into the DRP system and gives you a **Photo Reference Slip**. The photo is valid for 6 months. | all | [I] |
| `fill-form` | Fill in application form DRP/1,7,8. | all | [N] [W] |
| `certify` | Have it certified by your certifying officer: the Grama Niladhari (then counter-signed by the Divisional Secretary), your school Principal, or the Estate Superintendent. | all | [N] |
| `pay` | Pay the fee. Normal service: pay through the certifying officer. One-day service: pay at the one-day counter (Terminal D, 9th floor, head office). | all | [N] [D] |
| `submit` | Normal service: hand in the application through the certifying officer; it reaches DRP through the District Secretariat's ID card division. One-day service: after GN and DS attestation, go to Terminal D, 9th floor, head office, 7.30am–12.30pm, with the original documents. | all | [N] [D] |
| `collect` | Normal service: the card is posted to your home address. One-day service: wait at Terminal C; when the SMS says the card is ready, collect it at Terminal A. | all | [Q] [D] |

## Offices

| Office | Address | Hours | Phone | Source |
|---|---|---|---|---|
| Head office | Department for Registration of Persons, Suhurupaya, Sri Subuthipura Road, Battaramulla | One-day service: 7.30am–12.30pm at Terminal D, 9th floor. Phone enquiries: 8.30am–4.15pm weekdays | NIC details (011) 5226126 · other (011) 5226100 · email info@drp.lk | [N] [C] [R] |
| Southern provincial office, Galle | Galle (street address not on the page) | Also offers the one-day service | 091 2228348 | [C] [N] |
| Other provincial offices | Kurunegala 037 222 4337 · Batticaloa 065 222 9449 · Vavuniya 024 222 7201 | | | [C] |

## Links

| Field | Value | Source |
|---|---|---|
| `source_url` | https://drp.gov.lk/en/normal.php | [N] |
| `forms` | `drp-1-7-8`: Application for a National Identity Card, https://drp.gov.lk/en/assets/formats/application.pdf | [W] |
| `related` | `birth-certificate`, `passport` | — |

## Suggested checklist rules

| When | Require | Exclude | Notes |
|---|---|---|---|
| `application_type: first` | | `police-complaint`, `old-nic` | apply by 16 (late fine) |
| `application_type: lost` | `police-complaint` | `old-nic` | report to police first |
| `application_type: change` | `old-nic` | `police-complaint` | |
| `one_day: true` | | | one-day: where, when, bring originals, extra Rs 2,000 |

## Open points (not used in the data)

- The FAQ says the process has "16 steps" but does not list them. [Q]
- The one-day branch contact person differs between [D] and [C]; we only publish the branch phone numbers.
- Provincial office street addresses are only on map links; we don't publish addresses we can't read. **unconfirmed**

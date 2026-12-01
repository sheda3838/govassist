# Passport: official facts (GA-010)

Service slug: `passport` · Agency: Department of Immigration and Emigration (DIE) · Collected: 1 Dec 2026 by Murad.

Every fact has a source tag. Only official sources are used for facts; anything else is marked
**unconfirmed** and must not go into `data/structured/` until checked.

## Sources

| Tag | Source | Date shown |
|---|---|---|
| **[P]** | Passports page: https://www.immigration.gov.lk/pages_e.php?id=7 | Footer "Last Update: 2026-11-30" |
| **[F]** | Fees and documents (ordinary passports): https://immigration.gov.lk/pages_e.php?id=8 | Footer "Last Update: 2026-11-30" |
| **[A]** | Alterations: https://www.immigration.gov.lk/pages_e.php?id=10 | Footer "Last Update: 2026-11-30" |
| **[O]** | Online application instructions, local applicants (PDF): https://immigration.gov.lk/content/files/guidelines/Instructions%20for%20Online%20TD%20-%20Local%20Applicants%20-english_3.pdf | PDF created 2024-11-01 |
| **[K]** | Application form K-35A (PDF): http://www.immigration.gov.lk/content/files/applications/passport_application.pdf | — |
| [M] | Regional office list on a Sri Lanka mission site (not DIE): https://www.slhcpakistan.org/services/regional-offices-of-the-department-of-immigration-and-emigration/ | Undated, **unconfirmed** |

## Who can apply

- Sri Lankan citizens "by descent or by registration". [P]
- Under 16 is a **minor**. [F] Children are no longer added to a parent's passport; each child gets a separate passport. [P]
- Validity: adults 10 years; minors 3 or 10 years, as the parents request. [P]
- **Online route** only if: 16 or over on the date you apply, citizen living in Sri Lanka, own mobile number + email,
  not blacklisted or under a travel ban, NIC number not completely changed. Not for official/diplomatic passports. [O]
  Otherwise apply in person at the head office or a regional office. [O]

## Fees (LKR)

| Fee id | What | Normal | Urgent / one-day | Source |
|---|---|---|---|---|
| `adult` | All-countries passport (16+) | 10,000 | 20,000 | [F] |
| `minor-3y` | Minor (under 16), 3-year validity | 3,000 | 9,000 | [F] |
| `minor-10y` | Minor (under 16), 10-year validity | 10,000 | 20,000 | [F] |
| `lost-1y` | Lost-passport fine, lost within 1 year of issue (on top of the passport fee; only if the lost passport was still valid) | 20,000 | | [F] |
| `lost-later` | Lost-passport fine, lost after 1 year | 15,000 | | [F] |
| `alteration` | Any alteration (e.g. name change after marriage, add NIC number) | 1,200 | | [A] |
| `ds-photo` | Photo taken at a Divisional Secretariat DRP unit (online route) | 350 | | [O] |

⚠ **Conflict:** the online-application PDF says urgent is **15,000** and ready **3 days after
fingerprints** [O]; the website (updated 30 Nov 2026) says urgent is **20,000**, **same day** [F].
**Use [F]** (newer) and have the assistant say "check the fee on immigration.gov.lk before paying".

## Processing time

| Service | Time | Source |
|---|---|---|
| Normal | 30 working days | [F] |
| Urgent / one-day (office) | Same day | [F] |
| One-day service | **Only at the head office** (Battaramulla) | [P] |
| Online, normal | Issued 30 days after fingerprints; sent by registered post (free) | [O] |
| Online, urgent | Issued 3 days after fingerprints; sent by courier (free) | [O] |
| Alterations | 1 hour 30 minutes | [A] |

Suggested `processing_time` (en): "Normal: about 30 working days. One-day service: same day, head office only."

## Documents

Bring **originals and a photocopy** of each. [F] [A]

| Doc id | Document | Adult, first time | Adult, renewal | Under 16 | Source |
|---|---|---|---|---|---|
| `studio-ack` | Photo studio acknowledgement (or its number, online) | ✔ | ✔ | ✔ | [P] [F] [O] |
| `birth-cert` | Applicant's birth certificate | ✔ | ✔ | ✔ | [F] [O] |
| `nic` | Applicant's National Identity Card | ✔ | ✔ | — | [F] [O] |
| `old-passport` | Current/previous passport (+ copy of bio-data page) | — | ✔ | if any | [F] [O] |
| `marriage-cert` | Marriage certificate, if the name changed after marriage | if applicable | if applicable | — | [F] [O] |
| `parent-passport` | Parents' passports (copy of data page and child page) | — | — | ✔ | [F] |
| `parent-nic` | Parents' NICs, **only if parents have no passports** | — | — | if needed | [F] |
| `consent-letter` | Letter of consent from parents or legal guardian | — | — | ✔ | [F] |

Special cases (not in the MVP checklist; the assistant should point to [F]):
- **Lost passport:** original police complaint showing the lost passport number; if lost abroad, the travel document used to return. You must go to the head office or a regional office (not online). [F] [O]
- **Born abroad:** consular birth certificate and citizenship registration certificate. [F]
- **Adopted child:** certificate of adoption, court order and a letter from the Commissioner of Probation and Child Care. [F]
- **Parents abroad:** consent letter and parents' passport copies certified by the Sri Lankan mission. [F]
- **Dual citizens:** dual citizenship certificate, foreign passport, NIC, birth certificate. [F]
- Some professions need educational/service certificates; Buddhist priests need the ordination certificate. [F]

## Steps

| Step id | Step | Applies to | Source |
|---|---|---|---|
| `photo` | Get a digital photo at an authorised photo studio (taken within 6 months; printed photos not accepted). The studio uploads it and gives a **Studio Acknowledgement Note**. | all | [P] |
| `parent-consent` | Both parents or the legal guardian come with the child, with a signed consent letter. | under 16 | [F] |
| `fill-form` | Fill in form K-35A, **or** apply online (16+ only, in English, JPEG uploads under 5 MB, enter the photo acknowledgement number). | all | [K] [O] |
| `pay` | Online: pay by credit/debit card or "Pay at bank" (print the receipt, pay at any Bank of Ceylon branch); an SMS confirms payment. At the office: pay when you submit. | all | [O] |
| `visit-office` | Go in person with originals. Fingerprints are required from everyone aged 16–60. Online applicants wait for the SMS with a date and time, then go to the centre they picked (head office, regional office or a DS-DRP unit); over 60s give their signature at the Divisional Secretariat. | all | [P] [O] |
| `collect` | One-day: collect the same day. Online: the passport is posted (normal) or couriered (urgent) at the Department's cost. | all | [F] [O] |

## Offices

| Office | Address | Hours | Phone | Source |
|---|---|---|---|---|
| Head office | "Suhurupaya", Sri Subhuthipura Road, Battaramulla | One-day: 7.00am–1.00pm weekdays · Normal: 8.00am–1.00pm weekdays · Online-application counter: 8.00am–12 noon weekdays | Hotline **1962** · +94 112 101 500 · +94 011 2885 358 · Email controller@immigration.gov.lk | [P] |
| Regional offices: Kandy, Matara, Vavuniya, Kurunegala, Jaffna | See below | One-day: from 7.30am weekdays · Normal: after 12.30pm weekdays, until 4.00pm | | [P] |
| All offices | | Closed weekends and public holidays | | [P] |

Regional addresses (**unconfirmed**, mission site [M], Jaffna not listed):
Kandy 42/3 Sangaraja Mawatha (081-5624509) · Matara 9 Sri Vijaya Building, Rahula Road (041-5412212) ·
Vavuniya JC 23 Outer Circle Road (025-5676344) · Kurunegala 129 Dambulla Road (037-5550562).

Online route also allows fingerprinting at DS-DRP units in nominated Divisional Secretariats in every
district (full list in [O], section 8; e.g. Colombo: Seethawaka, Homagama; Kandy: Gampola, Kundasale, Pujapitiya).

## Links

| Field | Value | Source |
|---|---|---|
| `source_url` | https://www.immigration.gov.lk/pages_e.php?id=7 | [P] |
| `apply_online_url` | https://www.immigration.gov.lk/ (the PDF says to start here) | [O] |
| Online portal | https://eservices.immigration.gov.lk/onlinetd/OnlineTD/#/home (**unconfirmed**: found by search, not linked from [P]/[F]) | — |
| `forms` | `k35a`: Form K-35A, http://www.immigration.gov.lk/content/files/applications/passport_application.pdf | [P] [K] |
| `related` | `nic`, `birth-certificate` | — |

## Suggested checklist rules (for GA-011 / GA-015)

Matches the ids in Zaid's `tests/fixtures/services/passport.json`, plus new ids from this file.

| When | Require | Exclude |
|---|---|---|
| `is_renewal: true` | `old-passport` | |
| `age_group: under16` | `parent-passport`, `consent-letter` (and `parent-nic` if parents have no passport) | `nic`, `marriage-cert` |
| `age_group: adult` | `nic` | step `parent-consent` |

Notes for answers:
- Renewing urgently? One-day service is only at the head office. [P]
- Under 16 cannot use the online route. [O]
- Fee figures conflict between DIE pages; always tell citizens to confirm on immigration.gov.lk.

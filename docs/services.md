# MVP services (GA-002)

The five government services GovAssist covers in the MVP. Owner: Murad. Agreed with: Zaid (pending).

Each slug below is the `slug` used in the API (`/api/services/{slug}`) and in `data/structured/`.

| # | Slug | Service | Agency | Category | Official source |
|---|---|---|---|---|---|
| 1 | `passport` | Apply for or renew a passport | Department of Immigration and Emigration | `identity` | https://www.immigration.gov.lk/ |
| 2 | `nic` | Get a National Identity Card (first, replacement or change) | Department for Registration of Persons | `identity` | https://drp.gov.lk/ |
| 3 | `birth-certificate` | Get a certified copy of a birth certificate | Registrar General's Department | `civil-registration` | https://www.rgd.gov.lk/ |
| 4 | `driving-licence` | Get a driving licence (learner permit to full licence) | Department of Motor Traffic | `vehicles` | https://dmt.gov.lk/ |
| 5 | `police-clearance` | Get a police clearance certificate | Sri Lanka Police | `police` | https://www.police.lk/ |

Yes, passport is one of them, so the examples in `docs/openapi.yaml` stay valid.

## Why these five

- **High demand.** Every adult needs at least three of them, and passports and police clearance are
  needed for foreign employment, one of the most common reasons citizens deal with government.
- **They depend on each other.** Birth certificate → NIC → passport / driving licence / police
  clearance. That gives the checklist engine and the assistant real cross-service answers
  ("I lost my birth certificate, can I still get a passport?") and a strong demo story.
- **Good official data.** Each agency publishes guidance, forms or an e-service online, so every
  answer can cite an official source (GA-010, GA-011).
- **Mix of patterns.** Office visit (NIC), online + office (passport, driving licence), fully online
  (birth-certificate copy via eBMD, police clearance). The UI and data model cover all three.

## Official entry points to collect from (GA-010)

| Slug | Pages to start from |
|---|---|
| `passport` | Passports page: https://www.immigration.gov.lk/pages_e.php?id=7 · Online travel document instructions (local applicants): https://immigration.gov.lk/content/files/guidelines/ |
| `nic` | Forms and guidelines: https://drp.gov.lk/en/downloads.php · FAQ: https://drp.gov.lk/en/faq.php |
| `birth-certificate` | Certified copies: https://rgd.gov.lk/web/index.php/en/services/civil-registration/birth/obtain-certified-copies-translations · eBMD online requests: https://rgd.gov.lk/web/index.php/en/e-services/e-bmd |
| `driving-licence` | New driving licence: https://dmt.gov.lk/index.php?Itemid=164&id=48&lang=en&option=com_content&view=article · Driving licence section: https://dmt.gov.lk/index.php?Itemid=129&id=12&lang=en&option=com_content&view=category (the site blocks automated downloads; save pages from a browser) |
| `police-clearance` | Notice: https://www.police.lk/?p=21493 · Instructions PDF: https://www.police.lk/wp-content/uploads/2024/04/Instruction-English.pdf |

## How the services connect

| Service | Needs from the others |
|---|---|
| `nic` | Birth certificate |
| `passport` | NIC, birth certificate (and previous passport when renewing) |
| `driving-licence` | Birth certificate, NIC (or passport with NIC number), medical certificate from the National Transport Medical Institution; learner permit from 17, practical test from 18 |
| `police-clearance` | NIC or passport |
| `birth-certificate` | Nothing (certificate number and date of registration make it cheaper and faster) |

## Open points

- Confirm current fees on each official site before they go into `data/structured/`. Third-party
  and embassy pages disagree (for example police clearance: Rs. 5,000 vs Rs. 5,100).
- Driving licence: DMT announced service changes in 2025–26 (card backlog, online issuance pauses).
  Record `last_verified` carefully and keep the assistant's fallback pointing to DMT.
- Overseas applicants (embassy routes) are **out of scope** for the MVP; we cover citizens applying
  inside Sri Lanka. The assistant should say so and link to the official page.

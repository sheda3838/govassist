# Police clearance certificate: official facts (GA-010)

Service slug: `police-clearance` · Agency: Sri Lanka Police (Clearance Branch) · Collected: 2 Dec 2026 by Zaid
(portal pages saved from a browser, because they need JavaScript) and structured with Claude Code.

Every fact has a source tag. Only official Sri Lanka Police pages are used. Anything not confirmed is
marked **unconfirmed** and must not go into `data/structured/` until checked.

## Sources

| Tag | Source | Date shown |
|---|---|---|
| **[C]** | Clearance Certificates page: https://police.lk/clearance-certificates/ | Saved 2 Dec 2026 |
| **[E]** | Online application: https://eservices.police.lk/ClearanceCertificate/apply | Saved 2 Dec 2026 |
| **[A]** | Application form (PDF): https://police.lk/wp-content/uploads/2026/01/clearance_application.pdf | Uploaded Jan 2026 |

## How to apply

- Apply online at eservices.police.lk, or download the application form from police.lk. [C]
- The online application takes about 15 minutes and has six parts: about you, your situation, where you have lived, contact and delivery, documents, check and pay. [E]
- Your answers are saved when you submit, and the Police only see the application once payment is complete. [E]
- Read the official instructions (English, Sinhala, Tamil) on police.lk before you start. [C] [E]
- The paper form must be filled in English, in capital letters. [A]
- The form can be submitted by the applicant, or by an authorised relative: father, mother, wife, husband, daughter, son, brother or sister, with the relative's NIC or passport number. [A]
- The Police publish a list of ready reports on police.lk. [C]

## Information you need

| Item | Source |
|---|---|
| Passport number (required online) and passport issue date | [E] [A] |
| NIC number (old: 9 digits followed by V or X; new: 12 digits) | [E] [A] |
| Your full name exactly as on the NIC and as on the passport, and which one to print on the certificate | [E] [A] |
| Purpose: residence visa, temporary visa, employment, student, scholarship or visit | [A] |
| Who the certificate is addressed to (e.g. an embassy, immigration officer or employer) and their address | [A] |
| Every address you lived at during the period the certificate must cover, with the police area and dates | [A] |
| Present address in Sri Lanka, overseas address, delivery address, mobile number and email | [A] |
| Spouse's full name, nationality and passport or NIC number, if married | [A] |
| Any earlier police clearance: country, reference number and date | [A] |

## Fees and payment

- Payment by cash, credit or debit card, eZ Cash, cheque or wire transfer (paper form). [A]
- Online, the application reaches the Police only after payment. [E]
- The fee amount is not shown on the pages saved. Search results show Rs 5,000 on the portal home page, and Rs 4,000 on the older portal. **unconfirmed**

## Processing and delivery

- The certificate is sent by post, or handed over to the Ministry of Foreign Affairs. [A]
- Search results show "within 14 working days" on the portal home page. **unconfirmed**

## Steps

| Step id | Step | Source |
|---|---|---|
| `instructions` | Read the official instructions on police.lk (English, Sinhala or Tamil). | [C] [E] |
| `gather` | Gather your passport, NIC, and the addresses (with police areas and dates) where you lived during the period the certificate must cover. | [A] [E] |
| `apply` | Apply online at eservices.police.lk (about 15 minutes), or fill in the downloadable form in English capitals. | [C] [E] [A] |
| `pay` | Pay the fee. Online, the Police only see your application after payment. | [E] [A] |
| `track` | Check the ready reports list on police.lk, or contact the Clearance Branch. | [C] |
| `receive` | Receive the certificate by post (or via the Ministry of Foreign Affairs). | [A] |

## Offices

| Office | Contact | Source |
|---|---|---|
| Clearance Branch, Police Headquarters, Colombo | Phone 0112439185, 0112439186, 0112122800 · WhatsApp 071 8595950 · clearance@police.gov.lk | [C] |

## Links

| Field | Value | Source |
|---|---|---|
| `source_url` | https://police.lk/clearance-certificates/ | [C] |
| `apply_online_url` | https://eservices.police.lk/ClearanceCertificate/apply | [E] |
| `forms` | `application`: https://police.lk/wp-content/uploads/2026/01/clearance_application.pdf | [A] |
| `related` | `passport`, `nic` | — |

## Suggested checklist rules

| When | Require | Exclude | Notes |
|---|---|---|---|
| `applicant: relative` | `relative-id` | | relative list |
| `applicant: self` | | `relative-id` | |
| `is_married: true` | `spouse-details` | | |
| `is_married: false` | | `spouse-details` | |

## Open points (not used in the data)

- The form header says Police Headquarters, Colombo 01; the police.lk footer says Colombo 02. We publish no street address.
- The older portal (www.clearance.police.lk) has an expired security certificate; we never link to it.
- The instructions (pages 5–7 mentioned on the form) were not available to us.

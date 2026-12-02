# Driving licence (new licence): official facts (GA-010)

Service slug: `driving-licence` · Agency: Department of Motor Traffic (DMT) · Collected: 2 Dec 2026 by Zaid
(pages saved from a browser, because dmt.gov.lk blocks automated tools) and structured with Claude Code.

Every fact has a source tag. Only official DMT pages are used. Anything not confirmed is marked
**unconfirmed** and must not go into `data/structured/` until checked.

## Sources

| Tag | Source | Date shown |
|---|---|---|
| **[L]** | New Driving Licence: https://dmt.gov.lk/driving-licence/new-driving-licence | Saved 2 Dec 2026 |
| **[F]** | Charges for Services: https://dmt.gov.lk/driving-licence/charges-for-services | Driving Licence Levy Regulations No. 03 of 2022, amendments up to 17 Nov 2025 |
| **[V]** | Vehicle Classes: https://dmt.gov.lk/driving-licence/vehicle-classes | Section 122 of the Motor Traffic Act, amended by Act No. 08 of 2009 |

## Who can apply

- Light vehicles (e.g. cars, vans, three-wheelers, motorcycles): register and sit the written test from age **17**. The practical test needs age **18** and at least **3 months** with a learner's permit. [L]
- Heavy vehicles (light motor lorry/bus and above) are an **extension** of a licence: you must have held a light-vehicle licence (classes B or B1 only) for at least **2 years**. Written test from **20**, practical test from **21**, at least 3 months after the learner's permit. [L]
- Minimum height: 4 feet 10 inches for light motor bus and lorry; 5 feet for motor bus and lorry. [L]
- You must come in person. [L]

## How the licence is issued

- **Online method** (photos taken at the office): head office at Werahera and the district offices in Kurunegala, Hambantota, Gampaha (also the Negombo sub-office), Anuradhapura, Kalutara, Jaffna and Monaragala. [L]
- **Offline method** at the other district offices: bring two passport-size black-and-white photos with a white background. [L]
- The licence is the new smart card licence. [L]

## Fees (LKR)

| Fee id | What | Normal | Same day | Source |
|---|---|---|---|---|
| `one-class` | Learner's permit and new licence, one class | 2,500 | 3,500 | [F] |
| `two-classes` | Learner's permit and new licence, two classes at once | 3,000 | 4,000 | [F] |
| `three-classes` | Learner's permit and new licence, three or more classes | 3,500 | 4,500 | [F] |
| `add-class` | Adding one class to an existing licence (e.g. heavy vehicles) | 2,500 | 3,500 | [F] |
| `written-retest` | Re-sitting the written test | 500 | | [F] |
| `practical-retest` | Re-sitting the practical test | 1,000 | | [F] |
| `l-plates` | A pair of "L" plates, 11" × 9" (5" × 4": Rs 500) | 1,000 | 1,000 | [F] |
| `post` | Postal charges (packaging, delivery and courier) | 225 | | [F] |

## Processing time

| Stage | Time | Source |
|---|---|---|
| Learner's permit | Valid up to 18 months | [L] |
| Before the practical test | At least 3 months with the learner's permit | [L] |
| Medical certificate | Must be from the last 6 months | [L] |

The total processing time for the card is not stated on the pages. **unconfirmed**

Suggested `processing_time` (en): "At least 3 months: you practise with a learner's permit (valid up to 18 months) before the practical test. Same-day service is available for a higher fee."

## Documents

| Doc id | Document | Light | Heavy | Source |
|---|---|---|---|---|
| `nic` | National Identity Card, or a valid passport with the NIC number | ✔ | ✔ | [L] |
| `birth-cert` | Original birth certificate (first driving licence) | ✔ | — | [L] |
| `medical` | Aptitude Medical Certificate from the National Transport Medical Institution, from the last 6 months | ✔ | ✔ | [L] |
| `photos` | Two passport-size black-and-white photos, white background (offline offices only) | if offline | if offline | [L] |
| `current-licence` | Your light-vehicle licence (B or B1), held for at least 2 years | — | ✔ | [L] |

## Steps

| Step id | Step | Applies to | Source |
|---|---|---|---|
| `medical` | Get the Aptitude Medical Certificate from the National Transport Medical Institution (valid 6 months). | all | [L] |
| `register` | Go in person to a DMT office with your documents, register and pay the fee. | all | [L] [F] |
| `written-test` | Sit the written test (from 17 for light vehicles, from 20 for heavy vehicles). | all | [L] |
| `learner-permit` | Pass it and get a learner's permit (valid up to 18 months). Practise driving. | all | [L] |
| `practical-test` | After at least 3 months, sit the practical test (from 18, or 21 for heavy vehicles). It is compulsory to pass it. | all | [L] |
| `licence` | Get your smart card licence. | all | [L] |

## Vehicle classes (most common)

| Class | Vehicles | Source |
|---|---|---|
| A1 | Light motorcycles up to 100cc | [V] |
| A | Motorcycles over 100cc | [V] |
| B1 | Motor tricycle or van, tare up to 500 kg and gross weight up to 1,000 kg | [V] |
| B | Cars and dual-purpose vehicles up to 3,500 kg and 9 seats including the driver | [V] |
| C1 | Light motor lorry, 3,500–17,000 kg | [V] |
| D1 | Light motor coach, 9–33 seats | [V] |
| G1 | Hand tractors | [V] |

## Offices

| Office | Address | Phone | Source |
|---|---|---|---|
| Department of Motor Traffic, head office | No. 341, Elvitigala Mawatha, Colombo 05 | +94 11 269 4331 · info@dmt.gov.lk | [L] |
| Driving licence head office (online method) | Werahera (street address not on the page) | | [L] |
| District offices with the online method | Kurunegala, Hambantota, Gampaha (and Negombo), Anuradhapura, Kalutara, Jaffna, Monaragala | | [L] |

## Links

| Field | Value | Source |
|---|---|---|
| `source_url` | https://dmt.gov.lk/driving-licence/new-driving-licence | [L] |
| `related` | `nic`, `birth-certificate` | — |

## Suggested checklist rules

| When | Require | Exclude | Notes |
|---|---|---|---|
| `licence_type: light` | | `current-licence` | ages 17/18 |
| `licence_type: heavy` | `current-licence` | `birth-cert` | 2 years on B/B1, ages 20/21, height |
| `office_type: online` | | `photos` | photos taken at the office |
| `office_type: offline` | `photos` | | |

## Open points (not used in the data)

- The C class text on the vehicle-classes page says "more than 1700kg", probably meaning 17,000 kg.
- Werahera street address and office hours are not on the pages saved.

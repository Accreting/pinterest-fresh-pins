# Pinterest Fresh Pins

> Open-source CLI that renders 10 unique, anti-duplicate 1000x1500 Retina Pinterest Pins from any blog post or Etsy URL in under 15 seconds, complete with Pinterest-native bulk scheduling CSV.

![Pinterest Fresh Pins Demo](fresh_pins_demo.gif)

---

## Why This Exists

Pinterest requires creators and e-commerce merchants to post continuous "Fresh Pins" (new visual creatives for the same destination link) to maintain search visibility.

Existing market solutions like Tailwind ($15-$20/month) and BlogToPin ($39/month) force creators into expensive recurring SaaS subscriptions while relying on repetitive templates that risk visual deduplication penalties.

This project delivers a lightweight, single-script CLI (under 300 lines of Python) that uses headless Chromium to render editorial-grade HTML/CSS layouts locally with zero GPU cost and zero recurring fees.

---

## Key Features

- **Automated URL Ingestion**: Pulls title, description, and high-res images from recipes, DIY blogs, and Etsy product listings.
- **6 Dynamic CSS Layout Archetypes**:
  - `hero_magazine`: Bold full-bleed editorial cover with high-contrast badge.
  - `floating_card`: Modern insulated card with soft shadow overlay.
  - `checklist`: Curated action points optimized for saves and click-throughs.
  - `split_contrast`: Split-screen layout contrasting title and visual media.
  - `step_framework`: Sequential step-by-step framework design.
  - `frosted_review`: Frosted-glass backdrop highlighting key benefits and ratings.
- **Perceptual Hash Perturbation**: Dynamically alters color schemes (+/- HSL jitter), font pairings, and accent elements to bypass Pinterest visual deduplication algorithms.
- **Retina 2x Resolution**: 1500x2250px high-density output (`device_scale_factor=2`) ensuring clean typography on 4K and mobile Retina screens.
- **Pinterest Bulk Schedule CSV**: Produces a fully compliant CSV ready for 1-click import into Pinterest Business Hub.

---

## Quickstart

### 1. Prerequisites

- Python 3.9+
- Playwright Chromium engine

```bash
git clone https://github.com/Accreting/pinterest-fresh-pins.git
cd pinterest-fresh-pins
pip install playwright httpx
playwright install chromium
```

### 2. Run the Generator

Provide any blog post or Etsy product listing URL:

```bash
python generate_fresh_pins.py "https://minimalistbaker.com/easy-vegan-falafel/"
```

For custom output directory:

```bash
python generate_fresh_pins.py "https://www.etsy.com/listing/1749216719/custom-leather-keychain-personalized" --output ./my_pins
```

### 3. Output Structure

Each run generates 10 high-resolution PNGs and a Pinterest-ready CSV:

```text
my_pins/
├── pin_01_hero_magazine.png
├── pin_02_floating_card.png
├── pin_03_checklist.png
├── pin_04_split_contrast.png
├── pin_05_step_framework.png
├── pin_06_frosted_review.png
├── pin_07_hero_magazine.png
├── pin_08_floating_card.png
├── pin_09_checklist.png
├── pin_10_split_contrast.png
└── pins_schedule.csv
```

---

## Real Benchmark Validations

The generator has been verified against live production URLs:

| Source Type | Benchmark URL | Output Status | Output Resolution |
| :--- | :--- | :--- | :--- |
| Food Recipe | `minimalistbaker.com/easy-vegan-falafel/` | 10 Pins + CSV | 1500 x 2250 px |
| Baking Recipe | `sallysbakingaddiction.com/chewy-chocolate-chip-cookies/` | 10 Pins + CSV | 1500 x 2250 px |
| DIY Tutorial | `modpodgerocksblog.com/mod-podge-photo-transfer/` | 10 Pins + CSV | 1500 x 2250 px |
| Etsy Handmade | `etsy.com/listing/1749216719/custom-leather-keychain-personalized` | 10 Pins + CSV | 1500 x 2250 px |

---

## Web Version & Pro License

Do not want to install Python, dependencies, or browser drivers locally?

We operate a hosted cloud web version at [https://pins.tiangoutong.com](https://pins.tiangoutong.com).

- **Pricing**: $9.90 One-Time Purchase — Pro License (v1.x).
- Pay once, use v1.x without monthly recurring subscription fees.
- 14-day money-back guarantee.

---

## License

The CLI code is released under the [MIT License](LICENSE).
Web service and templates are copyright © 2026 Tiangoutong Studio.

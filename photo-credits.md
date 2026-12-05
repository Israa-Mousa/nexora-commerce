# Nexora Commerce — image credits and licences

Last updated: 2026-12-05

Nexora Commerce is a portfolio / demo store. All brands and products are fictional
(Lumière Botanica, Maison Dune, Silk & Saffron, Atlas Grooming, Petit Nuage, Nexora
Essentials). No real brand logos, packaging or product photos are used.

## 1. Product images (56 products × 2 images) — original 3D renders

| Item | Detail |
| --- | --- |
| What | Studio packshots of each fictional product: front view, and a 3/4 view on a stone plinth |
| How made | Built and rendered for Nexora with Blender 5.3 (Cycles) from `tools/3d/studio.py`, using each product's name, brand, size, shape and colour from `database/seeders/data/nexora-beauty-catalog.json` |
| Third-party assets | None (no stock photos, models or textures) |
| Label fonts | Liberation Serif and Liberation Sans — SIL Open Font License 1.1 |
| Licence | Original work owned by Nexora Tech Solutions |
| Files | `storage/app/public/products/<id>/…` (served) and `public/themes/shop/nexora/beauty/products/<slug>-1.webp`, `-2.webp` (source copies) |

## 2. Category images (48 files) — original 3D renders

| Item | Detail |
| --- | --- |
| What | Group shots of up to three products from each category |
| How made | Same Blender pipeline as above |
| Licence | Original work owned by Nexora Tech Solutions |
| Files | `storage/app/public/categories/42…89/<name>-nexora.webp` (served) and `public/themes/shop/nexora/beauty/categories/<key>.webp` (source copies) |
| Not changed | Bagisto's original category icons (folders 2–37) |

## 3. Homepage images (11) and category banners (8) — original 3D renders

Replaced on 2026-12-05. Each scene shows the same fictional products the earlier
illustration showed (the body-care banner now shows body products), on plinths in
front of the Nexora arch, rendered with `tools/3d/studio.py` (`scene` mode).
No stock photography, real brands or real people are used, so there is nothing
to license. Licence: original work owned by Nexora Tech Solutions.

| Slot | File | Products |
| --- | --- | --- |
| Hero: Skincare | `beauty/v7/hero-skincare.webp` | Pure Calm Micellar, Glow Ritual Vitamin C Serum, Velvet Barrier Moisturizer |
| Hero: Fragrance | `beauty/v7/hero-fragrance.webp` | Blush Peony EDP, Amber Woods EDP, Atlas Vetiver EDP |
| Hero: Makeup | `beauty/v7/hero-makeup.webp` | Cheek Bloom Blush, Velvet Kiss Lipstick, Second Skin Foundation |
| Featured skincare | `beauty/v7/skincare.webp` | Glow Ritual, Pure Calm, Velvet Barrier |
| Offers banner | `beauty/v7/promo.webp` | Desert Nudes Palette, Golden Hour Highlighter, Soft Shine Lip Gloss, Brown Sugar Body Scrub |
| Fragrance card | `beauty/v7/fragrance-wine-wide.webp` | Blush Peony, Amber Woods, Atlas Vetiver, Neroli Breeze |
| Men | `beauty/v6/men.webp` | Cedar Beard Oil, Atlas Vetiver, Matte Hydrate Moisturizer |
| Kids | `beauty/v7/kids.webp` | Tiny Bubbles Wash, Cuddle Soft Lotion, Easy Comb Spray |
| Tip: routine | `beauty/v7/tip-routine.webp` | Rose Cloud Cleanser, Hyaluronic Dew Serum, Daylight Veil Sun Fluid |
| Tip: hair | `beauty/v7/tip-hair.webp` | Silk Repair Shampoo, Argan Glow Hair Oil, Silk Repair Hair Mask |
| Tip: baby | `beauty/v7/tip-baby.webp` | Petit Nuage Baby Shampoo, Cloud Comfort Cream, Tiny Bubbles Wash |
| Banner: Women | `categories/42/women-banner-nexora.webp` | Glow Ritual, Velvet Barrier, Second Skin, Blush Peony |
| Banner: Skincare | `categories/43/skincare-banner-nexora.webp` | Pure Calm, Glow Ritual, Velvet Barrier |
| Banner: Makeup | `categories/50/makeup-banner-nexora.webp` | Cheek Bloom, Velvet Kiss, Second Skin |
| Banner: Hair care | `categories/54/hair-care-banner-nexora.webp` | Silk Repair Shampoo, Argan Glow Oil, Silk Repair Mask |
| Banner: Body care | `categories/55/body-care-banner-nexora.webp` | Orange Blossom Body Wash, Oat & Almond Body Lotion, Brown Sugar Scrub |
| Banner: Fragrances | `categories/56/fragrances-banner-nexora.webp` | Blush Peony, Amber Woods, Atlas Vetiver, Neroli Breeze |
| Banner: Men | `categories/57/men-banner-nexora.webp` | Matte Hydrate, Cedar Beard Oil, Atlas Vetiver |
| Banner: Kids & Babies | `categories/67/kids-babies-banner-nexora.webp` | Tiny Bubbles, Cuddle Soft, Easy Comb |

Real lifestyle photography (people, settings) is still an open option for later.
If it is used, record each photo's page URL, photographer, library and licence here
before it goes on the site.

## 4. Backups

Images replaced on 2026-12-04 are backed up in
`storage/app/nexora-backups/20261204-before-3d/` (669 files, with
`checksums-before.txt`). Homepage images and category banners replaced on 2026-12-05 are backed up in
`storage/app/nexora-backups/20261205-before-3d-scenes/` (19 files). The earlier 3D
versions are kept in `20261205-before-grade/` and `20261205-before-v4/` (re-shot on
2026-12-05 with softer light, rose backdrops and larger label text). Earlier backups
in `storage/app/nexora-backups/` are kept.

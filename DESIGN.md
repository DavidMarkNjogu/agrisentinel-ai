# DESIGN.md — AgriSentinel AI

## 1. Visual Direction
Grounded in **Direction A (Regional Early-Warning Console)**: a flat, high-clarity extension-officer workspace on a warm off-white surface (`#F7F8F5`) with hairline `1px` dividers (`#D8DFD5`), one agricultural green brand pigment (`#1B6B3A`), and semantic hazard bars (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `UNKNOWN`).

## 2. Typography (Self-Hosted WOFF2, 2 Families, 3 Weights)
- **Display / Headings**: `Space Grotesk` (weight `600`, `./fonts/space-grotesk-600.woff2`)
- **Body / Data**: `IBM Plex Sans` (weights `400`, `500`, `./fonts/ibm-plex-sans-400.woff2`, `./fonts/ibm-plex-sans-500.woff2`)
- Body minimum size: `15px`, line-height `1.5`. No Inter, Roboto, Arial, Helvetica, or `system-ui`.

## 3. Anti-Slop & Accessibility Rules
- Zero emoji anywhere in UI or copy; use inline Lucide SVG line icons (`stroke-width="1.75"`).
- No nested cards ("Cardocalypse"): use flat sections separated by `1px solid #D8DFD5` hairlines.
- Every severity indicator pairs color with explicit text (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `UNKNOWN`).
- All interactive controls and tap targets are at least `44px` tall on mobile (`390x844`) and desktop (`1440x900`).
- Contrast meets WCAG AA (`>= 4.5:1` regular text, `>= 3:1` large text).

---
name: torobjob-ui
description: Design, implement, or review TorobJob web interfaces and bilingual career workflows using the project's design system. Use for Next.js pages, components, responsive navigation, account and résumé forms, job cards, and application/offer tracking.
---

# TorobJob UI

Read `../../design-system/torobjob/MASTER.md` for the maintained product direction, theme tokens, Persian/English typography, navigation, form and accessibility conventions. Inspect the affected components and existing styles before editing.

For substantial visual decisions, consult `../ui-ux-pro-max/SKILL.md` and its design-system search when that vendored skill is available. For layout, accessibility, forms, account management or right-to-left reviews, consult the relevant references in `../apple-design/SKILL.md` when available. Adapt generic recommendations to the established TorobJob brand and Persian language support. Keep the project design system authoritative for existing product decisions.

Preserve the Django REST session and private data flows. Use the existing Next.js components, bilingual copy, semantic CSS variables and Lucide icons. Prefer native accessible controls, explicit loading/error/success states, and a single main action per screen.

Verify the affected flows on desktop and a 375–390px mobile viewport, check keyboard focus, light/dark contrast, RTL/LTR layout, safe-area spacing and browser back/forward. Run the frontend lint, type check and production build. Update the design system only for durable product-level decisions.

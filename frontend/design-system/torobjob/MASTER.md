# TorobJob design system

## Product and audience

A bilingual Iranian job-search and private career-management web application. People can browse as guests, then use an account for recommendations, saved jobs, résumés, application stages and offer decisions. Prioritize a quick path from search to the original listing and easy tracking of personal progress.

## Visual direction

Use a clean, content-first interface with flat surfaces, restrained borders and subtle elevation. Preserve the existing radar identity, coral action color and deep teal search surface. Use semantic CSS variables in `app/globals.css` for light and dark modes. Use Inter for Latin text and Vazirmatn for Persian text. Maintain a consistent Lucide icon family and use text labels for consequential controls. The search hero uses a circular decorative radar with a clockwise sweep, green detection signals and small coral radish mascots. Keep the hero text and search controls legible, provide a pause control, and respect reduced-motion preferences.

| Role | Light | Dark |
| --- | --- | --- |
| Background | `#f7f8fa` | `#10191c` |
| Surface | `#ffffff` | `#172427` |
| Text | `#17252e` | `#eaf1f0` |
| Muted text | `#64737e` | `#a0b2b4` |
| Primary action | `#c14330` | `#f47e66` |
| Success | `#206b54` | `#7bd1b2` |
| Information | `#285d9c` | `#92beef` |

## Navigation and layout

Desktop uses the existing top navigation, search hero, filter sidebar and paginated job grid. The mobile navigation contains five destinations (explore, recommendations, saved, applications, profile), with comparison available when jobs are selected. Group saved jobs and saved searches under the Saved destination. The header notification bell displays an unread count and opens a dedicated inbox. Reserve bottom safe-area space and keep the comparison action above navigation. Expose the Career Studio through For you, the profile, job details and comparison. Keep all major views inside the persistent shell. Use short 150–200 ms ease-out content transitions and native View Transitions for language/theme changes where supported, respecting reduced-motion preferences. Deep-link major views using the `view` query parameter and honor browser back/forward. Use logical CSS properties, `dir=auto` for mixed-language text, and numeric formatting appropriate to the selected locale.

## Forms and privacy

Show the career preferences on the profile screen and disclose optional work history, education and the personal summary when requested. Use visible labels, native form fields, readable input text, inline validation when available, and success/error feedback. Require explicit confirmation for résumé and account deletion. Keep private data out of public job responses and do not display résumé content inline. Use accessible native dialogs with descriptive titles and visible keyboard focus.

## Accessibility and interaction

- Body text contrast of 4.5:1 or greater, with stage and match meanings expressed by text as well as color.
- 44px touch targets on mobile with comfortable spacing between controls; preserve labels for icon-only actions.
- Use readable form text (16px on mobile) and maintain support for browser zoom and reduced-motion preferences.
- Adapt forms and cards to small screens without horizontal page overflow. Comparison tables may scroll within their dedicated region.
- Keep network operations paginated and cancel abandoned requests. Use loading, empty, retry and success states.

## Reference guidance

This project guide adapts the UI/UX Pro Max recommendations for flat, accessible, responsive job-board interfaces and the Apple Design guidelines for accessibility, layout, typography, account management, data entry and right-to-left languages. When the local vendored skills are available, consult `skills/ui-ux-pro-max/SKILL.md` and `skills/apple-design/SKILL.md` before major interface changes. Preserve the Persian typography and established TorobJob identity when a generic design-system search suggests unrelated font or brand choices.

## Intelligence

Label local fallback and model-assisted results, show source evidence alongside insights, and distinguish disclosed salary and skill evidence coverage from estimates and text relevance. The Career Studio groups six actionable tools and uses visible privacy controls, queued/ready/error states, and a private recent-analysis list. Preserve the existing five mobile navigation destinations.

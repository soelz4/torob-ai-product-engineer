# TorobJob frontend guidance

For UI design and component work, apply `skills/torobjob-ui/SKILL.md` and read `design-system/torobjob/MASTER.md` first. Use the existing Next.js/TypeScript/Tailwind architecture, semantic theme variables, bilingual copy, and Lucide icon set.

When the vendored UI/UX skills are available, use `skills/ui-ux-pro-max/SKILL.md` for design-system and stack recommendations and `skills/apple-design/SKILL.md` for accessibility and interaction review. Adapt their universal recommendations to TorobJob's web experience and Persian RTL support. Update the project design system when a durable design decision changes.

Before delivery, verify the affected flows on desktop and a small mobile viewport, in both languages and themes when relevant. Run `npm run lint`, `npm run typecheck`, and a production build. Preserve authenticated data isolation and existing public job-search functionality.

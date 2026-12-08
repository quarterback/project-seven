# After action record: guided tour, hosting fix and design tokens (2026-12-08)

## What was asked

- Fix "Something went wrong. Failed to fetch" on the hosted demo, which showed up on Start a business and My
  businesses after signing in as any person.
- Add a walkthrough so someone who gets the link can see what is going on and how to move around.
- Add a favicon (the austral sign) and a link preview card.
- Restyle the portal as a fork of the Helsinki Design System tokens, keeping the stack as it is, with an original
  color scheme that has no blue and meets WCAG.
- Edit the UI copy to the 18F Content Guide and the federal plain language guidelines.

## What changed

**Hosting.** The Docker image now runs every service in one Python process (`python -m abx.run --one-process`).
It uses about 70 MB instead of about 435 MB for seven processes, so a restart from running out of memory no longer
drops requests mid-page. Fly is set to 512 MB. The portal retries reads up to four times when the connection drops
or the server answers 502, 503 or 504. If the server still doesn't answer, the page says it may be starting and
offers Try again. Sends are never repeated, because the first one may have gone through.

**Applications waiting on a review.** A local license part used to stay "pending" after the city approved the
inspection. Opening the application, or the My businesses list, now asks the city again over the exchange and shows
its decision. The check uses the application's tracking number, so it appears in the same trace.

**Refusals.** A refused filing now returns its tracking number. The trace shows a permission check that said no as
"Refused", with the reason, instead of a green status for the HTTP response.

**Guided tour** (`/#/tour`, also linked from the home page). Fourteen steps in a panel that stays on screen:

1. What Absaroka and the exchange are.
2. Signs in as Dana Whitaker.
3. What a food business in Kettle Butte needs from each agency.
4. The one form, with the city's own questions.
5. Sends the application under a bakery name nobody has used yet, so it works for every visitor.
6. The three receipts.
7. The messages over the exchange, including each agency's permission check.
8. The city's review screen, where the visitor approves the inspection.
9. The business page, put together from each agency.
10. Grace Lindqvist's renewals across three agencies (not filed, so the next visitor sees the same thing).
11. Grace's permission for Mercer Bookkeeping.
12. Kestrel Assistant, an AI agent, tries to file Teresa Holm's tax return and is refused. The tour highlights the
    refusal.
13. The permission register's log.
14. What to try next.

Back, Resume (after wandering off) and Exit work from any step.

**Design tokens.** `portal/tokens.css` forks `hds-design-tokens` 5.2.4 (MIT): spacing, type scale, line heights,
shadows, grey scale, square corners and 56 px controls. The palette is original: light yellow `#fffbdb`, brown red
`#9e2a2b`, tomato `#f55536`, rosy granite `#847e89` and near-black `#000501`. Switzer from Fontshare stands in for
Helsinki Grotesk, which only the City of Helsinki may use. Measured contrast is in the token file. Tomato and
granite never carry text on light backgrounds. axe-core finds no WCAG 2.2 A or AA violations on any portal page.

**Copy.** UI text now says agency, permission and tracking number where it said authority, grant and correlation id.
It defines owners and managers where it said governors, and drops phrases like "proof of concept".

**Favicon and link card.** The austral sign (₳) in light yellow on brown red, drawn as shapes so it renders the same
everywhere. It is also the header mark. The page fills in its own address for the card image, so previews work on
any host.

## Checks

- `pytest tests`: 36 passed.
- The tour ran start to finish in Chrome at 1280 px and 390 px wide, with every step's highlight found. The only
  console errors were the Fontshare request (blocked in the build sandbox) and the agent's expected 403.

## Follow-ups

- Screenshots in the sandbox used Arial, because Fontshare can't be reached from there. Check the live site once to
  see Switzer.
- The 18F Content Guide lists "one-stop shop" among figurative phrases to avoid. The product name (One Stop
  Business Portal) is Ron's call; descriptive copy uses "a portal where a business owner deals with ... in one place".
- Each tour run adds a bakery to the city's review queue. On a long-running host the queue grows until the
  container restarts with fresh data.

# Design: "Quiet Halo"

StudAura's visual identity, in a dark and a light theme. Colour values live in
[`frontend/src/styles/tokens.css`](../../frontend/src/styles/tokens.css).

## How it was decided

Two design agents argued for opposite lenses and revised until both signed the same spec.

| Round | Designer A (calm focus) | Designer B (identity and momentum) |
|---|---|---|
| 1. Proposal | "Lamplit Desk": warm graphite, ink-blue accent, serif headings, no decoration | "Halo": ink-indigo, citron accent, progress ring as signature, display typeface |
| 2. Critique | Took B's ring (in fewer places) and citron family; rejected hashed path colours, glows, path trail | Took A's warm graphite, serif and scarce accent; rejected periwinkle as indistinct from info blue |
| 3. Joint draft | Drafted the spec | Checked the contrast figures; asked for two fixes (toolbar vs 44px touch targets, ring sizes) |
| Result | Agreed | Agreed |

Cut along the way: periwinkle accent, cool ink background, per-path colour hues, glows and pulses,
path "trail" connector, Bricolage Grotesque, sticky-column mobile table.

## Principles

- **Accent is scarce.** Citron means action, current location or progress. Never status.
- **Status never relies on colour.** Every status has an icon or a word.
- **No red brand, no play-triangle logo.** StudAura should not read as a video site.
- **Reading comes first.** Off-white on warm graphite; notes in serif, 17px, at most 65 characters wide.

## Colour

| Token | Hex | Use |
|---|---|---|
| `--bg` | `#161513` | App background |
| `--surface-1` / `2` / `3` | `#1D1C19` / `#25231F` / `#2F2D28` | Cards / inputs and hover / menus and dialogs |
| `--border` | `#3A3731` | Decorative separators only |
| `--border-strong` | `#857E71` | Control boundaries (3:1 or better) |
| `--text-primary` / `secondary` / `muted` | `#EDE8DF` / `#C0B9AC` / `#9F988B` | 4.8:1 or better on every surface |
| `--accent` / `--accent-hover` | `#CBE270` / `#DAED94` | Primary action, location, progress |
| `--on-accent` | `#161513` | Text on any accent fill (12.7:1) |
| `--accent-soft` | `#2D3020` | Active navigation and selected filters |
| `--success` | `#5FD0B5` | Saved, completed |
| `--warning` | `#F0BC58` | Due soon, errors |
| `--revision` | `#EE9474` | Needs Revision |
| `--info` | `#84BDEB` | In Progress, links in notes |
| `--focus` | `#C9B8FF` | Keyboard focus ring |

## Light theme

Added after the debate, referencing krionics.com for its palette: warm cream, white cards, near-black
ink, terracotta accent and a dark green focus ring. Same token names, so no component knows which
theme is active. Muted text, status colours and control borders are darker than a straight copy
would be, to keep WCAG AA contrast (`ThemeToggle.test.tsx` checks both themes).

| Token | Light |
|---|---|
| `--bg` / `--surface-1` / `2` / `3` | `#FBF9F4` / `#FFFFFF` / `#F5F1E8` / `#ECE6D8` |
| `--border` / `--border-strong` | `#E8E2D5` / `#8A826F` |
| `--text-primary` / `secondary` / `muted` | `#1A1F1B` / `#4A504B` / `#5F625C` |
| `--accent` / hover / soft / on-accent | `#A8502E` / `#8F4225` / `#F6E6DD` / `#FBF9F4` |
| `--success` / `--warning` / `--revision` / `--info` | `#1F6B4A` / `#825500` / `#8E3A72` / `#1F5F99` |
| `--focus` | `#1F3D2E` |

The header toggle saves the choice in the browser; without one, the system setting applies. In the
light theme the emphasised word in a page title takes the accent colour.

## Type, shape, motion

- Instrument Serif (`--font-display`) for page and section titles, figures and the wordmark; Geist
  (`--font-sans`) for everything else, including notes and card titles. Both are self-hosted and
  follow the krionics.com reference. They replaced the Literata and system sans of the agreed spec.
- Corners: 6px controls, 10px cards, 12px dialogs. Shadows only on menus and dialogs.
- Colour transitions 150ms; the ring sweeps 500ms when its value changes. Reduced motion turns
  animation off.

## Signature: the ring

`<ProgressBar variant="ring">` is used for the daily goal (120px on the dashboard, 160px on Daily
Goals) and path completion (cards and path header). It turns teal with a check at 100%. The logo is
the same shape. Everything else uses the linear bar.

## Layout

- 56px header, left-aligned search, outlined "Add" button.
- Dashboard: Continue Learning (two thirds) beside the goal ring, then a strip of figures, then
  revisions and recently watched, then paths.
- Lists are one card with hairline dividers, not a stack of boxes.
- Shared classes in `styles/index.css`: `card`, `page-title`, `section-title`, `list-divided`,
  `stat-strip`, `stat`, `stat-value`.
- Touch screens get 44px targets; no screen scrolls sideways at 390px.
- Admin: strip of totals, three 14-day charts, a "Daily numbers" table, and a searchable user table
  that stacks into cards on narrow screens.

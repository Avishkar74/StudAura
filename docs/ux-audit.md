# StudAura UX audit and launch plan

Date: 11 December 2026. Method: every screen walked in a browser as a seeded demo student
(3 paths, 12 videos, 9 notes, revisions, a week of watching), at 1280×800 and at phone width
(375×812), plus the landing, sign-in and sign-up pages signed out.

## The problem we solve

Students learn from YouTube, but the video, their notes, where they stopped and what they need to
revise live in different places (YouTube tabs, a notebook, a notes app, memory). StudAura puts
them in one place: **Watch. Capture. Track. Revise.**, and since the AI work, an agent that turns a
goal into a path, quizzes you from your own notes and plans your revision.

Who it is for: college students and self-learners preparing for exams and interviews, often on a
phone, often with handwritten notes.

## Severity

- **Blocker**: a public user would hit it and give up, or it is a legal or trust problem.
- **Major**: clearly worse than users expect from apps they already use.
- **Minor**: polish.

## Findings

| # | Where | Finding | Severity | Decision |
|---|---|---|---|---|
| 1 | Sign in | No "Forgot password?". A user who forgets it is locked out for good. | Blocker | Build reset by email (Supabase) and a "set new password" page. |
| 2 | Settings | No way to delete your account or download your data. Expected by users and by privacy law for a public launch. | Blocker | Add "Download my data" (JSON) and "Delete account" (data and sign-in), with a typed confirmation. |
| 3 | Notes | "Upload Notes (Coming soon)" is a dead button on every video. Students take handwritten notes and snap them with a phone. | Blocker | Build "Scan notes": take or pick a photo, AI reads it into text you review and insert into the note. |
| 4 | Paths list, path page | Only the small "Continue" / "Open" buttons are clickable; clicking the card or row does nothing. | Major | Whole card and row are links (buttons inside still work). |
| 5 | Path page | Videos are numbered from 0. | Minor | Number from 1. |
| 6 | Phone | No bottom navigation; everything sits behind the menu button. The header search is squeezed to "Searc". | Major | Bottom tab bar on phones (Home, Paths, Revise, Notes, AI); search becomes an icon that opens full width. |
| 7 | Paths list, dashboard | Path cards are text only; nothing visual to recognise a path by. | Major | Pinterest-style cover: a mosaic of the path's first video thumbnails. |
| 8 | My Notes | A dense list of text rows. Notes are the student's own work and should feel like a board you browse. | Major | Masonry board (Pinterest pins): thumbnail, title, excerpt, path, edited time; varied heights. |
| 9 | Saved videos | Same list treatment; the empty state has no action. | Minor | Thumbnail grid; empty state explains how to save. |
| 10 | Navigation | The AI area is still called "Ask Your Notes" although it now plans paths, revision and quizzes. | Major | Rename to "AI Coach" everywhere. |
| 11 | Landing page | Says nothing about the AI coach, the strongest reason to sign up. | Major | Add an AI section (roadmaps, quizzes from your notes, revision planning) and mention phone scanning. |
| 12 | Phone | Cannot be installed on the home screen like an app. | Major | Web app manifest, icons and theme colour (installable, opens full screen). |
| 13 | New users | After sign-up the dashboard has one "create a path" card; there is no guidance for the other features. | Major | "Getting started" checklist on the dashboard (path, video, note, goal, AI) that disappears when done. |
| 14 | Seed data | Demo path descriptions show "[demo]". | Minor | Seed keeps descriptions clean. |
| 15 | CLAUDE.md, PRD | Say "dark-only" and list OCR/AI as non-goals; the app has a light theme, AI and now scanning. | Minor | Update the docs to match the product. |

What already works well and stays: the calm visual system (Quiet Halo tokens, serif headings),
honest progress and goal tracking, autosave states on notes, the revision queue grouping
(Overdue / Due today / Upcoming), keyboard search (Ctrl K), resume prompt.

## Inspiration used

- **Pinterest**: masonry boards for notes, image-first cards, covers built from the board's own
  pins (path cover mosaic), a simple bottom bar on phones.
- **Notion / Google Keep**: notes as cards you can scan at a glance.
- **Duolingo / Coursera**: a short getting-started checklist and a visible daily goal.
- **Google Lens / Keep**: photo → editable text, reviewed before it is saved.

## Decisions on scope

Built for launch: 1–15 above.

Not now, and why:
- Sharing paths publicly, collaboration: needs moderation and public pages; after launch.
- Reminders by email or push: needs an email service or push keys (cost or setup); after launch.
- Handwriting canvas, PDF upload: photo scanning covers the main phone need.
- QR hand-off from desktop to phone: the installable app and the same login on the phone do it.

## Phone scanning: how it works

- Button "Scan notes" on a video's notes. On a phone it opens the camera
  (`capture="environment"`); on desktop it opens a file picker. JPEG, PNG or WebP, up to 8 MB.
- The backend sends the image to the configured AI provider's vision model, gets text back, and
  returns it. The image is not stored anywhere.
- The student sees the text in a dialog, can edit it, and presses "Add to note"; it is appended to
  the note and saved by the normal autosave. Nothing is written without that press.
- Needs AI to be switched on and consent given (same as other AI features), counts toward the
  daily AI limit, and works with Ollama (`AI_VISION_MODEL`, for example `qwen2.5vl:3b`),
  Gemini or OpenAI. Tests use the fake provider.

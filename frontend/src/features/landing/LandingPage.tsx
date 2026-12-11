import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Logo } from '@/components/Logo'
import { ProgressBar } from '@/components/ProgressBar'
import { ThemeToggle } from '@/components/ThemeToggle'

const REPO_URL = 'https://github.com/Avishkar74/StudAura'

function Icon({ children, className = 'size-6' }: { children: ReactNode; className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      className={className}
    >
      {children}
    </svg>
  )
}

const FEATURES: { title: string; body: string; color: string; icon: ReactNode }[] = [
  {
    title: 'Learning paths',
    body: 'Group videos and whole playlists into a path with a target date, and see how far along you are at a glance.',
    color: 'text-info',
    icon: (
      <>
        <path d="M12 3 3 8l9 5 9-5-9-5Z" />
        <path d="m3 13 9 5 9-5" />
      </>
    ),
  },
  {
    title: 'Resume exactly where you stopped',
    body: 'The embedded player remembers your position, so you pick up at the second you left, on any device.',
    color: 'text-info',
    icon: <path d="M8 5v14l11-7L8 5Z" />,
  },
  {
    title: 'Notes that never get lost',
    body: 'Rich-text notes autosave as you type, show Saving, Saved or an error, and keep your text if a save fails.',
    color: 'text-success',
    icon: (
      <>
        <path d="M4 20h4L18.5 9.5l-4-4L4 16v4Z" />
        <path d="m13 7 4 4" />
      </>
    ),
  },
  {
    title: 'Daily goals, counted honestly',
    body: 'Your goal counts the minutes you actually watch. Pausing, seeking and an idle open tab do not add up.',
    color: 'text-warning',
    icon: (
      <>
        <circle cx="12" cy="12" r="9" />
        <circle cx="12" cy="12" r="4" />
      </>
    ),
  },
  {
    title: 'A revision queue',
    body: 'Flag what did not stick, reschedule it, and mark it revised. Due items surface on your dashboard.',
    color: 'text-revision',
    icon: (
      <>
        <path d="M20 12a8 8 0 1 1-2.3-5.7" />
        <path d="M20 4v4h-4" />
      </>
    ),
  },
  {
    title: 'Saved videos library',
    body: 'Keep one-off videos you want to watch later without forcing them into a path.',
    color: 'text-text-secondary',
    icon: <path d="M6 4h12v17l-6-4-6 4V4Z" />,
  },
]

const STEPS = [
  { title: 'Collect', body: 'Paste a video or playlist link and add it to a learning path.' },
  { title: 'Watch', body: 'Learn in the embedded player. Your position is saved as you go.' },
  { title: 'Capture', body: 'Take notes and comments next to the video, saved automatically.' },
  { title: 'Revise', body: 'Flag the hard parts and come back to them on a schedule.' },
]

const COACH = [
  {
    title: 'A path for any goal',
    body: 'Say "I want to learn system design for interviews" and get an ordered roadmap: why each topic matters, how long it takes, what done looks like, and a video for each.',
  },
  {
    title: 'Quizzes from your own notes',
    body: 'Questions are written from what you noted, each one cites the note it came from, and the topics you miss are remembered for next time.',
  },
  {
    title: 'Revision planned for you',
    body: 'Spaced repetition (1, 3, 7, 21 days) from what you watched and how your quizzes went fills today’s revision queue. One tap undoes it.',
  },
  {
    title: 'Scan handwritten notes',
    body: 'Snap a page of your notebook with your phone. The text lands in your note for that video, ready to search and quiz on.',
  },
]

const TRUST = [
  {
    title: 'Private by design',
    body: 'Sign-in is handled by Supabase Auth. Every request is checked and every query is scoped to you, so nobody else can read your paths or notes.',
    icon: <path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3Z" />,
  },
  {
    title: 'Your videos stay on YouTube',
    body: 'StudAura embeds the official YouTube player. It never downloads, copies or re-hosts a video; it stores only the link and your own progress.',
    icon: (
      <>
        <rect x="3" y="5" width="18" height="14" rx="3" />
        <path d="m10 9 5 3-5 3V9Z" />
      </>
    ),
  },
  {
    title: 'Progress you can trust',
    body: 'Jumping to the end never marks a video complete. Status and watch time come from real playback, not from clicks.',
    icon: <path d="m5 12 4 4 10-10" />,
  },
]

const FAQ = [
  {
    q: 'Is StudAura free?',
    a: 'Yes. Create an account with an email address and start building learning paths right away.',
  },
  {
    q: 'Does it download or copy YouTube videos?',
    a: 'No. Videos play in the official YouTube embed. StudAura only keeps the video identifier, its public details and your own notes and progress.',
  },
  {
    q: 'Can I import a whole playlist?',
    a: 'Yes. Paste a playlist link and StudAura imports it in pages, reports any unavailable videos one by one, and adds the rest to your path.',
  },
  {
    q: 'Is the AI coach required? What does it see?',
    a: 'It is optional and off until you turn it on. It works from your own notes and progress, nothing is shared with other users, and turning it off erases what it stored.',
  },
  {
    q: 'Does it work on my phone?',
    a: 'Yes. StudAura is built for phones too, and you can add it to your home screen from the browser menu so it opens like an app.',
  },
  {
    q: 'What happens if saving a note fails?',
    a: 'Your text stays in the editor and in your browser, the editor shows an error, and you can retry. Nothing is discarded without your say-so.',
  },
]

const linkPrimary =
  'inline-flex items-center justify-center rounded-lg bg-accent px-5 py-3 text-base font-semibold text-on-accent transition-colors hover:bg-accent-hover'
const linkSecondary =
  'inline-flex items-center justify-center rounded-lg border border-border bg-surface-2 px-5 py-3 text-base font-semibold text-text-primary transition-colors hover:bg-surface-3'

function ProductPreview() {
  return (
    <div
      role="img"
      aria-label="Preview of the StudAura workspace: a daily goal ring, notes that autosave, and a video progress bar"
      className="overflow-hidden rounded-2xl border border-border bg-surface-1"
    >
      <div aria-hidden className="flex items-center gap-2 border-b border-border px-4 py-3">
        <span className="size-3 rounded-full bg-surface-3" />
        <span className="size-3 rounded-full bg-surface-3" />
        <span className="size-3 rounded-full bg-surface-3" />
        <span className="ml-3 truncate text-xs text-text-muted">Data Structures · Lecture 4</span>
      </div>
      <div aria-hidden className="grid gap-4 p-4 md:grid-cols-[1fr_1.4fr]">
        <div className="flex flex-col items-center justify-center gap-3 rounded-xl bg-surface-2 p-5">
          <ProgressBar variant="ring" size={120} value={70} label="Daily goal">
            <span className="font-display text-2xl font-semibold">70%</span>
          </ProgressBar>
          <div className="text-center">
            <p className="text-sm font-semibold">Daily goal</p>
            <p className="text-xs text-text-secondary">42 of 60 minutes</p>
          </div>
        </div>
        <div className="flex flex-col gap-4 rounded-xl border border-border p-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">Notes</span>
            <span className="rounded-full bg-surface-3 px-2 py-0.5 text-[11px] font-medium text-success">
              Saved
            </span>
          </div>
          <div className="space-y-3">
            <div className="h-2 w-11/12 rounded bg-surface-3" />
            <div className="h-2 w-9/12 rounded bg-surface-3" />
            <div className="h-2 w-10/12 rounded bg-surface-3" />
            <div className="h-2 w-5/12 rounded bg-surface-3" />
          </div>
          <ProgressBar value={62} label="Video progress" />
          <div className="flex flex-wrap gap-2 text-xs font-medium">
            <span className="rounded-full bg-surface-3 px-2.5 py-1 text-info">In progress</span>
            <span className="rounded-full bg-surface-3 px-2.5 py-1 text-revision">
              Needs revision
            </span>
            <span className="rounded-full bg-surface-3 px-2.5 py-1 text-text-secondary">
              Resume at 18:42
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}

export function LandingPage() {
  return (
    <div className="min-h-full bg-bg text-text-primary">
      <a
        href="#main"
        className="sr-only z-50 rounded-lg bg-surface-3 px-4 py-2 focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>

      <header className="sticky top-0 z-40 border-b border-border bg-bg/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link to="/" aria-label="StudAura home">
            <Logo />
          </Link>
          <nav aria-label="Sections" className="hidden items-center gap-6 text-sm md:flex">
            <a href="#features" className="text-text-secondary hover:text-text-primary">
              Features
            </a>
            <a href="#how" className="text-text-secondary hover:text-text-primary">
              How it works
            </a>
            <a href="#coach" className="text-text-secondary hover:text-text-primary">
              AI Coach
            </a>
            <a href="#trust" className="text-text-secondary hover:text-text-primary">
              Trust
            </a>
            <a href="#faq" className="text-text-secondary hover:text-text-primary">
              FAQ
            </a>
          </nav>
          <div className="flex items-center gap-1 sm:gap-2">
            <ThemeToggle />
            <Link
              to="/login"
              className="rounded-lg px-3 py-2 text-sm font-semibold text-text-secondary hover:text-text-primary"
            >
              Sign in
            </Link>
            <Link
              to="/signup"
              className="rounded-lg border border-border-strong px-4 py-2 text-sm font-semibold hover:bg-surface-2"
            >
              Get started
            </Link>
          </div>
        </div>
      </header>

      <main id="main">
        <section className="mx-auto max-w-6xl px-4 pb-16 pt-14 sm:px-6 md:pt-20">
          <div className="max-w-3xl">
            <p className="inline-flex items-center gap-2 rounded-full border border-border bg-surface-1 px-3 py-1 text-xs font-medium text-text-secondary">
              <span className="size-1.5 rounded-full bg-success" aria-hidden />
              Free personal learning workspace for YouTube
            </p>
            <h1 className="mt-6 text-4xl font-semibold tracking-tight sm:text-5xl">
              Turn YouTube into learning you actually <em>finish</em>
            </h1>
            <p className="mt-6 max-w-2xl text-lg text-text-secondary">
              Organise videos and playlists into learning paths, take notes beside the player (or
              scan your notebook), track real progress, and let an AI coach quiz you on what you
              wrote and plan your revision.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link to="/signup" className={linkPrimary}>
                Start learning free
              </Link>
              <Link to="/login" className={linkSecondary}>
                Sign in
              </Link>
            </div>
            <p className="mt-4 text-sm text-text-muted">
              No credit card. Your videos stay on YouTube.
            </p>
          </div>
          <div className="mt-14 max-w-4xl">
            <ProductPreview />
          </div>
        </section>

        <section id="features" className="scroll-mt-20 border-t border-border bg-surface-1/40">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">
              Everything a self-taught learner needs
            </h2>
            <p className="mt-3 max-w-2xl text-text-secondary">
              One calm workspace instead of a dozen tabs, bookmarks and half-finished playlists.
            </p>
            <ul className="mt-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
              {FEATURES.map((f) => (
                <li key={f.title} className="border-t border-border pt-5">
                  <span className={`flex ${f.color}`}>
                    <Icon>{f.icon}</Icon>
                  </span>
                  <h3 className="mt-4 text-lg font-semibold">{f.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-text-secondary">{f.body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="how" className="scroll-mt-20 border-t border-border">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">How it works</h2>
            <ol className="mt-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((s, i) => (
                <li key={s.title} className="border-t border-border pt-5">
                  <span aria-hidden className="font-display text-5xl text-text-muted">
                    {i + 1}
                  </span>
                  <h3 className="mt-4 text-lg font-semibold">{s.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-text-secondary">{s.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="coach" className="scroll-mt-20 border-t border-border bg-surface-1/40">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <p className="text-sm font-semibold text-accent">New</p>
            <h2 className="mt-1 text-3xl font-semibold tracking-tight">
              An AI coach that knows what <em>you</em> studied
            </h2>
            <p className="mt-3 max-w-2xl text-text-secondary">
              Not a generic chatbot. It reads your paths, notes and progress, and every change it
              wants to make waits for your OK or can be undone.
            </p>
            <ul className="mt-10 grid gap-4 sm:grid-cols-2">
              {COACH.map((c) => (
                <li key={c.title} className="card p-5">
                  <h3 className="text-lg font-semibold">{c.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-text-secondary">{c.body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="trust" className="scroll-mt-20 border-t border-border">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">Built to be trusted</h2>
            <p className="mt-3 max-w-2xl text-text-secondary">
              Your notes and progress matter, so the basics are done carefully.
            </p>
            <ul className="mt-10 grid gap-8 md:grid-cols-3">
              {TRUST.map((t) => (
                <li key={t.title} className="border-t border-border pt-5">
                  <span className="flex text-success">
                    <Icon>{t.icon}</Icon>
                  </span>
                  <h3 className="mt-4 text-lg font-semibold">{t.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-text-secondary">{t.body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="faq" className="scroll-mt-20 border-t border-border bg-surface-1/40">
          <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">Questions</h2>
            <div className="mt-8 divide-y divide-border rounded-2xl border border-border bg-surface-1">
              {FAQ.map((item) => (
                <details key={item.q} className="group px-6 py-4">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold">
                    {item.q}
                    <span
                      aria-hidden
                      className="text-xl text-text-secondary transition-transform group-open:rotate-45"
                    >
                      +
                    </span>
                  </summary>
                  <p className="mt-3 text-sm leading-relaxed text-text-secondary">{item.a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="border-t border-border">
          <div className="mx-auto max-w-3xl px-4 py-16 text-center sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">
              Start your first learning path today
            </h2>
            <p className="mt-3 text-text-secondary">
              It takes a minute to sign up and a link to add your first video.
            </p>
            <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Link to="/signup" className={linkPrimary}>
                Create your free account
              </Link>
              <Link to="/login" className={linkSecondary}>
                I already have an account
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-4 px-4 py-8 text-sm text-text-secondary sm:flex-row sm:items-center sm:px-6">
          <div className="flex flex-col gap-1">
            <Logo />
            <p>Watch. Capture. Track. Revise.</p>
          </div>
          <nav aria-label="Footer" className="flex flex-wrap items-center gap-x-6 gap-y-2">
            <Link to="/login" className="hover:text-text-primary">
              Sign in
            </Link>
            <Link to="/signup" className="hover:text-text-primary">
              Create account
            </Link>
            <Link to="/privacy" className="hover:text-text-primary">
              Privacy
            </Link>
            <Link to="/terms" className="hover:text-text-primary">
              Terms
            </Link>
            <a href={REPO_URL} className="hover:text-text-primary" rel="noreferrer">
              Source code
            </a>
          </nav>
        </div>
        <p className="border-t border-border px-4 py-4 text-center text-xs text-text-muted">
          StudAura embeds the official YouTube player and is not affiliated with YouTube.
        </p>
      </footer>
    </div>
  )
}

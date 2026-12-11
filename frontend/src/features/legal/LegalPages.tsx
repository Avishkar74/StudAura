import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Logo } from '@/components/Logo'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useDocumentTitle } from '@/hooks/useDocumentTitle'

const REPO_URL = 'https://github.com/Avishkar74/StudAura'
const CONTACT = `${REPO_URL}/issues`
const UPDATED = 'December 11, 2026'

function LegalPage({ title, children }: { title: string; children: ReactNode }) {
  useDocumentTitle(title)
  return (
    <div className="min-h-full">
      <header className="border-b border-border">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-3 sm:px-6">
          <Link to="/" aria-label="StudAura home">
            <Logo />
          </Link>
          <ThemeToggle />
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <h1 className="text-4xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-2 text-sm text-text-muted">Last updated {UPDATED}</p>
        <div className="mt-8 flex flex-col gap-6 leading-relaxed text-text-secondary [&_a]:text-text-primary [&_a]:underline [&_h2]:mt-4 [&_h2]:text-xl [&_h2]:font-semibold [&_h2]:text-text-primary [&_ul]:list-disc [&_ul]:pl-6">
          {children}
        </div>
        <nav
          aria-label="Legal"
          className="mt-12 flex gap-6 border-t border-border pt-6 text-sm text-text-secondary"
        >
          <Link to="/privacy" className="hover:text-text-primary">
            Privacy Policy
          </Link>
          <Link to="/terms" className="hover:text-text-primary">
            Terms of Service
          </Link>
          <Link to="/" className="hover:text-text-primary">
            Home
          </Link>
        </nav>
      </main>
    </div>
  )
}

export function PrivacyPage() {
  return (
    <LegalPage title="Privacy Policy">
      <p>
        StudAura is a personal learning workspace for YouTube videos. This policy explains what we
        collect, why, who processes it, and how you can download or delete it. We do not sell your
        data, show ads, or use analytics or tracking cookies.
      </p>

      <h2>What we collect</h2>
      <ul>
        <li>
          <strong>Account:</strong> your email address and display name. If you sign in with Google,
          we receive only your name, email address and profile picture (the &ldquo;email
          profile&rdquo; scope). We never see your Google password.
        </li>
        <li>
          <strong>What you create:</strong> learning paths, notes, comments, goals, revision items
          and saved videos.
        </li>
        <li>
          <strong>Learning activity:</strong> the YouTube videos you add (their public ID, title,
          channel and thumbnail), where you stopped in each video, and how long you actually
          watched, so we can resume playback and show your daily goal.
        </li>
        <li>
          <strong>AI features, only if you turn them on:</strong> searchable copies of your notes
          (embeddings), your conversations with the AI Coach, quiz results and things the coach
          remembers about your learning.
        </li>
      </ul>

      <h2>Scanned notes</h2>
      <p>
        When you use Scan notes, the photo is sent to our AI provider to read the text and is then
        discarded. We never store the photo. Only the text you choose to add to a note is saved.
      </p>

      <h2>How we use it</h2>
      <p>
        Only to run StudAura for you: to sign you in, save and show your work, track your progress
        and, if you opt in, power the AI features. Your data is never visible to other users.
      </p>

      <h2>Who processes it</h2>
      <ul>
        <li>
          <strong>Supabase</strong> stores your account and data and handles sign-in.
        </li>
        <li>
          <strong>Google / YouTube</strong> plays videos through the official embedded player, which
          is covered by{' '}
          <a href="https://policies.google.com/privacy" rel="noreferrer">
            Google&rsquo;s Privacy Policy
          </a>
          . We use the YouTube Data API to look up public video details, under the{' '}
          <a href="https://www.youtube.com/t/terms" rel="noreferrer">
            YouTube Terms of Service
          </a>
          .
        </li>
        <li>
          <strong>An AI provider</strong> (such as Google Gemini or OpenAI) receives the note text,
          questions or photos needed to answer an AI request, only when AI is turned on.
        </li>
        <li>
          <strong>Our cloud host</strong> runs the application servers.
        </li>
      </ul>

      <h2>Storage on your device</h2>
      <p>
        We use your browser&rsquo;s local storage to keep you signed in, remember your theme and
        layout, and keep unsaved note drafts so typing is never lost. There are no advertising or
        analytics cookies.
      </p>

      <h2>Your choices and rights</h2>
      <ul>
        <li>
          <strong>Download:</strong> Settings &rarr; Your data &rarr; Download my data gives you
          everything as a JSON file.
        </li>
        <li>
          <strong>Delete:</strong> Settings &rarr; Your data &rarr; Delete account erases your
          account and all your data immediately.
        </li>
        <li>
          <strong>AI:</strong> turning AI off in AI Coach deletes its stored copies and memories.
        </li>
        <li>
          You can revoke StudAura&rsquo;s access to your Google account at any time in your{' '}
          <a href="https://myaccount.google.com/permissions" rel="noreferrer">
            Google account settings
          </a>
          .
        </li>
      </ul>

      <h2>Security and retention</h2>
      <p>
        Data is sent over encrypted connections and every request is checked against your account.
        We keep your data while your account exists and delete it when you delete your account.
      </p>

      <h2>Children</h2>
      <p>StudAura is not intended for children under 13.</p>

      <h2>Changes and contact</h2>
      <p>
        If this policy changes, we will update the date above. Questions or requests:{' '}
        <a href={CONTACT} rel="noreferrer">
          contact us
        </a>
        .
      </p>
    </LegalPage>
  )
}

export function TermsPage() {
  return (
    <LegalPage title="Terms of Service">
      <p>
        By creating an account or using StudAura you agree to these terms. If you do not agree,
        please do not use the service.
      </p>

      <h2>The service</h2>
      <p>
        StudAura helps you organise YouTube videos into learning paths, take notes, track progress
        and revise. It is provided free of charge, as is, and may change or stop at any time. We try
        to keep it running and your data safe, but we cannot guarantee it will always be available
        or error-free. Keep your own copy of anything important (Settings &rarr; Download my data).
      </p>

      <h2>Your account</h2>
      <p>
        Keep your sign-in details secure; you are responsible for activity on your account. You can
        delete your account at any time in Settings.
      </p>

      <h2>Your content</h2>
      <p>
        Your notes and other content stay yours. You give us permission to store and process them
        only to provide the service to you, including the AI features if you turn them on.
      </p>

      <h2>YouTube</h2>
      <p>
        Videos play in the official YouTube embedded player and remain on YouTube. StudAura never
        downloads or copies them, and is not affiliated with or endorsed by YouTube or Google. By
        watching videos you also agree to the{' '}
        <a href="https://www.youtube.com/t/terms" rel="noreferrer">
          YouTube Terms of Service
        </a>
        .
      </p>

      <h2>AI features</h2>
      <p>
        AI answers, quizzes, learning plans and scanned text can be wrong. Check them before you
        rely on them; they are study aids, not professional advice.
      </p>

      <h2>Acceptable use</h2>
      <ul>
        <li>Don&rsquo;t break the law or anyone else&rsquo;s rights using StudAura.</li>
        <li>
          Don&rsquo;t try to access other people&rsquo;s data, disrupt the service, or overload it
          with automated requests.
        </li>
      </ul>
      <p>We may suspend accounts that break these rules.</p>

      <h2>Liability</h2>
      <p>
        To the extent the law allows, StudAura is not liable for indirect losses or for lost data
        arising from use of the service.
      </p>

      <h2>Changes and contact</h2>
      <p>
        We may update these terms and will change the date above when we do; continuing to use
        StudAura means you accept the new terms. See also our{' '}
        <Link to="/privacy">Privacy Policy</Link>. Questions:{' '}
        <a href={CONTACT} rel="noreferrer">
          contact us
        </a>
        .
      </p>
    </LegalPage>
  )
}

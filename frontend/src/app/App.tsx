import { Navigate, Route, Routes } from 'react-router-dom'
import { isSupabaseConfigured } from '@/app/supabase'
import { AdminPage } from '@/features/admin/AdminPage'
import { AiPage } from '@/features/ai/AiPage'
import { LoginPage } from '@/features/auth/LoginPage'
import { ForgotPasswordPage, ResetPasswordPage } from '@/features/auth/PasswordPages'
import { RedirectIfAuthed, RequireAuth } from '@/features/auth/RequireAuth'
import { SignupPage } from '@/features/auth/SignupPage'
import { HomePage } from '@/features/dashboard/HomePage'
import { GoalsPage } from '@/features/goals/GoalsPage'
import { RootGate } from '@/features/landing/RootGate'
import { PrivacyPage, TermsPage } from '@/features/legal/LegalPages'
import { LibraryPage } from '@/features/library/LibraryPage'
import { NotesPage } from '@/features/notes/NotesPage'
import { AllPathsPage } from '@/features/learning-paths/AllPathsPage'
import { PathPage } from '@/features/learning-paths/PathPage'
import { PathWorkspacePage, SavedWorkspacePage } from '@/features/player/WorkspacePages'
import { RevisionPage } from '@/features/revisions/RevisionPage'
import { ToastProvider } from '@/components/toast/ToastProvider'
import { SettingsPage } from '@/features/settings/SettingsPage'
import { AppShell } from './AppShell'

function MissingConfig() {
  return (
    <main className="flex min-h-full flex-col items-center justify-center gap-3 px-4 text-center">
      <h1 className="text-2xl font-semibold">Supabase is not configured</h1>
      <p className="max-w-md text-text-secondary">
        Set <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code> in{' '}
        <code>.env</code> (see <code>.env.example</code>) and restart the dev server.
      </p>
    </main>
  )
}

export function App() {
  if (!isSupabaseConfigured) return <MissingConfig />

  return (
    <ToastProvider>
      <Routes>
        <Route element={<RedirectIfAuthed />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        </Route>
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />
        <Route path="/terms" element={<TermsPage />} />

        {/* "/" is the landing page for visitors and the dashboard for signed-in users. */}
        <Route path="/" element={<RootGate />}>
          <Route index element={<HomePage />} />
        </Route>

        <Route element={<RequireAuth />}>
          <Route element={<AppShell />}>
            <Route path="/learning-paths" element={<AllPathsPage />} />
            <Route path="/learning-paths/:pathId" element={<PathPage />} />
            <Route path="/learn/:pathId/:videoId" element={<PathWorkspacePage />} />
            <Route path="/learn/saved/:videoId" element={<SavedWorkspacePage />} />
            <Route path="/goals" element={<GoalsPage />} />
            <Route path="/revision" element={<RevisionPage />} />
            <Route path="/notes" element={<NotesPage />} />
            <Route path="/ask" element={<AiPage />} />
            <Route path="/library" element={<LibraryPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/admin" element={<AdminPage />} />
          </Route>
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ToastProvider>
  )
}

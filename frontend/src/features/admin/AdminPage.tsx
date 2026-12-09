import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import type { AdminDay, AdminOverview, AdminUser } from '@/api/types'
import { Button } from '@/components/Button'
import { TextField } from '@/components/TextField'
import { useDebouncedValue } from '@/hooks/useDebouncedValue'
import { useDocumentTitle } from '@/hooks/useDocumentTitle'
import { formatDate, formatDuration, formatRelative } from '@/lib/time'
import { useAdminOverview, useAdminUsers, useIsAdmin, USERS_PAGE_SIZE } from './queries'

const SERIES = [
  { key: 'signups', title: 'Sign-ups', format: String },
  { key: 'active_users', title: 'Active users', format: String },
  { key: 'watched_seconds', title: 'Watch time', format: formatDuration },
] as const

/** "2026-11-30" as "Nov 30". */
const shortDate = (iso: string) => formatDate(iso).replace(/, \d{4}$/, '')

function LoadError({ what, retry }: { what: string; retry: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-start gap-2 text-sm">
      <p className="text-warning">Couldn&apos;t load {what}.</p>
      <Button variant="secondary" onClick={retry}>
        Try again
      </Button>
    </div>
  )
}

function Stats({ data }: { data: AdminOverview }) {
  const stats = [
    ['Users', data.total_users, `${data.new_users_7d} new in 7 days`],
    ['Active users', data.active_users_7d, 'watched in the last 7 days'],
    ['Learning paths', data.learning_paths, `${data.videos} videos imported`],
    ['Videos completed', data.completed_videos, `${data.notes} notes written`],
    [
      'Watch time',
      formatDuration(data.watched_seconds_total),
      `${formatDuration(data.watched_seconds_7d)} in 7 days`,
    ],
  ] as const
  return (
    <dl className="stat-strip lg:grid-cols-5">
      {stats.map(([label, value, caption]) => (
        <div key={label} className="stat">
          <dt className="text-sm text-text-secondary">{label}</dt>
          <dd className="stat-value">{value}</dd>
          <dd className="text-xs text-text-muted">{caption}</dd>
        </div>
      ))}
    </dl>
  )
}

/** One measure over 14 days. Each chart has its own scale, so unlike units never share an axis. */
function DailyChart({ days, series }: { days: AdminDay[]; series: (typeof SERIES)[number] }) {
  const { key, title, format } = series
  const peak = Math.max(0, ...days.map((d) => d[key]))
  const latest = days[days.length - 1]
  return (
    <section aria-label={`${title}, last 14 days`} className="card p-4">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="font-semibold">{title}</h3>
        <p className="text-sm text-text-secondary">
          Today{' '}
          <strong className="text-text-primary tabular-nums">{format(latest?.[key] ?? 0)}</strong>
        </p>
      </div>
      <p className="text-xs text-text-muted">Peak {format(peak)}</p>
      <ol className="mt-3 flex h-28 items-end gap-1">
        {days.map((d) => {
          const text = `${shortDate(d.date)}: ${format(d[key])}`
          return (
            <li
              key={d.date}
              aria-label={text}
              title={text}
              className="flex h-full flex-1 items-end"
            >
              <span
                aria-hidden
                className={`w-full rounded-sm ${d[key] ? 'bg-accent' : 'bg-surface-3'}`}
                style={{ height: d[key] ? `${Math.max(4, (d[key] / peak) * 100)}%` : '2px' }}
              />
            </li>
          )
        })}
      </ol>
      {days.length > 0 && (
        <div aria-hidden className="mt-1.5 flex justify-between text-xs text-text-muted">
          <span>{shortDate(days[0].date)}</span>
          <span>{shortDate(days[days.length - 1].date)}</span>
        </div>
      )}
    </section>
  )
}

/** Exact values for keyboard and touch users, who can't hover a bar. */
function DailyTable({ days }: { days: AdminDay[] }) {
  return (
    <details className="card p-4">
      <summary className="cursor-pointer text-sm font-medium">Daily numbers (UTC)</summary>
      <table className="mt-3 w-full text-left text-sm tabular-nums">
        <thead className="text-text-secondary">
          <tr>
            <th scope="col" className="py-1 font-medium">
              Day
            </th>
            {SERIES.map((s) => (
              <th key={s.key} scope="col" className="py-1 text-right font-medium">
                {s.title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {days.map((d) => (
            <tr key={d.date} className="border-t border-border">
              <th scope="row" className="py-1 font-normal">
                {shortDate(d.date)}
              </th>
              {SERIES.map((s) => (
                <td key={s.key} className="py-1 text-right">
                  {s.format(d[s.key])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  )
}

const COLUMNS: { label: string; numeric?: boolean; value: (u: AdminUser) => string }[] = [
  { label: 'Paths', numeric: true, value: (u) => String(u.learning_paths) },
  { label: 'Notes', numeric: true, value: (u) => String(u.notes) },
  { label: 'Watch time', numeric: true, value: (u) => formatDuration(u.watched_seconds) },
  { label: 'Joined', value: (u) => formatDate(u.created_at.slice(0, 10)) },
  {
    label: 'Last active',
    value: (u) => (u.last_active_at ? formatRelative(u.last_active_at) : 'Never'),
  },
]

/** A table on wide screens; below `md` each row stacks into a labelled card. */
function Users() {
  const [search, setSearch] = useState('')
  const [offset, setOffset] = useState(0)
  const q = useDebouncedValue(search.trim())
  const users = useAdminUsers(q, offset)
  const total = users.data?.total ?? 0
  const items = users.data?.items ?? []

  return (
    <section aria-labelledby="users-heading" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="users-heading" className="section-title">
          Users
        </h2>
        <div className="w-full sm:w-72">
          <TextField
            label="Search users"
            type="search"
            placeholder="Name or email"
            maxLength={100}
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setOffset(0)
            }}
          />
        </div>
      </div>

      {users.isPending && (
        <p role="status" className="text-sm text-text-secondary">
          Loading users…
        </p>
      )}
      {users.isError && <LoadError what="the users" retry={() => void users.refetch()} />}
      {users.isSuccess && items.length === 0 && (
        <p className="text-sm text-text-secondary">No users match that search.</p>
      )}

      {items.length > 0 && (
        <div className="card overflow-hidden">
          {/* Explicit roles keep table semantics when the stacked layout changes `display`. */}
          <table role="table" className="w-full text-left text-sm">
            <thead role="rowgroup" className="text-text-secondary max-md:sr-only">
              <tr role="row" className="border-b border-border">
                <th role="columnheader" scope="col" className="px-4 py-3 font-medium">
                  User
                </th>
                {COLUMNS.map((c) => (
                  <th
                    key={c.label}
                    role="columnheader"
                    scope="col"
                    className={`px-4 py-3 font-medium ${c.numeric ? 'text-right' : ''}`}
                  >
                    {c.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody role="rowgroup">
              {items.map((u) => (
                <tr
                  key={u.id}
                  role="row"
                  className="border-t border-border first:border-t-0 max-md:block max-md:p-4"
                >
                  <th
                    role="rowheader"
                    scope="row"
                    className="px-4 py-3 font-normal max-md:block max-md:p-0 max-md:pb-2"
                  >
                    <span className="block font-medium break-words">
                      {u.display_name || u.email.split('@')[0]}
                    </span>
                    <span className="block text-xs break-all text-text-muted">{u.email}</span>
                  </th>
                  {COLUMNS.map((c) => (
                    <td
                      key={c.label}
                      role="cell"
                      className={`px-4 py-3 whitespace-nowrap tabular-nums max-md:flex max-md:justify-between max-md:p-0 max-md:py-0.5 ${c.numeric ? 'text-right' : ''}`}
                    >
                      <span aria-hidden className="text-text-muted md:hidden">
                        {c.label}
                      </span>
                      <span>{c.value(u)}</span>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {total > 0 && (
        <div className="flex items-center justify-between gap-3">
          <p role="status" className="text-sm text-text-secondary tabular-nums">
            {offset + 1}–{offset + items.length} of {total}
          </p>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - USERS_PAGE_SIZE))}
            >
              Previous
            </Button>
            <Button
              variant="secondary"
              disabled={users.isPlaceholderData || offset + USERS_PAGE_SIZE >= total}
              onClick={() => setOffset(offset + USERS_PAGE_SIZE)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </section>
  )
}

function Dashboard() {
  useDocumentTitle('Admin')
  const overview = useAdminOverview()
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-8 p-4 sm:p-6">
      <div>
        <h1 className="page-title">Admin</h1>
        <p className="mt-1 text-text-secondary">
          How StudAura is being used. Counts only; notes and watch history stay private.
        </p>
      </div>

      {overview.isPending && (
        <p role="status" className="text-sm text-text-secondary">
          Loading platform stats…
        </p>
      )}
      {overview.isError && (
        <LoadError what="the platform stats" retry={() => void overview.refetch()} />
      )}
      {overview.data && (
        <>
          <Stats data={overview.data} />
          <section aria-labelledby="activity-heading" className="flex flex-col gap-3">
            <h2 id="activity-heading" className="section-title">
              Last 14 days
            </h2>
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
              {SERIES.map((s) => (
                <DailyChart key={s.key} days={overview.data.daily} series={s} />
              ))}
            </div>
            <DailyTable days={overview.data.daily} />
          </section>
        </>
      )}

      <Users />
    </div>
  )
}

/** Rendered inside the signed-in shell; anyone without the admin role is sent home. */
export function AdminPage() {
  return useIsAdmin() ? <Dashboard /> : <Navigate to="/" replace />
}

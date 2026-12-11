import { NavLink } from 'react-router-dom'
import { PHONE_NAV } from './nav'

/** Phone and tablet tab bar: the five places students go most, one thumb away. */
export function BottomNav() {
  return (
    <nav
      aria-label="Quick"
      className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-border bg-bg pb-[env(safe-area-inset-bottom)] lg:hidden"
    >
      {PHONE_NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) =>
            `flex flex-col items-center gap-0.5 py-2 text-[11px] font-medium ${
              isActive ? 'text-text-primary' : 'text-text-muted'
            }`
          }
        >
          {({ isActive }) => (
            <>
              <Icon className={`size-5 ${isActive ? 'text-accent' : ''}`} aria-hidden />
              {label}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  )
}

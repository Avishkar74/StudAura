import {
  BookOpen,
  House,
  ListVideo,
  Notebook,
  RotateCcw,
  Settings,
  Sparkles,
  ShieldCheck,
  Target,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  /** `end` makes "/" match only the dashboard, not every route. */
  end?: boolean
}

export const MAIN_NAV: NavItem[] = [
  { to: '/', label: 'Home', icon: House, end: true },
  { to: '/learning-paths', label: 'All Learning Paths', icon: ListVideo, end: true },
  { to: '/goals', label: 'Daily Goals', icon: Target },
  { to: '/revision', label: 'Needs Revision', icon: RotateCcw },
  { to: '/notes', label: 'My Notes', icon: Notebook },
  { to: '/ask', label: 'AI Coach', icon: Sparkles },
  { to: '/library', label: 'Saved Videos', icon: BookOpen },
]

/** The phone tab bar: short labels, the five most used places. */
export const PHONE_NAV: NavItem[] = [
  { to: '/', label: 'Home', icon: House, end: true },
  { to: '/learning-paths', label: 'Paths', icon: ListVideo },
  { to: '/revision', label: 'Revise', icon: RotateCcw },
  { to: '/notes', label: 'Notes', icon: Notebook },
  { to: '/ask', label: 'Coach', icon: Sparkles },
]

export const SETTINGS_NAV: NavItem = { to: '/settings', label: 'Settings', icon: Settings }

/** Shown to admins only. */
export const ADMIN_NAV: NavItem = { to: '/admin', label: 'Admin', icon: ShieldCheck }

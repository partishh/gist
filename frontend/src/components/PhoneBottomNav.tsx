import { CalendarDays, Home, Search, Settings } from 'lucide-react'
import { createPortal } from 'react-dom'

export type PhoneTabKey = 'home' | 'search' | 'calendar' | 'settings'

interface PhoneBottomNavProps {
  activeTab: PhoneTabKey
  showCalendarTab: boolean
  onSelectHome: () => void
  onSelectSearch: () => void
  onSelectCalendar: () => void
  onSelectSettings: () => void
}

export function PhoneBottomNav({
  activeTab,
  showCalendarTab,
  onSelectHome,
  onSelectSearch,
  onSelectCalendar,
  onSelectSettings,
}: PhoneBottomNavProps) {
  const items: Array<{
    key: PhoneTabKey
    label: string
    icon: typeof Home
    onClick: () => void
  }> = [
    { key: 'home', label: 'Home', icon: Home, onClick: onSelectHome },
    { key: 'search', label: 'Search', icon: Search, onClick: onSelectSearch },
    ...(showCalendarTab
      ? [{ key: 'calendar' as const, label: 'Calendar', icon: CalendarDays, onClick: onSelectCalendar }]
      : []),
    { key: 'settings', label: 'Settings', icon: Settings, onClick: onSelectSettings },
  ]

  const navEl = (
    <nav aria-label="Phone navigation" className="phone-bottom-nav">
      <div
        className="mx-auto grid w-full max-w-[540px] gap-1"
        style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}
      >
        {items.map((item) => {
          const Icon = item.icon
          const active = activeTab === item.key
          return (
            <button
              key={item.key}
              type="button"
              onClick={item.onClick}
              aria-current={active ? 'page' : undefined}
              className={`phone-bottom-nav-btn relative flex min-h-[46px] min-w-[44px] flex-col items-center justify-center gap-0.5 rounded-xl px-2 py-1 text-[11px] font-semibold transition-colors cursor-pointer ${
                active
                  ? 'bg-[var(--theme-accent)] text-[var(--theme-accent-ink)] shadow-xs'
                  : 'text-[var(--theme-ink-muted)] hover:text-[var(--theme-ink)]'
              }`}
            >
              <Icon className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
              <span className="truncate">{item.label}</span>
            </button>
          )
        })}
      </div>
    </nav>
  )

  if (typeof document !== 'undefined') {
    return createPortal(navEl, document.body)
  }
  return navEl
}

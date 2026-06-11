import { useLocation, useNavigate } from 'react-router-dom'
import { Bell, Search, ChevronRight, Settings, LogOut, User } from 'lucide-react'
import { useAuth } from '../../hooks/useAuth'
import { useState, useRef, useEffect } from 'react'

const breadcrumbMap: Record<string, string> = {
  dashboard: 'Dashboard', leads: 'Leads', reports: 'Reports',
  pipeline: 'Pipeline Review', admin: 'Admin',
  users: 'Users', teams: 'Teams', settings: 'Settings',
}

function getBreadcrumbs(pathname: string) {
  const parts = pathname.split('/').filter(Boolean)
  return parts.map((part, i) => ({
    label:  breadcrumbMap[part] ?? part.charAt(0).toUpperCase() + part.slice(1),
    path:   '/' + parts.slice(0, i + 1).join('/'),
    isLast: i === parts.length - 1,
  }))
}

const MOCK_NOTIFICATIONS = [
  { id: '1', text: '3 leads breached SLA', time: '2m ago',  type: 'danger' },
  { id: '2', text: 'New lead assigned to you', time: '8m ago', type: 'info' },
  { id: '3', text: 'Pipeline: 5 fuzzy matches found', time: '1h ago', type: 'warning' },
  { id: '4', text: 'Lead #1042 opted out', time: '2h ago', type: 'muted' },
]

const notifColor: Record<string, string> = {
  danger: 'var(--danger)', info: 'var(--info)', warning: 'var(--warning)', muted: 'var(--text-muted)',
}

export default function TopBar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout }  = useAuth()
  const breadcrumbs = getBreadcrumbs(location.pathname)

  const [searchVal, setSearchVal]     = useState('')
  const [showNotif, setShowNotif]     = useState(false)
  const [showProfile, setShowProfile] = useState(false)
  const notifRef   = useRef<HTMLDivElement>(null)
  const profileRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setShowNotif(false)
      if (profileRef.current && !profileRef.current.contains(e.target as Node)) setShowProfile(false)
    }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [])

  const handleSearch = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && searchVal.trim()) {
      navigate(`/leads?search=${encodeURIComponent(searchVal.trim())}`)
      setSearchVal('')
    }
  }

  const handleLogout = async () => {
    setShowProfile(false)
    await logout()
    navigate('/login')
  }

  return (
    <header style={{
      position:   'fixed',
      top:        0, right: 0, left: 0,
      height:     'var(--topbar-height)',
      background: 'var(--bg-surface)',
      borderBottom: '1px solid var(--border)',
      display:    'flex',
      alignItems: 'center',
      padding:    '0 20px',
      gap:        14,
      zIndex:     50,
      boxShadow: 'none'
    }}>

      {/* Breadcrumb */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: 6,
        flex: 1, minWidth: 0,
      }}>
        {breadcrumbs.map((crumb, i) => (
          <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            {i > 0 && <ChevronRight size={11} color="var(--text-muted)" />}
            <span
              onClick={() => !crumb.isLast && navigate(crumb.path)}
              style={{
                fontSize:   13,
                fontWeight: crumb.isLast ? 600 : 400,
                color:      crumb.isLast ? 'var(--text-primary)' : 'var(--text-secondary)',
                cursor:     crumb.isLast ? 'default' : 'pointer',
                transition: 'color 0.15s',
              }}
              onMouseEnter={e => { if (!crumb.isLast) (e.currentTarget.style.color = 'var(--text-primary)') }}
              onMouseLeave={e => { if (!crumb.isLast) (e.currentTarget.style.color = 'var(--text-secondary)') }}
            >
              {crumb.label}
            </span>
          </div>
        ))}
      </div>

      {/* Search */}
      <div style={{ position: 'relative', width: 280 }}>
        <Search size={13} style={{
          position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)',
          color: 'var(--text-muted)', pointerEvents: 'none',
        }} />
        <input
          style={{
            width: '100%', height: 36,
            paddingLeft: 34, paddingRight: 50,
            background: 'var(--bg-input)',
            border: '1px solid var(--border)',
            borderRadius: 10, color: 'var(--text-primary)',
            fontSize: 13, outline: 'none',
            transition: 'all 0.2s',
          }}
          placeholder="Search leads..."
          value={searchVal}
          onChange={e => setSearchVal(e.target.value)}
          onKeyDown={handleSearch}
          onFocus={e => {
            (e.target as HTMLInputElement).style.borderColor = 'var(--border-accent)'
            ;(e.target as HTMLInputElement).style.background = 'var(--bg-surface)'
          }}
          onBlur={e => {
            (e.target as HTMLInputElement).style.borderColor = 'var(--border)'
            ;(e.target as HTMLInputElement).style.background = 'var(--bg-input)'
          }}
        />
        <span style={{
          position: 'absolute', right: 10, top: '50%', transform: 'translateY(-50%)',
          fontSize: 10, fontWeight: 600, color: 'var(--text-muted)',
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 5, padding: '1px 5px', letterSpacing: '0.04em',
          pointerEvents: 'none',
        }}>
          ⏎
        </span>
      </div>

      {/* Notifications */}
      <div ref={notifRef} style={{ position: 'relative' }}>
        <button
          onClick={() => { setShowNotif(v => !v); setShowProfile(false) }}
          style={{
            width: 36, height: 36, borderRadius: 9,
            background: showNotif ? 'var(--border)' : 'var(--bg-input)',
            border: `1px solid ${showNotif ? 'var(--border-strong)' : 'var(--border)'}`,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            cursor: 'pointer', position: 'relative', transition: 'all 0.15s',
            color: 'var(--text-secondary)',
          }}
        >
          <Bell size={15} />
          <span style={{
            position: 'absolute', top: 7, right: 7,
            width: 7, height: 7, borderRadius: '50%',
            background: 'var(--danger)',
            border: '1.5px solid var(--bg-surface)',
          }} />
        </button>

        {showNotif && (
          <div className="animate-slide-down" style={{
            position: 'absolute', top: 'calc(100% + 8px)', right: 0,
            width: 310, zIndex: 200,
            background: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 14,
            boxShadow: 'var(--shadow-lg)',
            overflow: 'hidden',
          }}>
            <div style={{
              padding: '12px 16px',
              borderBottom: '1px solid var(--border)',
              display: 'flex', alignItems: 'center', justifyContent: 'space-between',
            }}>
              <span style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)' }}>
                Notifications
              </span>
              <span style={{
                fontSize: 10, fontWeight: 700,
                background: 'var(--danger-muted)', color: 'var(--danger)',
                padding: '2px 7px', borderRadius: 99,
              }}>
                {MOCK_NOTIFICATIONS.length} new
              </span>
            </div>
            {MOCK_NOTIFICATIONS.map((n, i) => (
              <div
                key={n.id}
                style={{
                  padding: '11px 16px',
                  borderBottom: i < MOCK_NOTIFICATIONS.length - 1 ? '1px solid var(--border)' : 'none',
                  display: 'flex', gap: 10, alignItems: 'flex-start',
                  cursor: 'pointer', transition: 'background 0.15s',
                }}
                onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
              >
                <div style={{
                  width: 7, height: 7, borderRadius: '50%',
                  background: notifColor[n.type],
                  marginTop: 5, flexShrink: 0,
                }} />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, color: 'var(--text-primary)' }}>{n.text}</div>
                  <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>{n.time}</div>
                </div>
              </div>
            ))}
            <div style={{ padding: '10px 16px', borderTop: '1px solid var(--border)' }}>
              <button style={{
                width: '100%', padding: '7px',
                background: 'none', border: 'none',
                fontSize: 12, color: 'var(--text-secondary)',
                cursor: 'pointer', transition: 'color 0.15s',
              }}
              onMouseEnter={e => (e.currentTarget.style.color = 'var(--text-primary)')}
              onMouseLeave={e => (e.currentTarget.style.color = 'var(--text-secondary)')}
              >
                View all notifications
              </button>
            </div>
          </div>
        )}
      </div>

      {/* User menu */}
      <div ref={profileRef} style={{ position: 'relative' }}>
        <button
          onClick={() => { setShowProfile(v => !v); setShowNotif(false) }}
          style={{
            display: 'flex', alignItems: 'center', gap: 8,
            background: showProfile ? 'var(--border)' : 'var(--bg-input)',
            border: `1px solid ${showProfile ? 'var(--border-accent)' : 'var(--border)'}`,
            borderRadius: 10,
            padding: '5px 10px 5px 6px',
            cursor: 'pointer', transition: 'all 0.2s',
          }}
          onMouseEnter={e => {
            (e.currentTarget.style.borderColor = 'var(--border-accent)')
            ;(e.currentTarget.style.background = 'var(--border)')
          }}
          onMouseLeave={e => {
            if (!showProfile) {
              (e.currentTarget.style.borderColor = 'var(--border)')
              ;(e.currentTarget.style.background = 'var(--bg-input)')
            }
          }}
        >
          <div style={{
            width: 26, height: 26,
            background: 'var(--color-ember)',
            borderRadius: 'var(--radius-md)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 10, fontWeight: 800, color: '#fff',
          }}>
            {user ? `${user.first_name?.[0] ?? ''}${user.last_name?.[0] ?? ''}`.toUpperCase() || 'U' : 'U'}
          </div>
          <div style={{ textAlign: 'left' }}>
            <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)', lineHeight: 1.2 }}>
              {`${user?.first_name ?? ''} ${user?.last_name ?? ''}`.trim() || 'User'}
            </div>
            <div style={{ fontSize: 10, color: 'var(--text-secondary)', textTransform: 'capitalize' }}>
              {user?.role?.replace('_', ' ') ?? 'Agent'}
            </div>
          </div>
        </button>

        {showProfile && (
          <div className="animate-slide-down" style={{
            position: 'absolute', top: 'calc(100% + 8px)', right: 0,
            width: 190, zIndex: 200,
            background: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 12,
            boxShadow: 'var(--shadow-lg)',
            overflow: 'hidden',
          }}>
            {/* Profile header */}
            <div style={{
              padding: '14px 14px 10px',
              borderBottom: '1px solid var(--border)',
            }}>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                {`${user?.first_name ?? ''} ${user?.last_name ?? ''}`.trim() || 'User'}
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>
                {user?.role?.replace('_', ' ') ?? 'Agent'}
              </div>
            </div>

            {/* Menu items */}
            {[
              { label: 'Profile', icon: User, action: () => { setShowProfile(false); navigate('/settings') } },
              { label: 'Settings', icon: Settings, action: () => { setShowProfile(false); navigate('/settings') } },
            ].map(item => (
              <button
                key={item.label}
                onClick={item.action}
                style={{
                  width: '100%', display: 'flex', alignItems: 'center', gap: 10,
                  padding: '10px 14px',
                  background: 'none', border: 'none',
                  fontSize: 13, color: 'var(--text-secondary)',
                  cursor: 'pointer', transition: 'all 0.15s',
                  textAlign: 'left',
                }}
                onMouseEnter={e => {
                  (e.currentTarget.style.background = 'var(--bg-input)')
                  ;(e.currentTarget.style.color = 'var(--text-primary)')
                }}
                onMouseLeave={e => {
                  (e.currentTarget.style.background = 'none')
                  ;(e.currentTarget.style.color = 'var(--text-secondary)')
                }}
              >
                <item.icon size={14} style={{ opacity: 0.7 }} />
                {item.label}
              </button>
            ))}

            {/* Logout divider + button */}
            <div style={{ borderTop: '1px solid var(--border)' }}>
              <button
                onClick={handleLogout}
                style={{
                  width: '100%', display: 'flex', alignItems: 'center', gap: 10,
                  padding: '10px 14px',
                  background: 'none', border: 'none',
                  fontSize: 13, color: 'var(--danger)',
                  cursor: 'pointer', transition: 'all 0.15s',
                  textAlign: 'left',
                }}
                onMouseEnter={e => {
                  (e.currentTarget.style.background = 'var(--danger-muted)')
                  ;(e.currentTarget.style.color = 'var(--danger)')
                }}
                onMouseLeave={e => {
                  (e.currentTarget.style.background = 'none')
                  ;(e.currentTarget.style.color = 'var(--danger)')
                }}
              >
                <LogOut size={14} style={{ opacity: 0.8 }} />
                Sign out
              </button>
            </div>
          </div>
        )}
      </div>
    </header>
  )
}

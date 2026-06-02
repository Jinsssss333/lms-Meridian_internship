import { useLocation, useNavigate } from 'react-router-dom'
import { Bell, Search, ChevronRight, Home } from 'lucide-react'
import { useAuth } from '../../hooks/useAuth'
import { useState, useRef, useEffect } from 'react'

const breadcrumbMap: Record<string, string> = {
  dashboard:    'Dashboard',
  leads:        'Leads',
  reports:      'Reports',
  pipeline:     'Pipeline Review',
  admin:        'Admin',
  users:        'Users',
  teams:        'Teams',
  settings:     'Settings',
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
  { id: '3', text: 'Pipeline review: 5 fuzzy matches', time: '1h ago', type: 'warning' },
  { id: '4', text: 'Lead #1042 opted out', time: '2h ago', type: 'muted' },
]

export default function TopBar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { user }  = useAuth()
  const breadcrumbs = getBreadcrumbs(location.pathname)

  const [searchVal, setSearchVal]       = useState('')
  const [showNotif, setShowNotif]       = useState(false)
  const [showProfile, setShowProfile]   = useState(false)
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

  const notifColor: Record<string, string> = {
    danger: 'var(--danger)', info: 'var(--info)', warning: 'var(--warning)', muted: 'var(--text-muted)',
  }

  return (
    <header style={{
      position:   'fixed',
      top:        0,
      right:      0,
      left:       0,
      height:     'var(--topbar-height)',
      background: 'rgba(10,10,20,0.8)',
      backdropFilter: 'blur(20px)',
      borderBottom: '1px solid var(--border)',
      display:    'flex',
      alignItems: 'center',
      padding:    '0 24px',
      gap:        16,
      zIndex:     50,
    }}>

      {/* Breadcrumb */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: 6,
        flex: 1, minWidth: 0,
      }}>
        <Home size={14} color="var(--text-muted)" />
        {breadcrumbs.map((crumb, i) => (
          <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            {i > 0 && <ChevronRight size={12} color="var(--text-disabled)" />}
            <span style={{
              fontSize:   13,
              fontWeight: crumb.isLast ? 600 : 400,
              color:      crumb.isLast ? 'var(--text-primary)' : 'var(--text-muted)',
              cursor:     crumb.isLast ? 'default' : 'pointer',
            }}
            onClick={() => !crumb.isLast && navigate(crumb.path)}
            >
              {crumb.label}
            </span>
          </div>
        ))}
      </div>

      {/* Search bar */}
      <div style={{ position: 'relative', maxWidth: 360, flex: 1 }}>
        <Search size={14} style={{
          position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)',
          color: 'var(--text-muted)', pointerEvents: 'none',
        }} />
        <input
          className="input"
          style={{ paddingLeft: 36, paddingRight: 12, height: 38, fontSize: 13 }}
          placeholder="Search leads... (⏎)"
          value={searchVal}
          onChange={e => setSearchVal(e.target.value)}
          onKeyDown={handleSearch}
        />
      </div>

      {/* Notifications */}
      <div ref={notifRef} style={{ position: 'relative' }}>
        <button
          className="btn btn-ghost btn-icon"
          onClick={() => { setShowNotif(v => !v); setShowProfile(false) }}
          style={{ position: 'relative' }}
        >
          <Bell size={18} />
          <span style={{
            position: 'absolute', top: 6, right: 6,
            width: 8, height: 8, borderRadius: '50%',
            background: 'var(--danger)', border: '2px solid var(--bg-base)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }} />
        </button>

        {showNotif && (
          <div className="animate-slide-down" style={{
            position: 'absolute', top: 'calc(100% + 8px)', right: 0,
            width: 320, zIndex: 200,
            background: 'var(--bg-surface)',
            border: '1px solid var(--border-strong)',
            borderRadius: 'var(--radius-lg)',
            boxShadow: 'var(--shadow-xl)',
            overflow: 'hidden',
          }}>
            <div style={{
              padding: '12px 16px',
              borderBottom: '1px solid var(--border)',
              display: 'flex', alignItems: 'center', justifyContent: 'space-between',
            }}>
              <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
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
            {MOCK_NOTIFICATIONS.map(n => (
              <div key={n.id} style={{
                padding: '12px 16px',
                borderBottom: '1px solid var(--border)',
                display: 'flex', gap: 10, alignItems: 'flex-start',
                cursor: 'pointer',
                transition: 'background 0.15s',
              }}
              onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-card)')}
              onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
              >
                <div style={{
                  width: 8, height: 8, borderRadius: '50%',
                  background: notifColor[n.type],
                  marginTop: 4, flexShrink: 0,
                }} />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, color: 'var(--text-primary)' }}>{n.text}</div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>{n.time}</div>
                </div>
              </div>
            ))}
            <div style={{ padding: '10px 16px', textAlign: 'center' }}>
              <button className="btn btn-ghost" style={{ fontSize: 12, width: '100%' }}>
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
            background: 'var(--bg-card)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '6px 12px 6px 6px',
            cursor: 'pointer',
            transition: 'all 0.2s',
          }}
          onMouseEnter={e => (e.currentTarget.style.borderColor = 'var(--accent-primary)')}
          onMouseLeave={e => (e.currentTarget.style.borderColor = 'var(--border)')}
        >
          <div style={{
            width: 28, height: 28,
            background: 'var(--grad-primary)',
            borderRadius: '50%',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 11, fontWeight: 700, color: '#fff',
          }}>
            {user
              ? `${user.first_name?.[0] ?? ''}${user.last_name?.[0] ?? ''}`.toUpperCase() || 'U'
              : 'U'}
          </div>
          <div style={{ textAlign: 'left' }}>
            <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)', lineHeight: 1.2 }}>
              {`${user?.first_name ?? ''} ${user?.last_name ?? ''}`.trim() || 'User'}
            </div>
            <div style={{ fontSize: 10, color: 'var(--text-muted)', textTransform: 'capitalize' }}>
              {user?.role?.replace('_', ' ') ?? 'Agent'}
            </div>
          </div>
        </button>

        {showProfile && (
          <div className="animate-slide-down" style={{
            position: 'absolute', top: 'calc(100% + 8px)', right: 0,
            width: 200, zIndex: 200,
            background: 'var(--bg-surface)',
            border: '1px solid var(--border-strong)',
            borderRadius: 'var(--radius-lg)',
            boxShadow: 'var(--shadow-xl)',
            overflow: 'hidden',
            padding: '6px',
          }}>
            {[
              { label: 'My Profile', action: () => {} },
              { label: 'Settings', action: () => navigate('/settings') },
              { label: 'Keyboard Shortcuts', action: () => {} },
            ].map(item => (
              <button key={item.label}
                onClick={() => { item.action(); setShowProfile(false) }}
                style={{
                  display: 'block', width: '100%', textAlign: 'left',
                  padding: '8px 12px', borderRadius: 'var(--radius-sm)',
                  background: 'transparent', border: 'none', cursor: 'pointer',
                  fontSize: 13, color: 'var(--text-secondary)',
                  transition: 'all 0.15s',
                }}
                onMouseEnter={e => {
                  e.currentTarget.style.background = 'var(--bg-card)'
                  e.currentTarget.style.color = 'var(--text-primary)'
                }}
                onMouseLeave={e => {
                  e.currentTarget.style.background = 'transparent'
                  e.currentTarget.style.color = 'var(--text-secondary)'
                }}
              >
                {item.label}
              </button>
            ))}
          </div>
        )}
      </div>
    </header>
  )
}

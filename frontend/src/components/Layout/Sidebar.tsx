import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, Users, UserCheck, BarChart3,
  GitBranch, Settings, ChevronLeft, ChevronRight,
  LogOut, Shield, Zap, UsersRound,
  RefreshCw, Send, Calendar, CheckSquare, Tag, Bookmark, Mail, MessageCircle, Globe, Target, Menu,
} from 'lucide-react'
import { useAuth } from '../../hooks/useAuth'

interface SidebarProps {
  collapsed: boolean
  onToggle: () => void
}

interface NavItem {
  label: string
  icon:  React.ElementType
  to:    string
  roles?: string[]
}

interface NavSection {
  title:  string
  roles?: string[]
  items:  NavItem[]
}

const navSections: NavSection[] = [
  {
    title: 'Main',
    items: [
      { label: 'Dashboard', icon: LayoutDashboard, to: '/dashboard' },
    ],
  },
  {
    title: 'Leads',
    items: [
      { label: 'All Leads',         icon: UserCheck,   to: '/leads' },
      { label: 'Fresh Followup',    icon: Zap,         to: '/leads/fresh' },
      { label: 'Repeat Followup',   icon: RefreshCw,   to: '/leads/repeat' },
      { label: 'Bulk Followup',     icon: Send,        to: '/leads/bulk' },
      { label: 'My Today Followup', icon: Calendar,    to: '/leads/today' },
    ],
  },
  {
    title: 'Tasks',
    items: [
      { label: 'Tasks List',    icon: CheckSquare, to: '/tasks' },
      { label: 'Task Category', icon: Tag,         to: '/tasks/categories' },
      { label: 'Label Master',  icon: Bookmark,    to: '/tasks/labels' },
    ],
  },
  {
    title: 'Templates',
    items: [
      { label: 'Email Templates',    icon: Mail,          to: '/templates/email' },
      { label: 'WhatsApp Templates', icon: MessageCircle, to: '/templates/whatsapp' },
    ],
  },
  {
    title: 'Analytics',
    items: [
      { label: 'Reports',         icon: BarChart3, to: '/reports' },
      { label: 'Pipeline Review', icon: GitBranch, to: '/pipeline' },
    ],
  },
  {
    title: 'Master',
    roles: ['Admin', 'Sales Head', 'Manager'],
    items: [
      { label: 'Lead Source', icon: Globe,  to: '/master/lead-sources' },
      { label: 'Lead For',    icon: Target, to: '/master/lead-for' },
    ],
  },
  {
    title: 'Admin',
    roles: ['Admin'],
    items: [
      { label: 'Users',                icon: Users,      to: '/admin/users' },
      { label: 'Teams',                icon: UsersRound, to: '/admin/teams' },
      { label: 'Assign Functionality', icon: Shield,     to: '/admin/permissions' },
      { label: 'Assign Menu',          icon: Menu,       to: '/admin/menu' },
    ],
  },
]

function getInitials(name: string) {
  return name.split(' ').map(n => n[0]).join('').slice(0, 2).toUpperCase()
}

function getRoleColor(role: string): string {
  switch (role) {
    case 'Admin':          return 'var(--accent-purple)'
    case 'TL':
    case 'Sales Head':     return 'var(--info)'
    case 'Sales Executive': return 'var(--success)'
    default:               return 'var(--text-muted)'
  }
}

function getRoleLabel(role: string) {
  const map: Record<string, string> = {
    'Admin': 'Admin', 'TL': 'TL',
    'Sales Head': 'Head', 'Sales Executive': 'Exec',
  }
  return map[role] ?? role
}

export default function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const visibleSections = navSections.filter(section =>
    !section.roles || (user && section.roles.includes(user.role as string))
  )

  return (
    <aside style={{
      position:   'fixed',
      top:        0, left: 0, bottom: 0,
      width:      collapsed ? 'var(--sidebar-collapsed)' : 'var(--sidebar-width)',
      background: 'var(--bg-surface)',
      borderRight: '1px solid var(--border)',
      display:    'flex',
      flexDirection: 'column',
      transition: 'width 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
      overflow:   'hidden',
      zIndex:     100,
      boxShadow: 'var(--shadow-sm)'
    }}>

      {/* Logo */}
      <div style={{
        display:    'flex',
        alignItems: 'center',
        justifyContent: collapsed ? 'center' : 'space-between',
        padding:    collapsed ? '0' : '0 16px',
        borderBottom: '1px solid var(--border)',
        flexShrink: 0,
        height:     'var(--topbar-height)',
      }}>
        {collapsed ? (
          <button
            onClick={onToggle}
            style={{
              width: '100%', height: '100%',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              background: 'none', border: 'none', cursor: 'pointer',
            }}
          >
            <div style={{
              width: 32, height: 32,
              background: 'var(--grad-primary)',
              borderRadius: 9,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: 'var(--shadow-glow-sm)',
            }}>
              <Zap size={16} color="#fff" />
            </div>
          </button>
        ) : (
          <>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <div style={{
                width: 32, height: 32,
                background: 'var(--grad-primary)',
                borderRadius: 9,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                boxShadow: 'var(--shadow-glow-sm)',
                flexShrink: 0,
              }}>
                <Zap size={16} color="#fff" />
              </div>
              <div>
                <div style={{ fontWeight: 800, fontSize: 15, color: 'var(--text-primary)', letterSpacing: '-0.02em', lineHeight: 1.2 }}>
                  Hilite LMS
                </div>
                <div style={{ fontSize: 10, color: 'var(--text-muted)', letterSpacing: '0.08em', textTransform: 'uppercase' }}>
                  Lead Management System
                </div>
              </div>
            </div>
            <button
              onClick={onToggle}
              style={{
                width: 28, height: 28, borderRadius: 8,
                background: 'var(--bg-input)',
                border: '1px solid var(--border)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                cursor: 'pointer', color: 'var(--text-secondary)',
                transition: 'all 0.15s', flexShrink: 0,
              }}
              onMouseEnter={e => {
                (e.currentTarget.style.background = 'var(--border)')
                ;(e.currentTarget.style.color = 'var(--text-primary)')
              }}
              onMouseLeave={e => {
                (e.currentTarget.style.background = 'var(--bg-input)')
                ;(e.currentTarget.style.color = 'var(--text-secondary)')
              }}
            >
              <ChevronLeft size={13} />
            </button>
          </>
        )}
      </div>

      {/* Navigation */}
      <nav style={{ flex: 1, overflowY: 'auto', padding: '10px 8px' }}>
        {visibleSections.map((section) => {
          const visibleItems = section.items.filter(item =>
            !item.roles || (user && item.roles.includes(user.role as string))
          )
          if (visibleItems.length === 0) return null

          return (
            <div key={section.title} style={{ marginBottom: 4 }}>
              {!collapsed && (
                <div style={{
                  fontSize: 10, fontWeight: 700,
                  color: 'var(--text-muted)',
                  textTransform: 'uppercase', letterSpacing: '0.1em',
                  padding: '10px 10px 4px',
                }}>
                  {section.title}
                </div>
              )}

              {visibleItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end
                  title={collapsed ? item.label : undefined}
                  style={({ isActive }) => ({
                    display:    'flex',
                    alignItems: 'center',
                    gap:        10,
                    padding:    collapsed ? '10px 0' : '9px 12px',
                    margin:     '2px 0',
                    borderRadius: 9,
                    textDecoration: 'none',
                    fontSize:   13.5,
                    fontWeight: isActive ? 600 : 500,
                    color:      isActive ? '#fff' : 'var(--text-secondary)',
                    background: isActive ? 'var(--grad-primary)' : 'transparent',
                    boxShadow:  isActive ? 'var(--shadow-glow-sm)' : 'none',
                    transition: 'all 0.18s ease',
                    justifyContent: collapsed ? 'center' : 'flex-start',
                  })}
                >
                  {({ isActive }) => (
                    <>
                      <item.icon
                        size={17}
                        style={{ flexShrink: 0, opacity: isActive ? 1 : 0.65 }}
                      />
                      {!collapsed && (
                        <span style={{ transition: 'opacity 0.2s' }}>{item.label}</span>
                      )}
                      {!collapsed && isActive && (
                        <div style={{
                          marginLeft: 'auto',
                          width: 5, height: 5, borderRadius: '50%',
                          background: 'rgba(255,255,255,0.6)',
                          flexShrink: 0,
                        }} />
                      )}
                    </>
                  )}
                </NavLink>
              ))}
            </div>
          )
        })}
      </nav>

      {/* Settings */}
      <div style={{ padding: '6px 8px', borderTop: '1px solid var(--border)' }}>
        <NavLink
          to="/settings"
          title={collapsed ? 'Settings' : undefined}
          style={({ isActive }) => ({
            display:    'flex',
            alignItems: 'center',
            gap:        10,
            padding:    collapsed ? '10px 0' : '9px 12px',
            borderRadius: 9,
            textDecoration: 'none',
            fontSize:   13.5,
            fontWeight: isActive ? 600 : 500,
            color:      isActive ? '#fff' : 'var(--text-secondary)',
            background: isActive ? 'var(--grad-primary)' : 'transparent',
            transition: 'all 0.18s ease',
            justifyContent: collapsed ? 'center' : 'flex-start',
          })}
        >
          {({ isActive }) => (
            <>
              <Settings size={17} style={{ flexShrink: 0, opacity: isActive ? 1 : 0.65 }} />
              {!collapsed && <span>Settings</span>}
            </>
          )}
        </NavLink>
      </div>

      {/* User profile */}
      <div style={{ padding: '10px 8px 12px', borderTop: '1px solid var(--border)', flexShrink: 0 }}>
        <div style={{
          padding:    collapsed ? '10px 0' : '10px 12px',
          borderRadius: 10,
          background: 'var(--bg-input)',
          border: '1px solid var(--border)',
          display:    'flex',
          alignItems: 'center',
          gap:        10,
          justifyContent: collapsed ? 'center' : 'flex-start',
        }}>
          {/* Avatar */}
          <div style={{
            width: 30, height: 30,
            background: 'var(--grad-primary)',
            borderRadius: '50%',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 11, fontWeight: 800, color: '#fff',
            flexShrink: 0, letterSpacing: '0.02em',
          }}>
            {user ? getInitials(`${user.first_name} ${user.last_name ?? ''}`.trim()) : 'U'}
          </div>

          {!collapsed && user && (
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{
                fontSize: 13, fontWeight: 600, color: 'var(--text-primary)',
                overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
              }}>
                {`${user.first_name} ${user.last_name ?? ''}`.trim()}
              </div>
              <div style={{
                display: 'inline-flex', alignItems: 'center', gap: 4,
                fontSize: 10, fontWeight: 700, marginTop: 2,
                color: getRoleColor(user.role),
              }}>
                <Shield size={8} />
                {getRoleLabel(user.role)}
              </div>
            </div>
          )}

          {!collapsed && (
            <button
              onClick={handleLogout}
              title="Logout"
              style={{
                width: 28, height: 28, borderRadius: 7, flexShrink: 0,
                background: 'var(--bg-surface)',
                border: '1px solid var(--border)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                cursor: 'pointer', color: 'var(--text-secondary)',
                transition: 'all 0.15s',
              }}
              onMouseEnter={e => {
                (e.currentTarget.style.background = 'var(--danger-muted)')
                ;(e.currentTarget.style.color = 'var(--danger)')
                ;(e.currentTarget.style.borderColor = 'var(--danger)')
              }}
              onMouseLeave={e => {
                (e.currentTarget.style.background = 'var(--bg-surface)')
                ;(e.currentTarget.style.color = 'var(--text-secondary)')
                ;(e.currentTarget.style.borderColor = 'var(--border)')
              }}
            >
              <LogOut size={13} />
            </button>
          )}
        </div>

        {collapsed && (
          <button
            onClick={handleLogout}
            title="Logout"
            style={{
              width: '100%', marginTop: 6, padding: '8px 0',
              display: 'flex', justifyContent: 'center',
              background: 'none', border: 'none', cursor: 'pointer',
              color: 'var(--text-secondary)', transition: 'color 0.15s',
            }}
            onMouseEnter={e => (e.currentTarget.style.color = 'var(--danger)')}
            onMouseLeave={e => (e.currentTarget.style.color = 'var(--text-secondary)')}
          >
            <LogOut size={14} />
          </button>
        )}
      </div>
    </aside>
  )
}

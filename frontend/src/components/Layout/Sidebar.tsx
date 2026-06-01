import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, Users, UserCheck, BarChart3,
  GitBranch, Settings, ChevronLeft, ChevronRight,
  LogOut, Shield, Zap, UsersRound,
} from 'lucide-react'
import { useAuth } from '../../hooks/useAuth'
import clsx from 'clsx'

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
  items:  NavItem[]
}

const navSections: NavSection[] = [
  {
    title: 'Main',
    items: [
      { label: 'Dashboard', icon: LayoutDashboard, to: '/dashboard' },
      { label: 'Leads',     icon: UserCheck,        to: '/leads' },
    ],
  },
  {
    title: 'Analytics',
    items: [
      { label: 'Reports',          icon: BarChart3, to: '/reports' },
      { label: 'Pipeline Review',  icon: GitBranch, to: '/pipeline' },
    ],
  },
  {
    title: 'Admin',
    items: [
      {
        label: 'Users',
        icon: Users,
        to: '/admin/users',
        roles: ['Admin', 'Sales Head', 'TL'] as string[],
      },
      {
        label: 'Teams',
        icon: UsersRound,
        to: '/admin/teams',
        roles: ['Admin', 'Sales Head', 'TL'] as string[],
      },
    ],
  },
]

function getInitials(name: string) {
  return name.split(' ').map(n => n[0]).join('').slice(0, 2).toUpperCase()
}

function getRoleBadgeStyle(role: string): React.CSSProperties {
  switch (role) {
    case 'Admin':
      return { background: 'rgba(99,102,241,0.2)', color: '#a78bfa' }
    case 'TL':
    case 'Sales Head':
      return { background: 'rgba(6,182,212,0.2)', color: '#22d3ee' }
    case 'Sales Executive':
      return { background: 'rgba(16,185,129,0.2)', color: '#34d399' }
    default:
      return { background: 'rgba(90,90,122,0.2)', color: '#9090b0' }
  }
}

function getRoleLabel(role: string) {
  switch (role) {
    case 'Admin': return 'Admin'
    case 'TL': return 'TL'
    case 'Sales Head': return 'Head'
    case 'Sales Executive': return 'Executive'
    default: return String(role)
  }
}

export default function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <aside style={{
      position:   'fixed',
      top:        0,
      left:       0,
      bottom:     0,
      width:      collapsed ? 'var(--sidebar-collapsed)' : 'var(--sidebar-width)',
      background: 'rgba(10,10,20,0.95)',
      backdropFilter: 'blur(20px)',
      borderRight: '1px solid var(--border)',
      display:    'flex',
      flexDirection: 'column',
      transition: 'width 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
      overflow:   'hidden',
      zIndex:     100,
    }}>

      {/* Logo */}
      <div style={{
        display:    'flex',
        alignItems: 'center',
        justifyContent: collapsed ? 'center' : 'space-between',
        padding:    collapsed ? '20px 0' : '20px 20px',
        borderBottom: '1px solid var(--border)',
        flexShrink: 0,
        height:     'var(--topbar-height)',
      }}>
        {!collapsed && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{
              width: 34, height: 34,
              background: 'var(--grad-primary)',
              borderRadius: 10,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 0 16px rgba(99,102,241,0.4)',
              flexShrink: 0,
            }}>
              <Zap size={18} color="#fff" />
            </div>
            <div>
              <div style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '-0.02em' }}>
                LeadPulse
              </div>
              <div style={{ fontSize: 10, color: 'var(--text-muted)', letterSpacing: '0.1em', textTransform: 'uppercase' }}>
                CRM Platform
              </div>
            </div>
          </div>
        )}

        {collapsed && (
          <div style={{
            width: 34, height: 34,
            background: 'var(--grad-primary)',
            borderRadius: 10,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            boxShadow: '0 0 16px rgba(99,102,241,0.4)',
          }}>
            <Zap size={18} color="#fff" />
          </div>
        )}

        {!collapsed && (
          <button
            onClick={onToggle}
            className="btn btn-ghost btn-icon btn-icon-sm"
            title="Collapse sidebar"
          >
            <ChevronLeft size={14} />
          </button>
        )}
      </div>

      {/* Expand button when collapsed */}
      {collapsed && (
        <button
          onClick={onToggle}
          className="btn btn-ghost"
          style={{
            width: '100%', borderRadius: 0, padding: '8px 0',
            borderBottom: '1px solid var(--border)',
            display: 'flex', justifyContent: 'center',
          }}
          title="Expand sidebar"
        >
          <ChevronRight size={14} />
        </button>
      )}

      {/* Navigation */}
      <nav style={{ flex: 1, overflowY: 'auto', padding: '12px 0' }}>
        {navSections.map((section) => {
          const visibleItems = section.items.filter(item =>
            !item.roles || (user && item.roles.includes(user.role as string))
          )
          if (visibleItems.length === 0) return null

          return (
            <div key={section.title} style={{ marginBottom: 8 }}>
              {!collapsed && (
                <div style={{
                  fontSize: 10,
                  fontWeight: 700,
                  color: 'var(--text-disabled)',
                  textTransform: 'uppercase',
                  letterSpacing: '0.1em',
                  padding: '8px 20px 4px',
                }}>
                  {section.title}
                </div>
              )}

              {visibleItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  style={({ isActive }) => ({
                    display:    'flex',
                    alignItems: 'center',
                    gap:        12,
                    padding:    collapsed ? '10px 0' : '10px 16px',
                    margin:     collapsed ? '2px 8px' : '2px 8px',
                    borderRadius: 10,
                    textDecoration: 'none',
                    fontSize:   14,
                    fontWeight: isActive ? 600 : 400,
                    color:      isActive ? '#fff' : 'var(--text-secondary)',
                    background: isActive
                      ? 'var(--grad-primary)'
                      : 'transparent',
                    boxShadow:  isActive ? 'var(--shadow-glow-sm)' : 'none',
                    transition: 'all 0.2s ease',
                    justifyContent: collapsed ? 'center' : 'flex-start',
                    position: 'relative',
                  })}
                  title={collapsed ? item.label : undefined}
                >
                  {({ isActive }) => (
                    <>
                      <item.icon
                        size={18}
                        style={{ flexShrink: 0, opacity: isActive ? 1 : 0.7 }}
                      />
                      {!collapsed && <span>{item.label}</span>}
                    </>
                  )}
                </NavLink>
              ))}
            </div>
          )
        })}
      </nav>

      {/* Settings link */}
      <div style={{ padding: '8px', borderTop: '1px solid var(--border)' }}>
        <NavLink
          to="/settings"
          style={({ isActive }) => ({
            display:    'flex',
            alignItems: 'center',
            gap:        12,
            padding:    collapsed ? '10px 0' : '10px 16px',
            borderRadius: 10,
            textDecoration: 'none',
            fontSize:   14,
            fontWeight: isActive ? 600 : 400,
            color:      isActive ? '#fff' : 'var(--text-secondary)',
            background: isActive ? 'var(--grad-primary)' : 'transparent',
            boxShadow:  isActive ? 'var(--shadow-glow-sm)' : 'none',
            transition: 'all 0.2s ease',
            justifyContent: collapsed ? 'center' : 'flex-start',
          })}
          title={collapsed ? 'Settings' : undefined}
        >
          {({ isActive }) => (
            <>
              <Settings size={18} style={{ flexShrink: 0, opacity: isActive ? 1 : 0.7 }} />
              {!collapsed && <span>Settings</span>}
            </>
          )}
        </NavLink>
      </div>

      {/* User profile */}
      <div style={{
        padding:    '12px',
        borderTop:  '1px solid var(--border)',
        flexShrink: 0,
      }}>
        <div
          className={clsx('glass-card-static')}
          style={{
            padding:    collapsed ? '10px 0' : '12px',
            borderRadius: 10,
            display:    'flex',
            alignItems: 'center',
            gap:        10,
            justifyContent: collapsed ? 'center' : 'flex-start',
          }}
        >
          {/* Avatar */}
          <div style={{
            width: 32, height: 32,
            background: 'var(--grad-primary)',
            borderRadius: '50%',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 12, fontWeight: 700, color: '#fff',
            flexShrink: 0,
          }}>
            {user ? getInitials(`${user.first_name} ${user.last_name ?? ''}`.trim()) : 'U'}
          </div>

          {!collapsed && user && (
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{
                fontSize: 13, fontWeight: 600,
                color: 'var(--text-primary)',
                overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
              }}>
                {`${user.first_name} ${user.last_name ?? ''}`.trim()}
              </div>
              <div style={{
                display: 'inline-flex', alignItems: 'center',
                padding: '1px 6px',
                borderRadius: 4,
                fontSize: 10, fontWeight: 700,
                marginTop: 2,
                ...getRoleBadgeStyle(user.role),
              }}>
                <Shield size={8} style={{ marginRight: 3 }} />
                {getRoleLabel(user.role)}
              </div>
            </div>
          )}

          {!collapsed && (
            <button
              onClick={handleLogout}
              className="btn btn-ghost btn-icon btn-icon-sm"
              title="Logout"
              style={{ flexShrink: 0 }}
            >
              <LogOut size={14} />
            </button>
          )}
        </div>

        {collapsed && (
          <button
            onClick={handleLogout}
            className="btn btn-ghost"
            style={{
              width: '100%', marginTop: 4, padding: '8px 0',
              display: 'flex', justifyContent: 'center',
            }}
            title="Logout"
          >
            <LogOut size={14} />
          </button>
        )}
      </div>
    </aside>
  )
}

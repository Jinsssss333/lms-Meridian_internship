import { useState, useEffect } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { Menu, Plus, GripVertical } from 'lucide-react';
import toast from 'react-hot-toast';
import { permissionsApi } from '../../api/permissions';

const ROLES = ['Admin', 'Sales Head', 'Manager', 'TL', 'Sales Executive'];

const ALL_MENU_ITEMS = [
  { key: 'dashboard', label: 'Dashboard' },
  { key: 'all_leads', label: 'All Leads' },
  { key: 'fresh_followup', label: 'Fresh Followup' },
  { key: 'repeat_followup', label: 'Repeat Followup' },
  { key: 'bulk_followup', label: 'Bulk Followup' },
  { key: 'today_followup', label: 'My Today Followup' },
  { key: 'tasks', label: 'Tasks' },
  { key: 'task_category', label: 'Task Category' },
  { key: 'label_master', label: 'Label Master' },
  { key: 'email_templates', label: 'Email Templates' },
  { key: 'whatsapp_templates', label: 'WhatsApp Templates' },
  { key: 'reports', label: 'Reports' },
  { key: 'pipeline_review', label: 'Pipeline Review' },
  { key: 'lead_source', label: 'Lead Source' },
  { key: 'lead_for', label: 'Lead For' },
  { key: 'users', label: 'Users' },
  { key: 'teams', label: 'Teams' },
  { key: 'assign_functionality', label: 'Assign Functionality' },
  { key: 'assign_menu', label: 'Assign Menu' },
  { key: 'settings', label: 'Settings' },
];

interface AssignedItem { key: string; label: string; sort_order: number; }

export default function AssignMenuPage() {
  const [selectedRole, setSelectedRole] = useState(ROLES[0]);
  const [leftChecked, setLeftChecked] = useState<Set<string>>(new Set());
  const [assigned, setAssigned] = useState<AssignedItem[]>([]);

  const { data, isLoading } = useQuery({
    queryKey: ['menu-assignments', selectedRole],
    queryFn: () => permissionsApi.getMenuAssignments(selectedRole),
  });

  useEffect(() => {
    if (!data) { setAssigned([]); setLeftChecked(new Set()); return; }
    const list = Array.isArray(data) ? data : (data.items ?? []);
    const visible = list.filter((x: { is_visible: boolean }) => x.is_visible);
    const sorted = [...visible].sort((a: { sort_order: number }, b: { sort_order: number }) => a.sort_order - b.sort_order);
    setAssigned(sorted.map((x: { menu_key: string; sort_order: number }) => {
      const found = ALL_MENU_ITEMS.find(m => m.key === x.menu_key);
      return { key: x.menu_key, label: found?.label ?? x.menu_key, sort_order: x.sort_order };
    }));
    setLeftChecked(new Set());
  }, [data]);

  const assignedKeys = new Set(assigned.map(a => a.key));
  const leftItems = ALL_MENU_ITEMS.filter(m => !assignedKeys.has(m.key));

  function toggleLeftCheck(key: string) {
    const next = new Set(leftChecked);
    if (next.has(key)) next.delete(key); else next.add(key);
    setLeftChecked(next);
  }

  function addSelected() {
    const newItems = leftItems.filter(m => leftChecked.has(m.key)).map((m, idx) => ({ ...m, sort_order: assigned.length + idx + 1 }));
    setAssigned(prev => [...prev, ...newItems]);
    setLeftChecked(new Set());
  }

  function removeFromAssigned(key: string) {
    setAssigned(prev => prev.filter(a => a.key !== key).map((a, i) => ({ ...a, sort_order: i + 1 })));
  }

  function moveUp(idx: number) {
    if (idx === 0) return;
    const next = [...assigned];
    [next[idx - 1], next[idx]] = [next[idx], next[idx - 1]];
    setAssigned(next.map((a, i) => ({ ...a, sort_order: i + 1 })));
  }

  function moveDown(idx: number) {
    if (idx === assigned.length - 1) return;
    const next = [...assigned];
    [next[idx], next[idx + 1]] = [next[idx + 1], next[idx]];
    setAssigned(next.map((a, i) => ({ ...a, sort_order: i + 1 })));
  }

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = assigned.map(a => ({ menu_key: a.key, is_visible: true, sort_order: a.sort_order }));
      return permissionsApi.saveMenuAssignments(selectedRole, payload);
    },
    onSuccess: () => toast.success('Menu saved'),
    onError: () => toast.error('Save failed'),
  });

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Menu size={20} style={{ color: 'var(--accent-blue)' }} /> Assign Menu
          </h1>
          <p className="page-subtitle">Configure visible menu items per role</p>
        </div>
        <button className="btn btn-primary" disabled={saveMutation.isPending} onClick={() => saveMutation.mutate()}>
          {saveMutation.isPending ? 'Saving...' : 'Save Menu'}
        </button>
      </div>

      {/* Role Selector */}
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 6 }}>Select Role</label>
        <select className="form-input" style={{ maxWidth: 240 }} value={selectedRole} onChange={e => setSelectedRole(e.target.value)}>
          {ROLES.map(r => <option key={r}>{r}</option>)}
        </select>
      </div>

      {isLoading ? (
        <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading...</div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr auto 1fr', gap: 16, alignItems: 'start' }}>
          {/* Left Panel: All Menu Items */}
          <div className="glass-card-static" style={{ padding: 0, overflow: 'hidden' }}>
            <div style={{ padding: '12px 16px', borderBottom: '1px solid var(--border)', fontWeight: 700, fontSize: 13, color: 'var(--text-primary)' }}>
              All Menu Items
              <span style={{ fontSize: 11, fontWeight: 500, color: 'var(--text-muted)', marginLeft: 8 }}>({leftItems.length} available)</span>
            </div>
            <div style={{ maxHeight: 440, overflowY: 'auto' }}>
              {leftItems.length === 0 ? (
                <div style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)', fontSize: 13 }}>All items assigned</div>
              ) : leftItems.map(m => (
                <label key={m.key} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '10px 16px', cursor: 'pointer', borderBottom: '1px solid var(--border)', transition: 'background 0.15s' }}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                  <input type="checkbox" checked={leftChecked.has(m.key)} onChange={() => toggleLeftCheck(m.key)} style={{ width: 15, height: 15, cursor: 'pointer', accentColor: 'var(--accent-blue)' }} />
                  <span style={{ fontSize: 13.5, color: 'var(--text-primary)', fontWeight: 500 }}>{m.label}</span>
                </label>
              ))}
            </div>
          </div>

          {/* Middle: Add button */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, paddingTop: 60 }}>
            <button className="btn btn-primary" onClick={addSelected} disabled={leftChecked.size === 0} style={{ display: 'flex', alignItems: 'center', gap: 6, whiteSpace: 'nowrap' }}>
              <Plus size={14} /> Add Menu
            </button>
          </div>

          {/* Right Panel: Assigned Items */}
          <div className="glass-card-static" style={{ padding: 0, overflow: 'hidden' }}>
            <div style={{ padding: '12px 16px', borderBottom: '1px solid var(--border)', fontWeight: 700, fontSize: 13, color: 'var(--text-primary)' }}>
              Assigned Menu
              <span style={{ fontSize: 11, fontWeight: 500, color: 'var(--text-muted)', marginLeft: 8 }}>({assigned.length} items)</span>
            </div>
            <div style={{ maxHeight: 440, overflowY: 'auto' }}>
              {assigned.length === 0 ? (
                <div style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)', fontSize: 13 }}>No items assigned yet</div>
              ) : assigned.map((item, idx) => (
                <div key={item.key} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '9px 16px', borderBottom: '1px solid var(--border)', transition: 'background 0.15s' }}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                  <GripVertical size={14} style={{ color: 'var(--text-muted)', flexShrink: 0 }} />
                  <span style={{ fontSize: 12, color: 'var(--text-muted)', minWidth: 22, textAlign: 'right' }}>{idx + 1}.</span>
                  <span style={{ fontSize: 13.5, color: 'var(--text-primary)', fontWeight: 500, flex: 1 }}>{item.label}</span>
                  <div style={{ display: 'flex', gap: 2 }}>
                    <button className="btn btn-ghost btn-sm" onClick={() => moveUp(idx)} disabled={idx === 0} style={{ padding: '2px 6px', fontSize: 12 }}>↑</button>
                    <button className="btn btn-ghost btn-sm" onClick={() => moveDown(idx)} disabled={idx === assigned.length - 1} style={{ padding: '2px 6px', fontSize: 12 }}>↓</button>
                    <button className="btn btn-ghost btn-sm" onClick={() => removeFromAssigned(item.key)} style={{ padding: '2px 6px', color: 'var(--danger)', fontSize: 12 }}>✕</button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
        <button className="btn btn-primary" disabled={saveMutation.isPending} onClick={() => saveMutation.mutate()}>
          {saveMutation.isPending ? 'Saving...' : 'Save Menu'}
        </button>
      </div>
    </div>
  );
}

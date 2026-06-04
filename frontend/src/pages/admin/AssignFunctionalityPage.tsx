import { useState, useEffect } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { Shield } from 'lucide-react';
import toast from 'react-hot-toast';
import { permissionsApi } from '../../api/permissions';

const ROLES = ['Admin', 'Sales Head', 'Manager', 'TL', 'Sales Executive'];
const MODULES = ['Task Master', 'Leads', 'Manage Contact', 'Lead Source', 'Lead For', 'Reports', 'Webhooks', 'Users', 'Teams'];
const PERMS = ['can_view', 'can_add', 'can_edit', 'can_delete'] as const;
type Perm = typeof PERMS[number];

type PermMap = Record<string, Record<Perm, boolean>>;

function emptyPermMap(): PermMap {
  return Object.fromEntries(MODULES.map(m => [m, { can_view: false, can_add: false, can_edit: false, can_delete: false }]));
}

export default function AssignFunctionalityPage() {
  const [selectedRole, setSelectedRole] = useState(ROLES[0]);
  const [perms, setPerms] = useState<PermMap>(emptyPermMap());

  const { data, isLoading } = useQuery({
    queryKey: ['permissions', selectedRole],
    queryFn: () => permissionsApi.getPermissions(selectedRole),
  });

  useEffect(() => {
    if (!data) { setPerms(emptyPermMap()); return; }
    const map = emptyPermMap();
    const list = Array.isArray(data) ? data : (data.items ?? []);
    for (const row of list) {
      if (map[row.module]) {
        map[row.module] = { can_view: !!row.can_view, can_add: !!row.can_add, can_edit: !!row.can_edit, can_delete: !!row.can_delete };
      }
    }
    setPerms(map);
  }, [data]);

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = MODULES.map(m => ({ module: m, ...perms[m] }));
      return permissionsApi.savePermissions(selectedRole, payload);
    },
    onSuccess: () => toast.success('Permissions saved'),
    onError: () => toast.error('Save failed'),
  });

  function togglePerm(module: string, perm: Perm) {
    setPerms(p => ({ ...p, [module]: { ...p[module], [perm]: !p[module][perm] } }));
  }

  function toggleAll(module: string) {
    const cur = perms[module];
    const allOn = PERMS.every(p => cur[p]);
    setPerms(p => ({ ...p, [module]: { can_view: !allOn, can_add: !allOn, can_edit: !allOn, can_delete: !allOn } }));
  }

  const colHeader = (label: string) => (
    <th key={label} style={{ padding: '11px 14px', textAlign: 'center', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{label}</th>
  );

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Shield size={20} style={{ color: 'var(--accent-purple)' }} /> Assign Functionality
          </h1>
          <p className="page-subtitle">Manage module permissions per role</p>
        </div>
        <button className="btn btn-primary" disabled={saveMutation.isPending} onClick={() => saveMutation.mutate()}>
          {saveMutation.isPending ? 'Saving...' : 'Save Permissions'}
        </button>
      </div>

      {/* Role Selector */}
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 6 }}>Select Role</label>
        <select className="form-input" style={{ maxWidth: 240 }} value={selectedRole} onChange={e => setSelectedRole(e.target.value)}>
          {ROLES.map(r => <option key={r}>{r}</option>)}
        </select>
      </div>

      {/* Permissions Table */}
      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        {isLoading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading permissions...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                <th style={{ padding: '11px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>Module</th>
                {colHeader('ALL')}
                {colHeader('VIEW')}
                {colHeader('ADD')}
                {colHeader('EDIT')}
                {colHeader('DELETE')}
              </tr>
            </thead>
            <tbody>
              {MODULES.map((module) => {
                const cur = perms[module];
                const allOn = PERMS.every(p => cur[p]);
                return (
                  <tr key={module} style={{ borderBottom: '1px solid var(--border)', transition: 'background 0.15s' }}
                    onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                    <td style={{ padding: '12px 14px', fontWeight: 600, color: 'var(--text-primary)' }}>{module}</td>
                    <td style={{ padding: '12px 14px', textAlign: 'center' }}>
                      <input type="checkbox" checked={allOn} onChange={() => toggleAll(module)} style={{ width: 16, height: 16, cursor: 'pointer', accentColor: 'var(--accent-blue)' }} />
                    </td>
                    {PERMS.map(perm => (
                      <td key={perm} style={{ padding: '12px 14px', textAlign: 'center' }}>
                        <input type="checkbox" checked={cur[perm]} onChange={() => togglePerm(module, perm)}
                          style={{ width: 16, height: 16, cursor: 'pointer', accentColor: 'var(--accent-blue)' }} />
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
        <button className="btn btn-primary" disabled={saveMutation.isPending} onClick={() => saveMutation.mutate()}>
          {saveMutation.isPending ? 'Saving...' : 'Save Permissions'}
        </button>
      </div>
    </div>
  );
}

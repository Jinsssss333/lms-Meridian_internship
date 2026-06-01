// Unified Badge component — handles all type props used across pages

interface BadgeProps {
  type: 'status' | 'tier' | 'stage' | 'pipeline' | 'role';
  value: string;
  size?: 'sm' | 'md';
}

const STATUS_MAP: Record<string, { cls: string; label: string }> = {
  'Active':      { cls: 'badge-active',      label: 'Active' },
  'Archived':    { cls: 'badge-archived',    label: 'Archived' },
  'Blacklisted': { cls: 'badge-blacklisted', label: 'Blacklisted' },
  'Terminated':  { cls: 'badge-terminated',  label: 'Terminated' },
  'Recycling':   { cls: 'badge-recycling',   label: 'Recycling' },
};

const TIER_MAP: Record<string, { cls: string; label: string }> = {
  'hot':  { cls: 'badge-hot',  label: '🔥 Hot' },
  'warm': { cls: 'badge-warm', label: '🌤 Warm' },
  'cold': { cls: 'badge-cold', label: '❄️ Cold' },
};

const STAGE_MAP: Record<string, string> = {
  'New':         'badge-new',
  'Contacted':   'badge-primary',
  'Interested':  'badge-purple',
  'Negotiating': 'badge-warm',
  'Closed Won':  'badge-active',
  'Closed Lost': 'badge-blacklisted',
};

const PIPELINE_MAP: Record<string, { cls: string; label: string }> = {
  'raw':              { cls: 'badge-archived', label: 'Raw' },
  'cleaning':         { cls: 'badge-primary',  label: 'Cleaning' },
  'enrichment_needed':{ cls: 'badge-warm',     label: 'Enrichment Needed' },
  'fuzzy_flagged':    { cls: 'badge-purple',   label: 'Fuzzy Flagged' },
  'ready':            { cls: 'badge-active',   label: 'Ready' },
  'assigned':         { cls: 'badge-active',   label: 'Assigned' },
  'rejected':         { cls: 'badge-blacklisted', label: 'Rejected' },
};

const ROLE_MAP: Record<string, { cls: string; label: string }> = {
  'Sales Head':      { cls: 'badge badge-role-head', label: 'Sales Head' },
  'TL':              { cls: 'badge badge-role-tl',   label: 'TL' },
  'Sales Executive': { cls: 'badge badge-role-exec', label: 'Sales Executive' },
  'Admin':           { cls: 'badge badge-admin',     label: 'Admin' },
  'Manager':         { cls: 'badge badge-role-head', label: 'Manager' },
};

export function Badge({ type, value, size }: BadgeProps) {
  const small = size === 'sm' ? { fontSize: 10, padding: '2px 7px' } : undefined;

  if (type === 'status') {
    const m = STATUS_MAP[value] ?? { cls: 'badge-archived', label: value };
    return <span className={`badge ${m.cls}`} style={small}>{m.label}</span>;
  }

  if (type === 'tier') {
    const m = TIER_MAP[value] ?? { cls: 'badge-cold', label: value };
    return <span className={`badge ${m.cls}`} style={small}>{m.label}</span>;
  }

  if (type === 'stage') {
    const cls = STAGE_MAP[value] ?? 'badge-primary';
    return <span className={`badge ${cls}`} style={small}>{value}</span>;
  }

  if (type === 'pipeline') {
    const m = PIPELINE_MAP[value] ?? { cls: 'badge-archived', label: value };
    return <span className={`badge ${m.cls}`} style={small}>{m.label}</span>;
  }

  if (type === 'role') {
    const m = ROLE_MAP[value] ?? { cls: 'badge badge-archived', label: value };
    return <span className={m.cls} style={small}>{m.label}</span>;
  }

  return <span className="badge badge-archived" style={small}>{value}</span>;
}

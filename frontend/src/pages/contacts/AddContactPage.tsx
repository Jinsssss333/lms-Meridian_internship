import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { UserPlus, Upload, X, CheckCircle, AlertTriangle, FileText, ChevronLeft } from 'lucide-react';
import toast from 'react-hot-toast';
import { contactsApi } from '../../api/contacts';
import { masterApi } from '../../api/master';
import type { LeadSource, LeadFor } from '../../types';

const BLANK_FORM = {
  contact_person: '',
  company_name: '',
  mobile: '',
  whatsapp: '',
  email: '',
  lead_priority: 'Medium' as 'High' | 'Medium' | 'Low',
  lead_type: 'assigned' as 'self_sourced' | 'assigned' | 'imported',
  lead_source_id: '',
  lead_for_id: '',
  lead_status: 'Open',
  address: '',
  city: '',
  state: '',
  country: '',
  pincode: '',
  reference_person: '',
  reference_mobile: '',
};

type TabMode = 'manual' | 'csv';

export default function AddContactPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);

  const [tab, setTab] = useState<TabMode>('manual');
  const [form, setForm] = useState(BLANK_FORM);

  // CSV import state
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvPreview, setCsvPreview] = useState<string[][]>([]);
  const [csvUploading, setCsvUploading] = useState(false);
  const [csvResult, setCsvResult] = useState<{ imported: number; errors: string[] } | null>(null);

  const { data: sourcesData } = useQuery<{ items: LeadSource[] }>({
    queryKey: ['lead-sources-all'],
    queryFn: () => masterApi.getLeadSources({ limit: 200 }),
  });
  const { data: forData } = useQuery<{ items: LeadFor[] }>({
    queryKey: ['lead-for-all'],
    queryFn: () => masterApi.getLeadFor({ limit: 200 }),
  });

  const sources = sourcesData?.items ?? [];
  const leadFors = forData?.items ?? [];

  const createMutation = useMutation({
    mutationFn: (data: unknown) => contactsApi.createContact(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['fresh-followups'] });
      toast.success('Contact added successfully!');
      navigate('/leads/fresh');
    },
    onError: (err: any) => {
      const msg = err?.response?.data?.detail || 'Failed to create contact';
      toast.error(typeof msg === 'string' ? msg : 'Failed to create contact');
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.contact_person.trim()) { toast.error('Contact person name is required'); return; }
    if (!form.mobile.trim()) { toast.error('Mobile number is required'); return; }

    const payload = {
      ...form,
      company_name: form.company_name || undefined,
      whatsapp: form.whatsapp || undefined,
      email: form.email || undefined,
      lead_source_id: form.lead_source_id || undefined,
      lead_for_id: form.lead_for_id || undefined,
      address: form.address || undefined,
      city: form.city || undefined,
      state: form.state || undefined,
      country: form.country || undefined,
      pincode: form.pincode || undefined,
      reference_person: form.reference_person || undefined,
      reference_mobile: form.reference_mobile || undefined,
    };
    createMutation.mutate(payload);
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.name.endsWith('.csv')) { toast.error('Please upload a .csv file'); return; }
    setCsvFile(file);
    setCsvResult(null);

    // Preview first 5 rows
    const reader = new FileReader();
    reader.onload = (ev) => {
      const text = ev.target?.result as string;
      const rows = text.split('\n').slice(0, 6).map(r => r.split(',').map(c => c.trim().replace(/^"|"$/g, '')));
      setCsvPreview(rows);
    };
    reader.readAsText(file);
  }

  async function handleCsvUpload() {
    if (!csvFile) { toast.error('Please select a CSV file first'); return; }
    setCsvUploading(true);
    setCsvResult(null);
    try {
      const formData = new FormData();
      formData.append('file', csvFile);
      const result = await contactsApi.importContacts(formData);
      setCsvResult({ imported: result.imported ?? result.count ?? 0, errors: result.errors ?? [] });
      qc.invalidateQueries({ queryKey: ['fresh-followups'] });
      toast.success(`Imported ${result.imported ?? result.count ?? 0} contacts!`);
    } catch (err: any) {
      const msg = err?.response?.data?.detail || 'CSV import failed';
      toast.error(typeof msg === 'string' ? msg : 'CSV import failed');
    } finally {
      setCsvUploading(false);
    }
  }

  function clearCsv() {
    setCsvFile(null);
    setCsvPreview([]);
    setCsvResult(null);
    if (fileRef.current) fileRef.current.value = '';
  }

  const inputClass = 'form-input';

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <button className="btn btn-ghost btn-sm" onClick={() => navigate(-1)} style={{ marginBottom: 8 }}>
            <ChevronLeft size={15} /> Back
          </button>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <UserPlus size={20} style={{ color: 'var(--accent-blue)' }} /> Add New Contact
          </h1>
          <p className="page-subtitle">Add a single contact manually or bulk import via CSV</p>
        </div>
      </div>

      {/* Tab Switcher */}
      <div style={{ display: 'flex', gap: 0, borderBottom: '1px solid var(--border)', marginBottom: 24 }}>
        {(['manual', 'csv'] as TabMode[]).map(t => (
          <button
            key={t}
            onClick={() => setTab(t)}
            style={{
              padding: '10px 24px',
              fontSize: 14, fontWeight: 600,
              color: tab === t ? 'var(--accent-primary)' : 'var(--text-secondary)',
              borderBottom: `2px solid ${tab === t ? 'var(--accent-primary)' : 'transparent'}`,
              background: 'transparent', border: 'none', borderRadius: 0,
              cursor: 'pointer', marginBottom: -1, transition: 'all 0.2s',
              display: 'flex', alignItems: 'center', gap: 6,
            }}
          >
            {t === 'manual' ? <><UserPlus size={14} /> Manual Entry</> : <><Upload size={14} /> CSV Import</>}
          </button>
        ))}
      </div>

      {/* ─── MANUAL ENTRY FORM ─── */}
      {tab === 'manual' && (
        <div className="glass-card-static" style={{ padding: 24 }}>
          <form onSubmit={handleSubmit}>

            {/* Section: Basic Info */}
            <div style={{ marginBottom: 20 }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 14 }}>
                Basic Information
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Contact Person <span style={{ color: 'var(--danger)' }}>*</span></label>
                  <input className={inputClass} value={form.contact_person} onChange={e => setForm(f => ({ ...f, contact_person: e.target.value }))} placeholder="Full Name" />
                </div>
                <div className="form-group">
                  <label>Company Name</label>
                  <input className={inputClass} value={form.company_name} onChange={e => setForm(f => ({ ...f, company_name: e.target.value }))} placeholder="Company (optional)" />
                </div>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Mobile <span style={{ color: 'var(--danger)' }}>*</span></label>
                  <input className={inputClass} value={form.mobile} onChange={e => setForm(f => ({ ...f, mobile: e.target.value }))} placeholder="+91 XXXXX XXXXX" />
                </div>
                <div className="form-group">
                  <label>WhatsApp</label>
                  <input className={inputClass} value={form.whatsapp} onChange={e => setForm(f => ({ ...f, whatsapp: e.target.value }))} placeholder="WhatsApp number (if different)" />
                </div>
              </div>
              <div className="form-group">
                <label>Email</label>
                <input className={inputClass} type="email" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} placeholder="email@example.com" />
              </div>
            </div>

            {/* Section: Lead Info */}
            <div style={{ marginBottom: 20, paddingTop: 16, borderTop: '1px solid var(--border)' }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 14 }}>
                Lead Classification
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Lead Priority</label>
                  <select className={inputClass} value={form.lead_priority} onChange={e => setForm(f => ({ ...f, lead_priority: e.target.value as typeof form.lead_priority }))}>
                    <option value="High">High</option>
                    <option value="Medium">Medium</option>
                    <option value="Low">Low</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Lead Type</label>
                  <select className={inputClass} value={form.lead_type} onChange={e => setForm(f => ({ ...f, lead_type: e.target.value as typeof form.lead_type }))}>
                    <option value="assigned">Assigned</option>
                    <option value="self_sourced">Self Sourced</option>
                    <option value="imported">Imported</option>
                  </select>
                </div>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Lead Source</label>
                  <select className={inputClass} value={form.lead_source_id} onChange={e => setForm(f => ({ ...f, lead_source_id: e.target.value }))}>
                    <option value="">— Select Source —</option>
                    {sources.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Lead For</label>
                  <select className={inputClass} value={form.lead_for_id} onChange={e => setForm(f => ({ ...f, lead_for_id: e.target.value }))}>
                    <option value="">— Select Product —</option>
                    {leadFors.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
                  </select>
                </div>
              </div>
              <div className="form-group">
                <label>Lead Status</label>
                <select className={inputClass} value={form.lead_status} onChange={e => setForm(f => ({ ...f, lead_status: e.target.value }))}>
                  <option>Open</option>
                  <option>Interested</option>
                  <option>Not Interested</option>
                  <option>Callback</option>
                  <option>Close</option>
                </select>
              </div>
            </div>

            {/* Section: Location */}
            <div style={{ marginBottom: 20, paddingTop: 16, borderTop: '1px solid var(--border)' }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 14 }}>
                Address (Optional)
              </div>
              <div className="form-group" style={{ marginBottom: 12 }}>
                <label>Address</label>
                <input className={inputClass} value={form.address} onChange={e => setForm(f => ({ ...f, address: e.target.value }))} placeholder="Street address" />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 12 }}>
                <div className="form-group">
                  <label>City</label>
                  <input className={inputClass} value={form.city} onChange={e => setForm(f => ({ ...f, city: e.target.value }))} placeholder="City" />
                </div>
                <div className="form-group">
                  <label>State</label>
                  <input className={inputClass} value={form.state} onChange={e => setForm(f => ({ ...f, state: e.target.value }))} placeholder="State" />
                </div>
                <div className="form-group">
                  <label>Country</label>
                  <input className={inputClass} value={form.country} onChange={e => setForm(f => ({ ...f, country: e.target.value }))} placeholder="Country" />
                </div>
                <div className="form-group">
                  <label>Pincode</label>
                  <input className={inputClass} value={form.pincode} onChange={e => setForm(f => ({ ...f, pincode: e.target.value }))} placeholder="Pincode" />
                </div>
              </div>
            </div>

            {/* Section: Reference */}
            <div style={{ marginBottom: 24, paddingTop: 16, borderTop: '1px solid var(--border)' }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 14 }}>
                Reference (Optional)
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Reference Person</label>
                  <input className={inputClass} value={form.reference_person} onChange={e => setForm(f => ({ ...f, reference_person: e.target.value }))} placeholder="Name" />
                </div>
                <div className="form-group">
                  <label>Reference Mobile</label>
                  <input className={inputClass} value={form.reference_mobile} onChange={e => setForm(f => ({ ...f, reference_mobile: e.target.value }))} placeholder="Mobile" />
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 12 }}>
              <button type="button" className="btn btn-ghost" onClick={() => navigate(-1)}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={createMutation.isPending}>
                {createMutation.isPending ? 'Saving...' : 'Add Contact'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ─── CSV IMPORT TAB ─── */}
      {tab === 'csv' && (
        <div>
          {/* Template download + instructions */}
          <div className="glass-card-static" style={{ padding: 20, marginBottom: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 6 }}>
                  CSV Import Instructions
                </div>
                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6, marginBottom: 12 }}>
                  Your CSV file must include the following columns in the exact order shown below:
                </p>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '8px 16px', background: 'var(--bg-input)', padding: 16, borderRadius: 8, border: '1px solid var(--border)' }}>
                  {[
                    { name: 'Contact Person', req: true },
                    { name: 'Company Name', req: false },
                    { name: 'Mobile', req: true },
                    { name: 'WhatsApp', req: false },
                    { name: 'Email', req: false },
                    { name: 'Lead Priority', req: false },
                    { name: 'Lead Status', req: false },
                    { name: 'City', req: false },
                    { name: 'State', req: false }
                  ].map((col, idx) => (
                    <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: 18, height: 18, background: 'var(--bg-surface)', border: '1px solid var(--border)', borderRadius: '50%', fontSize: 10, fontWeight: 700, color: 'var(--text-muted)' }}>{idx + 1}</span>
                      <span style={{ fontSize: 12.5, fontWeight: col.req ? 600 : 500, color: col.req ? 'var(--text-primary)' : 'var(--text-secondary)' }}>
                        {col.name} {col.req && <span style={{ color: 'var(--danger)' }}>*</span>}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
              <a
                href="data:text/csv;charset=utf-8,contact_person,company_name,mobile,whatsapp,email,lead_priority,lead_status,city,state%0AJohn Doe,Acme Corp,9876543210,9876543210,john@acme.com,High,Open,Mumbai,Maharashtra"
                download="contacts_template.csv"
                style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '8px 14px', borderRadius: 8, background: 'var(--bg-input)', border: '1px solid var(--border)', color: 'var(--text-secondary)', textDecoration: 'none', fontSize: 13, fontWeight: 600, whiteSpace: 'nowrap' }}
              >
                <FileText size={14} /> Download Template
              </a>
            </div>
          </div>

          {/* Dropzone */}
          <div className="glass-card-static" style={{ padding: 24 }}>
            {!csvFile ? (
              <label
                htmlFor="csv-upload"
                style={{
                  display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
                  height: 180, border: '2px dashed var(--border)', borderRadius: 12,
                  cursor: 'pointer', transition: 'all 0.2s', background: 'var(--bg-input)',
                }}
                onDragOver={e => { e.preventDefault(); e.currentTarget.style.borderColor = 'var(--accent-primary)'; }}
                onDragLeave={e => { e.currentTarget.style.borderColor = 'var(--border)'; }}
                onDrop={e => {
                  e.preventDefault();
                  e.currentTarget.style.borderColor = 'var(--border)';
                  const file = e.dataTransfer.files[0];
                  if (file) {
                    const fakeEvent = { target: { files: [file] } } as any;
                    handleFileChange(fakeEvent);
                  }
                }}
              >
                <Upload size={32} style={{ color: 'var(--text-muted)', marginBottom: 10 }} />
                <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)' }}>Drop your CSV here or click to browse</div>
                <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 4 }}>Supports .csv files only</div>
                <input id="csv-upload" ref={fileRef} type="file" accept=".csv" style={{ display: 'none' }} onChange={handleFileChange} />
              </label>
            ) : (
              <div>
                {/* File selected banner */}
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 16px', background: 'rgba(99,102,241,0.08)', border: '1px solid rgba(99,102,241,0.25)', borderRadius: 10, marginBottom: 16 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <FileText size={18} style={{ color: 'var(--accent-primary)' }} />
                    <div>
                      <div style={{ fontWeight: 600, fontSize: 14, color: 'var(--text-primary)' }}>{csvFile.name}</div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{(csvFile.size / 1024).toFixed(1)} KB</div>
                    </div>
                  </div>
                  <button onClick={clearCsv} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
                    <X size={18} />
                  </button>
                </div>

                {/* Preview table */}
                {csvPreview.length > 0 && (
                  <div style={{ marginBottom: 16 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 8 }}>
                      Preview (first 5 rows)
                    </div>
                    <div style={{ overflow: 'auto', borderRadius: 8, border: '1px solid var(--border)' }}>
                      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
                        <thead>
                          <tr style={{ background: 'var(--bg-input)' }}>
                            {csvPreview[0]?.map((h, i) => (
                              <th key={i} style={{ padding: '8px 12px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', whiteSpace: 'nowrap', borderBottom: '1px solid var(--border)' }}>
                                {h}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {csvPreview.slice(1).map((row, ri) => (
                            <tr key={ri} style={{ borderBottom: '1px solid var(--border)' }}>
                              {row.map((cell, ci) => (
                                <td key={ci} style={{ padding: '7px 12px', color: 'var(--text-secondary)', maxWidth: 140, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                  {cell || '—'}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {/* Import result */}
                {csvResult && (
                  <div style={{ marginBottom: 16 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '10px 14px', borderRadius: 8, background: 'rgba(16,185,129,0.08)', border: '1px solid rgba(16,185,129,0.25)', color: 'var(--success)', fontWeight: 600, fontSize: 13, marginBottom: csvResult.errors.length > 0 ? 8 : 0 }}>
                      <CheckCircle size={16} /> {csvResult.imported} contacts imported successfully
                    </div>
                    {csvResult.errors.length > 0 && (
                      <div style={{ padding: '10px 14px', borderRadius: 8, background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.25)' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--danger)', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>
                          <AlertTriangle size={15} /> {csvResult.errors.length} rows had errors:
                        </div>
                        <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: 'var(--danger)', lineHeight: 1.7 }}>
                          {csvResult.errors.slice(0, 5).map((e, i) => <li key={i}>{e}</li>)}
                          {csvResult.errors.length > 5 && <li>...and {csvResult.errors.length - 5} more</li>}
                        </ul>
                      </div>
                    )}
                  </div>
                )}

                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
                  <button className="btn btn-ghost" onClick={clearCsv}>Choose Different File</button>
                  <button className="btn btn-primary" onClick={handleCsvUpload} disabled={csvUploading}>
                    <Upload size={14} />
                    {csvUploading ? 'Uploading...' : 'Import Contacts'}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { contactsApi } from '../../api/contacts';
import { templatesApi } from '../../api/templates';
import { usersApi } from '../../api/users';
import { ClipboardList, ChevronLeft } from 'lucide-react';
import toast from 'react-hot-toast';
import type { Contact, FollowUp, EmailTemplate, WhatsAppTemplate, User } from '../../types';

const BLANK_FORM = {
  reporting_details: '',
  status: 'Received',
  lead_status: 'Open',
  next_followup_date: '',
  next_followup_time: '',
  email_template_id: '',
  whatsapp_template_id: '',
};

export default function AddFollowupPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [form, setForm] = useState(BLANK_FORM);

  // Load contact info
  const { data: contact } = useQuery<Contact>({
    queryKey: ['contact', id],
    queryFn: () => contactsApi.getContact(id!),
    enabled: !!id,
  });

  // Load followup history
  const { data: followups, isLoading: fuLoading } = useQuery<FollowUp[]>({
    queryKey: ['followups', id],
    queryFn: () => contactsApi.getFollowups(id!),
    enabled: !!id,
  });

  // Load templates
  const { data: emailTemplates } = useQuery<EmailTemplate[]>({
    queryKey: ['email-templates'],
    queryFn: () => templatesApi.getEmailTemplates(),
  });
  const { data: waTemplates } = useQuery<WhatsAppTemplate[]>({
    queryKey: ['wa-templates'],
    queryFn: () => templatesApi.getWhatsAppTemplates(),
  });

  const { data: agents } = useQuery<User[]>({
    queryKey: ['agents'],
    queryFn: () => usersApi.getAgents(),
  });

  const agentMap = Object.fromEntries((agents ?? []).map(a => [a.id, `${a.first_name} ${a.last_name ?? ''}`.trim()]));

  const addFollowupMutation = useMutation({
    mutationFn: (data: unknown) => contactsApi.addFollowup(id!, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['followups', id] });
      toast.success('Follow-up added');
      setForm(BLANK_FORM);
    },
    onError: () => toast.error('Failed to add follow-up'),
  });

  function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!form.reporting_details.trim()) { toast.error('Reporting details are required'); return; }
    addFollowupMutation.mutate({
      reporting_details: form.reporting_details,
      status: form.status,
      lead_status: form.lead_status,
      next_followup_date: form.next_followup_date || undefined,
      next_followup_time: form.next_followup_time || undefined,
      email_template_id: form.email_template_id || undefined,
      whatsapp_template_id: form.whatsapp_template_id || undefined,
    });
  }

  const infoCard = (label: string, value: string | undefined) => (
    <div key={label} style={{ minWidth: 140 }}>
      <div style={{ fontSize: 11, color: 'var(--text-muted)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 2 }}>{label}</div>
      <div style={{ fontSize: 13.5, fontWeight: 600, color: 'var(--text-primary)' }}>{value || '—'}</div>
    </div>
  );

  return (
    <div className="page-wrapper">
      <div className="page-header">
        <div>
          <button className="btn btn-ghost btn-sm" onClick={() => navigate(-1)} style={{ marginBottom: 8 }}>
            <ChevronLeft size={15} /> Back
          </button>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <ClipboardList size={20} style={{ color: 'var(--accent-blue)' }} /> Add Follow Up
          </h1>
          <p className="page-subtitle">Contact ID: {id}</p>
        </div>
      </div>

      {/* Contact Info Card */}
      {contact && (
        <div className="glass-card-static" style={{ marginBottom: 20, padding: '16px 20px' }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 12 }}>Contact Information</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '14px 32px' }}>
            {infoCard('Company', contact.company_name)}
            {infoCard('Person', contact.contact_person)}
            {infoCard('Mobile', contact.mobile)}
            {infoCard('WhatsApp', contact.whatsapp)}
            {infoCard('Email', contact.email)}
            {infoCard('Lead Status', contact.lead_status)}
            {infoCard('Priority', contact.lead_priority)}
            {infoCard('City', contact.city)}
          </div>
        </div>
      )}

      {/* Followup Form */}
      <div className="glass-card-static" style={{ padding: '20px', marginBottom: 24 }}>
        <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 16 }}>New Follow-up</div>
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label>Reporting Details <span style={{ color: 'var(--danger)' }}>*</span></label>
            <textarea
              className="form-input"
              rows={3}
              value={form.reporting_details}
              onChange={e => setForm(f => ({ ...f, reporting_details: e.target.value }))}
              placeholder="Enter call/meeting notes..."
              style={{ resize: 'vertical' }}
            />
          </div>
          <div className="form-row">
            <div className="form-group">
              <label>Status</label>
              <select className="form-input" value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value }))}>
                <option>Received</option>
                <option>Not Received</option>
                <option>Busy</option>
                <option>Disconnected</option>
                <option>Switch Off</option>
                <option>Wrong Number</option>
              </select>
            </div>
            <div className="form-group">
              <label>Lead Status</label>
              <select className="form-input" value={form.lead_status} onChange={e => setForm(f => ({ ...f, lead_status: e.target.value }))}>
                <option>Open</option>
                <option>Interested</option>
                <option>Not Interested</option>
                <option>Close</option>
                <option>Cancel</option>
                <option>Callback</option>
              </select>
            </div>
          </div>
          <div className="form-row">
            <div className="form-group">
              <label>Next Follow-up Date</label>
              <input className="form-input" type="date" value={form.next_followup_date} onChange={e => setForm(f => ({ ...f, next_followup_date: e.target.value }))} />
            </div>
            <div className="form-group">
              <label>Next Follow-up Time</label>
              <input className="form-input" type="time" value={form.next_followup_time} onChange={e => setForm(f => ({ ...f, next_followup_time: e.target.value }))} />
            </div>
          </div>
          <div className="form-row">
            <div className="form-group">
              <label>Email Template</label>
              <select className="form-input" value={form.email_template_id} onChange={e => setForm(f => ({ ...f, email_template_id: e.target.value }))}>
                <option value="">— None —</option>
                {(emailTemplates ?? []).map(t => <option key={t.id} value={t.id}>{t.title}</option>)}
              </select>
            </div>
            <div className="form-group">
              <label>WhatsApp Template</label>
              <select className="form-input" value={form.whatsapp_template_id} onChange={e => setForm(f => ({ ...f, whatsapp_template_id: e.target.value }))}>
                <option value="">— None —</option>
                {(waTemplates ?? []).map(t => <option key={t.id} value={t.id}>{t.title}</option>)}
              </select>
            </div>
          </div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 8 }}>
            <button type="submit" className="btn btn-primary" disabled={addFollowupMutation.isPending}>
              Add Follow Up
            </button>
          </div>
        </form>
      </div>

      {/* Previous Followup History */}
      <div className="glass-card-static" style={{ overflow: 'hidden' }}>
        <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--border)', fontWeight: 700, fontSize: 13, color: 'var(--text-primary)' }}>
          Previous Follow-up History
        </div>
        {fuLoading ? (
          <div style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)' }}>Loading history...</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['ID', 'FU Name', 'Details', 'FU Date', 'Next FU Date', 'Status'].map(h => (
                  <th key={h} style={{ padding: '10px 14px', textAlign: 'left', fontWeight: 600, color: 'var(--text-muted)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(!followups || followups.length === 0) ? (
                <tr><td colSpan={6} style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>No followup history yet</td></tr>
              ) : followups.map((fu, idx) => (
                <tr key={fu.id} style={{ borderBottom: '1px solid var(--border)' }}>
                  <td style={{ padding: '9px 14px', color: 'var(--text-muted)', fontSize: 12 }}>{idx + 1}</td>
                  <td style={{ padding: '9px 14px', color: 'var(--text-secondary)' }}>{agentMap[fu.performed_by_id] ?? fu.performed_by_id}</td>
                  <td style={{ padding: '9px 14px', color: 'var(--text-primary)', maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{fu.reporting_details}</td>
                  <td style={{ padding: '9px 14px', color: 'var(--text-muted)' }}>{new Date(fu.created_at).toLocaleDateString()}</td>
                  <td style={{ padding: '9px 14px', color: 'var(--text-muted)' }}>{fu.next_followup_date ?? '—'}</td>
                  <td style={{ padding: '9px 14px' }}>
                    <span style={{ padding: '2px 8px', borderRadius: 5, fontSize: 11, fontWeight: 600, background: 'var(--bg-input)', color: 'var(--text-secondary)' }}>
                      {fu.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

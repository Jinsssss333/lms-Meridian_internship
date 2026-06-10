import { useState, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Mail, Bold, Italic, Underline, AlignLeft, AlignCenter, AlignRight, Link2, Image as ImageIcon, Send, X } from 'lucide-react';
import toast from 'react-hot-toast';
import { contactsApi } from '../../api/contacts';
import { messagesApi } from '../../api/messages';
import type { Contact } from '../../types';

export default function EmailTemplatesPage() {
  const [selectedLeadId, setSelectedLeadId] = useState<string>('');
  const [form, setForm] = useState({
    name: '',
    mobile: '',
    to: '',
    cc: '',
    bcc: '',
    subject: '',
    body: ''
  });
  const [file, setFile] = useState<File | null>(null);
  const [isSending, setIsSending] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const { data: contactsData } = useQuery({
    queryKey: ['contacts-dropdown'],
    queryFn: () => contactsApi.getContacts({ page_size: 100 }),
  });

  const contacts = contactsData?.items ?? [];

  const handleLeadChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value;
    setSelectedLeadId(id);
    const contact = contacts.find((c: any) => c.id === id);
    if (contact) {
      setForm(f => ({
        ...f,
        name: contact.contact_person || '',
        mobile: contact.mobile || '',
        to: contact.email || '',
      }));
    } else {
      setForm(f => ({ ...f, name: '', mobile: '', to: '' }));
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.to.trim()) return toast.error('To email is required');
    if (!form.subject.trim()) return toast.error('Subject is required');

    try {
      setIsSending(true);
      const formData = new FormData();
      formData.append('to_email', form.to);
      formData.append('subject', form.subject);
      formData.append('body_html', form.body);
      if (form.name) formData.append('name', form.name);
      if (form.mobile) formData.append('mobile', form.mobile);
      if (form.cc) formData.append('cc', form.cc);
      if (form.bcc) formData.append('bcc', form.bcc);
      if (file) formData.append('attachment', file);

      await messagesApi.sendEmail(formData);
      toast.success('Email queued successfully!');

      // Reset form
      setForm({
        name: '', mobile: '', to: '', cc: '', bcc: '',
        subject: '',
        body: ''
      });
      setSelectedLeadId('');
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
    } catch (err: any) {
      const errMsg = err.response?.data?.detail || err.response?.data?.message || err.message || 'Failed to send email';
      toast.error(typeof errMsg === 'string' ? errMsg : JSON.stringify(errMsg));
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="page-wrapper">
      <div className="page-header" style={{ marginBottom: 20 }}>
        <div>
          <h1 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Mail size={20} style={{ color: 'var(--accent-blue)' }} /> Send Welcome Mail
          </h1>
          <p className="page-subtitle">Send a direct email to a lead</p>
        </div>
      </div>

      <div className="glass-card-static" style={{ padding: '24px 32px' }}>
        <form onSubmit={handleSubmit}>

          <div className="form-group" style={{ marginBottom: 20 }}>
            <label style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-secondary)' }}>AUTOFILL FROM LEAD</label>
            <select className="form-input" value={selectedLeadId} onChange={handleLeadChange}>
              <option value="">-- Select a Lead --</option>
              {contacts.map((c: any) => (
                <option key={c.id} value={c.id}>{c.contact_person} ({c.email || 'No email'})</option>
              ))}
            </select>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 16, marginBottom: 16 }}>
            <div className="form-group" style={{ margin: 0 }}>
              <label style={{ fontSize: 11, color: 'var(--text-muted)' }}>Name</label>
              <input className="form-input" value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} />
            </div>
            <div className="form-group" style={{ margin: 0 }}>
              <label style={{ fontSize: 11, color: 'var(--text-muted)' }}>Mobile</label>
              <input className="form-input" value={form.mobile} onChange={e => setForm(f => ({ ...f, mobile: e.target.value }))} />
            </div>
            <div className="form-group" style={{ margin: 0 }}>
              <label style={{ fontSize: 11, color: 'var(--text-muted)' }}>To</label>
              <input className="form-input" type="email" value={form.to} onChange={e => setForm(f => ({ ...f, to: e.target.value }))} />
            </div>
            <div className="form-group" style={{ margin: 0 }}>
              <label style={{ fontSize: 11, color: 'var(--text-muted)' }}>CC</label>
              <input className="form-input" value={form.cc} onChange={e => setForm(f => ({ ...f, cc: e.target.value }))} />
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 3fr', gap: 16, marginBottom: 24 }}>
            <div className="form-group" style={{ margin: 0 }}>
              <label style={{ fontSize: 11, color: 'var(--text-muted)' }}>BCC</label>
              <input className="form-input" value={form.bcc} onChange={e => setForm(f => ({ ...f, bcc: e.target.value }))} />
            </div>
            <div className="form-group" style={{ margin: 0 }}>
              <label style={{ fontSize: 11, color: 'var(--text-muted)' }}>Subject</label>
              <input className="form-input" value={form.subject} onChange={e => setForm(f => ({ ...f, subject: e.target.value }))} />
            </div>
          </div>

          <div className="form-group">
            <label style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 8, display: 'block' }}>Description</label>
            <div style={{ border: '1px solid var(--border)', borderRadius: 8, overflow: 'hidden' }}>
              <div style={{
                display: 'flex', alignItems: 'center', gap: 12, padding: '8px 12px',
                borderBottom: '1px solid var(--border)', background: 'var(--bg-input)'
              }}>
                <div style={{ display: 'flex', gap: 4 }}>
                  <button type="button" className="btn btn-ghost btn-sm" style={{ padding: 4 }}><Bold size={14} /></button>
                  <button type="button" className="btn btn-ghost btn-sm" style={{ padding: 4 }}><Italic size={14} /></button>
                  <button type="button" className="btn btn-ghost btn-sm" style={{ padding: 4 }}><Underline size={14} /></button>
                </div>
                <div style={{ width: 1, height: 16, background: 'var(--border)' }} />
                <div style={{ display: 'flex', gap: 4 }}>
                  <button type="button" className="btn btn-ghost btn-sm" style={{ padding: 4 }}><AlignLeft size={14} /></button>
                  <button type="button" className="btn btn-ghost btn-sm" style={{ padding: 4 }}><AlignCenter size={14} /></button>
                  <button type="button" className="btn btn-ghost btn-sm" style={{ padding: 4 }}><AlignRight size={14} /></button>
                </div>
                <div style={{ width: 1, height: 16, background: 'var(--border)' }} />
                <div style={{ display: 'flex', gap: 4 }}>
                  <button type="button" className="btn btn-ghost btn-sm" style={{ padding: 4 }}><Link2 size={14} /></button>
                </div>
              </div>
              <textarea
                style={{
                  width: '100%', border: 'none', padding: 16, background: 'transparent',
                  color: 'var(--text-primary)', fontSize: 13, lineHeight: 1.6, resize: 'vertical', minHeight: 200
                }}
                value={form.body}
                onChange={e => setForm(f => ({ ...f, body: e.target.value }))}
                placeholder="Type your welcome message here..."
              />
            </div>
          </div>

          <div className="form-group" style={{ marginTop: 20 }}>
            <label style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', display: 'block', marginBottom: 8 }}>Attachment (Optional)</label>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <input
                type="file"
                ref={fileInputRef}
                style={{ display: 'none' }}
                onChange={handleFileChange}
                accept="image/*,.pdf,.doc,.docx"
              />
              <button type="button" className="btn btn-ghost" style={{ display: 'flex', alignItems: 'center', gap: 6 }} onClick={() => fileInputRef.current?.click()}>
                <ImageIcon size={16} /> Attach Image / File
              </button>
              {file && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: 'var(--text-secondary)', background: 'var(--bg-input)', padding: '4px 10px', borderRadius: 20 }}>
                  <span style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{file.name}</span>
                  <X size={14} style={{ cursor: 'pointer', color: 'var(--danger)' }} onClick={() => { setFile(null); if (fileInputRef.current) fileInputRef.current.value = ''; }} />
                </div>
              )}
            </div>
          </div>

          <div style={{ display: 'flex', gap: 12, marginTop: 32 }}>
            <button type="submit" className="btn btn-primary" disabled={isSending} style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '10px 24px' }}>
              <Send size={16} /> {isSending ? 'Sending...' : 'Send'}
            </button>
            <button type="button" className="btn btn-ghost" style={{ border: '1px solid var(--border)', padding: '10px 24px' }}>
              Skip
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

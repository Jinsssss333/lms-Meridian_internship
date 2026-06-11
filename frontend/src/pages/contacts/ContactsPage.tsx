import React, { useState, useEffect, useRef } from 'react';
import api from '../../api/client';
import { contactsApi } from '../../api/contacts';

interface Lead {
  id: string;
  name: string;
  current_stage: string;
  status: string;
  lead_score: number;
  assigned_at: string | null;
  identities: any[];
}

const ContactsPage: React.FC = () => {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(false);
  const [showAddForm, setShowAddForm] = useState(false);
  const [selectedLeads, setSelectedLeads] = useState<string[]>([]);
  const [activeTab, setActiveTab] = useState('Lead Info');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
      setLoading(true);
      const result = await contactsApi.importContacts(formData);
      alert(result?.message || 'CSV import successful!');
      fetchLeads();
    } catch (error: any) {
      console.error('CSV import failed', error);
      alert(error.response?.data?.detail || 'Failed to import CSV');
    } finally {
      setLoading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  // Add Form State (Massive 6-Section Form)
  const [formData, setFormData] = useState({
    // Section 1: Lead Info
    leadFor: '', leadSource: '', leadPriority: '', team: '', assignee: '',
    // Section 2: Contact Info
    name: '', mobile: '', alternateMobile: '', email: '', whatsapp: '',
    // Section 3: Address
    country: '', state: '', city: '', address: '',
    // Section 4: Reference
    referredBy: '', remarks: '',
    // Section 5: Files
    document: null,
    // Section 6: Status
    stage: 'New', status: 'Active'
  });

  useEffect(() => {
    fetchLeads();
  }, []);

  const fetchLeads = async () => {
    setLoading(true);
    try {
      // Actually calls the merged /leads endpoint
      const response = await api.get('/leads');
      setLeads(response.data);
    } catch (error) {
      console.error('Failed to fetch leads', error);
    } finally {
      setLoading(false);
    }
  };

  const handleSelect = (id: string) => {
    if (selectedLeads.includes(id)) setSelectedLeads(selectedLeads.filter(l => l !== id));
    else setSelectedLeads([...selectedLeads, id]);
  };

  const handleSelectAll = () => {
    if (selectedLeads.length === leads.length) setSelectedLeads([]);
    else setSelectedLeads(leads.map(l => l.id));
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.name || !formData.mobile) {
      alert('Contact Name and Mobile are required');
      return;
    }
    try {
      await api.post('/contacts', {
        contact_person: formData.name,
        mobile: formData.mobile,
        email: formData.email || undefined,
        lead_status: formData.stage || 'New',
        lead_type: 'self_sourced',
        lead_priority: 'Medium',
      });
      setShowAddForm(false);
      setFormData({ leadFor: '', leadSource: '', leadPriority: '', team: '', assignee: '', name: '', mobile: '', alternateMobile: '', email: '', whatsapp: '', country: '', state: '', city: '', address: '', referredBy: '', remarks: '', document: null, stage: 'New', status: 'Active' });
      fetchLeads();
    } catch (error: any) {
      console.error('Failed to create lead', error);
      alert(error.response?.data?.detail || 'Error creating lead. Please fill Name and Mobile.');
    }
  };

  const tabs = ['Lead Info', 'Contact Info', 'Address Info', 'Reference Info', 'Files', 'Status Info'];

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold text-gray-900">All Contacts / Leads</h1>
        <div className="space-x-3">
          {selectedLeads.length > 0 && (
            <button className="bg-yellow-500 text-white px-4 py-2 rounded-md hover:bg-yellow-600 transition shadow-sm font-medium">
              Bulk Actions ({selectedLeads.length})
            </button>
          )}
          <input 
            type="file" 
            accept=".csv" 
            ref={fileInputRef} 
            onChange={handleFileUpload} 
            style={{ display: 'none' }} 
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            className="btn btn-ghost px-4 py-2 rounded-md transition shadow-sm font-medium"
            style={{ border: '1px solid var(--border)' }}
          >
            Import CSV
          </button>
          <button
            onClick={() => setShowAddForm(!showAddForm)}
            className="btn btn-primary px-4 py-2 rounded-md transition shadow-sm font-medium"
          >
            {showAddForm ? 'Close Form' : '+ Add Contact'}
          </button>
        </div>
      </div>

      {showAddForm && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
          <div className="flex border-b border-gray-200 overflow-x-auto">
            {tabs.map(tab => (
              <button
                key={tab}
                type="button"
                onClick={() => setActiveTab(tab)}
                className={`px-6 py-4 text-sm font-medium whitespace-nowrap ${activeTab === tab ? 'text-indigo-600 border-b-2 border-indigo-600' : 'text-gray-500 hover:text-gray-700'}`}
              >
                {tab}
              </button>
            ))}
          </div>

          <form onSubmit={handleCreate} className="p-6">
            <div className="min-h-[300px]">
              {activeTab === 'Lead Info' && (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  <div><label className="block text-sm font-medium text-gray-700 mb-1">Lead For *</label><select className="w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500"><option>Web Development</option></select></div>
                  <div><label className="block text-sm font-medium text-gray-700 mb-1">Lead Source *</label><input type="text" value={formData.leadSource} onChange={e => setFormData({...formData, leadSource: e.target.value})} className="w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500" /></div>
                  <div><label className="block text-sm font-medium text-gray-700 mb-1">Priority</label><select className="w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500"><option>High</option><option>Medium</option><option>Low</option></select></div>
                  <div><label className="block text-sm font-medium text-gray-700 mb-1">Select Team</label><select className="w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500"><option>Alpha Sales</option></select></div>
                  <div><label className="block text-sm font-medium text-gray-700 mb-1">Assignee</label><select className="w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500"><option>John Agent</option></select></div>
                </div>
              )}

              {activeTab === 'Contact Info' && (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  <div><label className="block text-sm font-medium text-gray-700 mb-1">Contact Name *</label><input required type="text" value={formData.name} onChange={e => setFormData({...formData, name: e.target.value})} className="w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500" /></div>
                  <div><label className="block text-sm font-medium text-gray-700 mb-1">Mobile *</label><input required type="text" value={formData.mobile} onChange={e => setFormData({...formData, mobile: e.target.value})} className="w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500" /></div>
                  <div><label className="block text-sm font-medium text-gray-700 mb-1">Email</label><input type="email" value={formData.email} onChange={e => setFormData({...formData, email: e.target.value})} className="w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500" /></div>
                </div>
              )}
              
              {/* Other tabs omitted for brevity in mock, but they would be fully built out in a complete file */}
              {['Address Info', 'Reference Info', 'Files', 'Status Info'].includes(activeTab) && (
                <div className="text-gray-500 py-8 text-center bg-gray-50 rounded-lg border border-dashed border-gray-300">
                  {activeTab} fields go here (Country, State, City, Uploads, Remarks).
                </div>
              )}
            </div>

            <div className="mt-8 flex justify-end space-x-3 pt-6 border-t border-gray-200">
              <button type="button" onClick={() => setShowAddForm(false)} className="px-6 py-2 border border-gray-300 rounded-md text-gray-700 font-medium hover:bg-gray-50">Cancel</button>
              <button type="submit" className="bg-indigo-600 text-white px-8 py-2 rounded-md hover:bg-indigo-700 font-medium shadow-sm">Save Contact</button>
            </div>
          </form>
        </div>
      )}

      {/* List Table */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="p-4 border-b border-gray-200 bg-gray-50 flex space-x-4">
          <input type="text" placeholder="Search by name, email, phone..." className="flex-1 border-gray-300 rounded-md shadow-sm text-sm" />
          <button className="bg-white border border-gray-300 text-gray-700 px-4 py-2 rounded-md shadow-sm text-sm font-medium hover:bg-gray-50">
            Filters
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-gray-600">
            <thead className="bg-white text-gray-700 font-semibold text-xs border-b border-gray-200">
              <tr>
                <th className="px-4 py-3 w-12 text-center">
                  <input type="checkbox" onChange={handleSelectAll} checked={leads.length > 0 && selectedLeads.length === leads.length} className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500" />
                </th>
                <th className="px-6 py-3">Lead Name</th>
                <th className="px-6 py-3">Identities</th>
                <th className="px-6 py-3">Stage</th>
                <th className="px-6 py-3">Lead Score</th>
                <th className="px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {loading ? (
                <tr><td colSpan={6} className="text-center py-8">Loading...</td></tr>
              ) : leads.length === 0 ? (
                <tr><td colSpan={6} className="text-center py-8 text-gray-500">No leads found in the system.</td></tr>
              ) : (
                leads.map((lead) => (
                  <tr key={lead.id} className="hover:bg-gray-50/50 transition group cursor-pointer">
                    <td className="px-4 py-4 text-center">
                      <input type="checkbox" checked={selectedLeads.includes(lead.id)} onChange={() => handleSelect(lead.id)} className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500" />
                    </td>
                    <td className="px-6 py-4">
                      <div className="font-medium text-gray-900">{lead.name || 'Unknown'}</div>
                      <div className="text-xs text-gray-400 mt-0.5">ID: {lead.id.substring(0,8)}</div>
                    </td>
                    <td className="px-6 py-4">
                      <div className="space-y-1">
                        {lead.identities?.map((id: any) => (
                          <div key={id.id} className="text-xs bg-gray-100 text-gray-600 px-2 py-1 rounded inline-block mr-1">
                            {id.identity_type}: <span className="font-medium">{id.raw_value}</span>
                          </div>
                        ))}
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                        {lead.current_stage}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center">
                        <div className="w-full bg-gray-200 rounded-full h-2 mr-2 max-w-[60px]">
                          <div className={`h-2 rounded-full ${lead.lead_score > 80 ? 'bg-green-500' : lead.lead_score > 50 ? 'bg-yellow-500' : 'bg-red-500'}`} style={{ width: `${lead.lead_score}%` }}></div>
                        </div>
                        <span className="text-xs font-medium">{lead.lead_score}</span>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-right opacity-0 group-hover:opacity-100 transition">
                      <button className="text-indigo-600 hover:text-indigo-900 font-medium text-xs px-3 py-1 bg-indigo-50 rounded-md">View Profile</button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default ContactsPage;

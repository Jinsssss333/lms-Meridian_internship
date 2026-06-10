import React, { useState } from 'react';

const FollowUpPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState('Fresh');
  const tabs = ['Fresh', 'Repeat', 'Bulk', 'My Today Follow-up'];

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold text-gray-900">Follow-up Dashboard</h1>
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="flex border-b border-gray-200 overflow-x-auto">
          {tabs.map(tab => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-6 py-4 text-sm font-medium whitespace-nowrap ${activeTab === tab ? 'text-indigo-600 border-b-2 border-indigo-600' : 'text-gray-500 hover:text-gray-700'}`}
            >
              {tab}
            </button>
          ))}
        </div>

        <div className="p-6">
          <div className="flex justify-between items-center mb-4">
            <div className="flex space-x-2">
              <input type="date" className="border-gray-300 rounded-md shadow-sm text-sm" />
              <input type="text" placeholder="Search..." className="border-gray-300 rounded-md shadow-sm text-sm" />
            </div>
            <button className="bg-white border border-gray-300 text-gray-700 px-4 py-2 rounded-md shadow-sm text-sm font-medium hover:bg-gray-50">
              Filters
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-gray-600 border border-gray-200 rounded-md">
              <thead className="bg-gray-50 text-gray-700 font-semibold text-xs border-b border-gray-200 uppercase">
                <tr>
                  <th className="px-4 py-3">Lead Name</th>
                  <th className="px-4 py-3">Mobile</th>
                  <th className="px-4 py-3">Follow-up Date</th>
                  <th className="px-4 py-3">Follow-up Type</th>
                  <th className="px-4 py-3">Stage</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                <tr><td colSpan={6} className="text-center py-12 text-gray-500">No {activeTab.toLowerCase()} follow-ups found for the selected criteria.</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

export default FollowUpPage;

import React, { useState } from 'react';
import { User, Building2, Mail, ShieldCheck, Save } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useNotifications } from '../context/NotificationContext';
import { Button } from '../components/common/Button';
import { Chip } from '../components/common/widgets';
import { PageHeader } from '../components/app/AppShell';

const inputCls = 'w-full bg-dark-bg border border-dark-border rounded-xl px-3.5 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/50';

export const ProfilePage = () => {
  const { user, updateProfile } = useAuth();
  const { addToast } = useNotifications();
  const [name, setName] = useState(user?.name || '');
  const [company, setCompany] = useState(user?.company || '');
  const [saving, setSaving] = useState(false);

  const handleSave = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      addToast('Name is required.', 'error');
      return;
    }
    setSaving(true);
    try {
      const result = await updateProfile({ name: name.trim(), company: company.trim() });
      if (result.success) {
        addToast('Profile updated.', 'success');
      } else {
        addToast(result.message || 'Could not update profile.', 'error');
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader title="Profile" subtitle="Your recruiter account information" />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Identity card */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6 flex flex-col items-center text-center">
          <div className="w-20 h-20 rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-2xl font-bold text-white shadow-glow">
            {(user?.initials || user?.name || 'U')
              .toString()
              .split(' ')
              .map((w) => w[0])
              .join('')
              .slice(0, 2)
              .toUpperCase()}
          </div>
          <h3 className="text-lg font-bold text-slate-100 mt-4">{user?.name || '—'}</h3>
          <p className="text-xs text-slate-500 mt-1 flex items-center gap-1">
            <Mail className="w-3 h-3" /> {user?.email || '—'}
          </p>
          <div className="flex items-center gap-2 mt-4">
            <Chip className="bg-indigo-500/10 text-indigo-300 border-indigo-500/25 capitalize">
              <ShieldCheck className="w-3 h-3 mr-1" /> {user?.role || 'recruiter'}
            </Chip>
          </div>
          {user?.company && (
            <p className="text-xs text-slate-500 mt-3 flex items-center gap-1">
              <Building2 className="w-3 h-3" /> {user.company}
            </p>
          )}
        </div>

        {/* Edit form */}
        <div className="lg:col-span-2">
          <form onSubmit={handleSave} className="bg-dark-card border border-dark-border rounded-2xl p-6 space-y-5">
            <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
              <User className="w-4 h-4 text-indigo-400" /> Edit Profile
            </h3>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Full Name</label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-500">
                  <User className="w-4 h-4" />
                </div>
                <input className={`${inputCls} pl-10`} value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Company</label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-500">
                  <Building2 className="w-4 h-4" />
                </div>
                <input className={`${inputCls} pl-10`} value={company} onChange={(e) => setCompany(e.target.value)} placeholder="Company / organization" />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Email (read-only)</label>
              <input className={`${inputCls} opacity-60 cursor-not-allowed`} value={user?.email || ''} disabled />
              <p className="text-[10px] text-slate-600 mt-1">The backend does not support changing the account email.</p>
            </div>
            <div className="flex justify-end pt-1">
              <Button type="submit" icon={Save} isLoading={saving}>Save Changes</Button>
            </div>
          </form>
        </div>
      </div>
    </>
  );
};

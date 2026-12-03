import React, { useState } from 'react';
import {
  LayoutDashboard, Briefcase, FileText, Filter, Users, MessageSquareText,
  LogOut, Sparkles, ExternalLink, Menu, X, User as UserIcon, Settings as SettingsIcon,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export const APP_PAGES = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'jobs', label: 'Jobs', icon: Briefcase },
  { id: 'resumes', label: 'Resumes', icon: FileText },
  { id: 'screening', label: 'Screening', icon: Filter },
  { id: 'candidates', label: 'Candidates', icon: Users },
  { id: 'interviews', label: 'Interviews', icon: MessageSquareText },
  { id: 'profile', label: 'Profile', icon: UserIcon },
  { id: 'settings', label: 'Settings', icon: SettingsIcon },
];

const initialsOf = (user) => {
  const name = user?.initials || user?.name || 'U';
  return String(name).split(' ').map((n) => n[0]).join('').substring(0, 2).toUpperCase();
};

export const AppShell = ({ currentPage, onNavigate, children }) => {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    onNavigate('landing');
  };

  const go = (page, context) => {
    setMobileOpen(false);
    onNavigate(page, context);
  };

  return (
    <div className="min-h-screen bg-dark-bg text-slate-200 flex">
      {/* Mobile top bar */}
      <div className="fixed top-0 left-0 right-0 z-40 lg:hidden glass-nav flex items-center justify-between px-4 h-14">
        <button onClick={() => go('dashboard')} className="flex items-center gap-2">
          <div className="p-1.5 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 shadow-glow-sm">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <span className="font-bold text-slate-100 tracking-tight">ResumeIQ</span>
        </button>
        <button
          onClick={() => setMobileOpen((v) => !v)}
          className="p-2 rounded-lg text-slate-300 hover:bg-slate-800/60 transition-colors"
          aria-label="Toggle navigation"
        >
          {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {/* Mobile drawer backdrop */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden bg-black/60 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 z-50 lg:z-auto w-60 shrink-0 border-r border-dark-border bg-dark-surface/95 lg:bg-dark-surface/60 backdrop-blur flex flex-col h-screen transition-transform duration-200 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <button
          onClick={() => go('dashboard')}
          className="hidden lg:flex items-center gap-2.5 px-5 h-16 border-b border-dark-border text-left hover:bg-slate-800/40 transition-colors"
        >
          <div className="p-1.5 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 shadow-glow-sm">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <span className="font-bold text-slate-100 tracking-tight">ResumeIQ</span>
        </button>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {APP_PAGES.map(({ id, label, icon: Icon }) => {
            const active = currentPage === id;
            return (
              <button
                key={id}
                onClick={() => go(id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  active
                    ? 'bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 shadow-glow-sm'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50 border border-transparent'
                }`}
              >
                <Icon className="w-[18px] h-[18px]" />
                {label}
              </button>
            );
          })}
        </nav>

        <div className="px-3 pb-4">
          <a
            href="/docs"
            onClick={(e) => {
              // Link to the running backend's Swagger UI.
              e.preventDefault();
              window.open('http://localhost:8000/docs', '_blank', 'noopener');
            }}
            className="flex items-center gap-2 px-3 py-2 mb-2 rounded-xl text-xs text-slate-500 hover:text-slate-300 hover:bg-slate-800/50 transition-colors"
          >
            <ExternalLink className="w-3.5 h-3.5" /> API Docs
          </a>
          <div className="flex items-center gap-3 px-3 py-2.5 rounded-xl bg-dark-card border border-dark-border">
            <div className="w-8 h-8 shrink-0 rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-xs font-bold text-white">
              {initialsOf(user)}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-slate-200 truncate">{user?.name}</p>
              <p className="text-[10px] text-slate-500 truncate">{user?.company || user?.email}</p>
            </div>
            <button
              onClick={handleLogout}
              title="Sign out"
              className="p-1.5 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 min-w-0 pt-14 lg:pt-0">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">{children}</div>
      </main>
    </div>
  );
};

export const PageHeader = ({ title, subtitle, actions }) => (
  <div className="flex flex-wrap items-start justify-between gap-4 mb-8">
    <div>
      <h1 className="text-2xl font-bold text-slate-100 tracking-tight">{title}</h1>
      {subtitle && <p className="text-sm text-slate-500 mt-1">{subtitle}</p>}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
  </div>
);

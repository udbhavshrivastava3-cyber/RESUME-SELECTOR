import React, { useEffect, useState, useCallback } from 'react';
import { Settings as SettingsIcon, Database, Brain, Sun, Moon, Loader2, RefreshCw } from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import { useAuth } from '../context/AuthContext';
import { PageHeader } from '../components/app/AppShell';
import { Chip, EmptyState } from '../components/common/widgets';
import { API_URL } from '../services/api';

export const SettingsPage = () => {
  const { isDark, toggleTheme } = useTheme();
  const { user } = useAuth();
  const [health, setHealth] = useState(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState(null);

  const checkHealth = useCallback(async () => {
    setChecking(true);
    setError(null);
    try {
      // /api/health sits outside the /auth-protected routes.
      const base = API_URL.replace(/\/api\/?$/, '');
      const resp = await fetch(`${base}/api/health`);
      const payload = await resp.json();
      setHealth(payload?.data || payload);
    } catch (err) {
      setError('Backend unreachable — is FastAPI running on ' + base + '?');
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => { checkHealth(); }, [checkHealth]);

  const embedding = health?.embedding || {};
  const ai = health?.ai || {};

  return (
    <>
      <PageHeader title="Settings" subtitle="Application preferences and backend connection status" />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Appearance */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <SettingsIcon className="w-4 h-4 text-indigo-400" /> Appearance
          </h3>
          <button
            onClick={toggleTheme}
            className="w-full flex items-center justify-between bg-dark-bg border border-dark-border rounded-xl px-4 py-3.5 hover:border-slate-600 transition-colors"
          >
            <span className="flex items-center gap-3">
              {isDark ? <Moon className="w-4 h-4 text-indigo-400" /> : <Sun className="w-4 h-4 text-amber-400" />}
              <span className="text-sm text-slate-300">{isDark ? 'Dark theme' : 'Light theme'}</span>
            </span>
            <span className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${isDark ? 'bg-indigo-600' : 'bg-slate-600'}`}>
              <span className={`inline-block h-4.5 w-4.5 h-5 w-5 transform rounded-full bg-white transition-transform ${isDark ? 'translate-x-5.5 translate-x-6' : 'translate-x-1'}`} />
            </span>
          </button>
          <p className="text-xs text-slate-600 mt-3">
            Theme is stored locally in your browser. Signed in as {user?.email || '—'}.
          </p>
        </div>

        {/* Backend connection */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
              <Database className="w-4 h-4 text-emerald-400" /> Backend Connection
            </h3>
            <button
              onClick={checkHealth}
              className="p-2 rounded-lg text-slate-500 hover:text-slate-200 hover:bg-slate-800/50 transition-colors"
              title="Re-check"
            >
              {checking ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
            </button>
          </div>

          {error ? (
            <EmptyState icon={Database} title="API unreachable" hint={error} />
          ) : !health ? (
            <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-indigo-400" /></div>
          ) : (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">API status</span>
                <Chip className="bg-emerald-500/10 text-emerald-300 border-emerald-500/25 capitalize">{health.status || 'healthy'}</Chip>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">Embedding backend</span>
                <span className="text-xs text-slate-200 font-medium capitalize">{embedding.backend || '—'}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">AI provider</span>
                <span className="text-xs text-slate-200 font-medium">
                  {typeof ai.provider === 'string' && ai.provider ? ai.provider : ai.enabled ? 'configured' : 'deterministic (offline)'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">API base URL</span>
                <span className="text-xs text-slate-500 font-mono truncate max-w-[220px]">{API_URL}</span>
              </div>
            </div>
          )}
        </div>

        {/* About the AI engines */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6 lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <Brain className="w-4 h-4 text-violet-400" /> AI / ML Engines
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {[
              ['Resume Parsing', 'PDF/DOCX text extraction, NLP parsing, skill taxonomy extraction. LLM enrichment when configured.'],
              ['Hybrid Screening', 'Semantic similarity (sentence-transformers) + skill overlap + experience + education + project relevance, blended with weighted scoring.'],
              ['Interview Generation', 'Resume-grounded question synthesis across Technical, Coding, Project, Skill Gap, Behavioral, Situational and HR categories.'],
            ].map(([title, body]) => (
              <div key={title} className="bg-dark-bg border border-dark-border rounded-xl p-4">
                <p className="text-xs font-semibold text-slate-200 mb-1">{title}</p>
                <p className="text-[11px] text-slate-500 leading-relaxed">{body}</p>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-slate-600 mt-4">
            All processing runs server-side in FastAPI. The frontend never accesses MongoDB or AI API keys directly.
          </p>
        </div>
      </div>
    </>
  );
};

import React, { useEffect, useState, useCallback } from 'react';
import { Briefcase, Plus, Trash2, MapPin, Clock, GraduationCap, Loader2, Search } from 'lucide-react';
import { jobsApi } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useNotifications } from '../context/NotificationContext';
import { Button } from '../components/common/Button';
import { Modal } from '../components/common/Modal';
import { Chip, EmptyState } from '../components/common/widgets';
import { PageHeader } from '../components/app/AppShell';

const EMPLOYMENT_TYPES = ['full-time', 'part-time', 'contract', 'internship'];

const emptyForm = {
  title: '', department: 'General', location: 'Remote', employment_type: 'full-time',
  experience_required: '3+ years', education_required: "Bachelor's",
  description: '', required_skills: '', preferred_skills: '',
};

const parseSkills = (s) => s.split(',').map((x) => x.trim()).filter(Boolean);

export const JobsPage = ({ onNavigate }) => {
  const { user } = useAuth();
  const { addToast } = useNotifications();
  const [jobs, setJobs] = useState(null);
  const [error, setError] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState(emptyForm);
  const [saving, setSaving] = useState(false);
  const [search, setSearch] = useState('');

  const load = useCallback(async () => {
    try {
      setError(null);
      const data = await jobsApi.list(search ? { search } : {});
      setJobs(data);
    } catch (err) {
      setError(err.message || 'Could not load jobs.');
    }
  }, [search]);

  useEffect(() => { load(); }, [load]);

  const setField = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!form.title.trim() || !form.description.trim()) {
      addToast('Title and description are required.', 'error');
      return;
    }
    setSaving(true);
    try {
      await jobsApi.create({
        title: form.title,
        department: form.department || undefined,
        company: user?.company || undefined,
        location: form.location,
        employment_type: form.employment_type,
        experience_required: form.experience_required,
        education_required: form.education_required,
        description: form.description,
        required_skills: parseSkills(form.required_skills),
        preferred_skills: parseSkills(form.preferred_skills),
      });
      addToast('Job created.', 'success');
      setShowCreate(false);
      setForm(emptyForm);
      load();
    } catch (err) {
      addToast(err.message || 'Could not create job.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (job) => {
    if (!window.confirm(`Delete job "${job.title}"? This cannot be undone.`)) return;
    try {
      await jobsApi.remove(job.id);
      addToast('Job deleted.', 'success');
      load();
    } catch (err) {
      addToast(err.message || 'Could not delete job.', 'error');
    }
  };

  const inputCls = 'w-full bg-dark-bg border border-dark-border rounded-xl px-3.5 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-indigo-500/50';

  return (
    <>
      <PageHeader
        title="Jobs"
        subtitle="Create job postings and manage open positions"
        actions={<Button icon={Plus} onClick={() => setShowCreate(true)}>New Job</Button>}
      />

      <div className="relative mb-6 max-w-md">
        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search jobs by title, department, location…"
          className={`${inputCls} pl-10`}
        />
      </div>

      {error && <EmptyState icon={Briefcase} title="Could not load jobs" hint={error} action={<Button onClick={load}>Retry</Button>} />}

      {!error && jobs === null && (
        <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>
      )}

      {!error && jobs && jobs.jobs.length === 0 && (
        <EmptyState
          icon={Briefcase}
          title={search ? 'No jobs match your search.' : 'No jobs yet.'}
          hint={search ? 'Try a different search.' : 'Create your first job posting to start screening candidates.'}
          action={<Button icon={Plus} onClick={() => setShowCreate(true)}>New Job</Button>}
        />
      )}

      {!error && jobs && jobs.jobs.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {jobs.jobs.map((job) => (
            <div key={job.id} className="bg-dark-card border border-dark-border rounded-2xl p-5 hover:border-slate-600 transition-colors flex flex-col">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="font-semibold text-slate-100 truncate">{job.title}</h3>
                  <p className="text-xs text-slate-500 mt-0.5">{job.department || 'General'} · {job.company || '—'}</p>
                </div>
                <Chip className="bg-indigo-500/10 text-indigo-300 border-indigo-500/25 shrink-0">{job.status || 'Active'}</Chip>
              </div>

              <p className="text-sm text-slate-400 mt-3 line-clamp-2 flex-1">{job.description}</p>

              <div className="flex flex-wrap gap-1.5 mt-3">
                {(job.required_skills || []).slice(0, 5).map((s) => (
                  <Chip key={s} className="bg-slate-800/60 text-slate-300 border-slate-700">{s}</Chip>
                ))}
                {(job.required_skills || []).length > 5 && (
                  <Chip className="bg-slate-800/40 text-slate-500 border-slate-800">+{job.required_skills.length - 5}</Chip>
                )}
              </div>

              <div className="flex items-center gap-4 mt-4 text-xs text-slate-500">
                <span className="inline-flex items-center gap-1"><MapPin className="w-3.5 h-3.5" />{job.location || '—'}</span>
                <span className="inline-flex items-center gap-1"><Clock className="w-3.5 h-3.5" />{job.employment_type || '—'}</span>
                <span className="inline-flex items-center gap-1"><GraduationCap className="w-3.5 h-3.5" />{job.experience_required || '—'}</span>
                <span className="ml-auto">{job.candidates_count ?? 0} candidates</span>
              </div>

              <div className="flex items-center gap-2 mt-4 pt-4 border-t border-dark-border flex-wrap">
                <Button size="sm" onClick={() => onNavigate('screening', { jobId: job.id })}>Screen Candidates</Button>
                <Button size="sm" variant="ghost" onClick={() => onNavigate('resumes', { jobId: job.id })}>Upload Resumes</Button>
                <Button size="sm" variant="ghost" onClick={() => onNavigate('job-detail', { jobId: job.id })}>Details</Button>
                <button
                  onClick={() => handleDelete(job)}
                  title="Delete job"
                  className="ml-auto p-2 rounded-lg text-slate-600 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create modal */}
      <Modal isOpen={showCreate} onClose={() => setShowCreate(false)} title="Create Job Posting">
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="text-xs text-slate-400 mb-1.5 block">Job Title *</label>
            <input className={inputCls} value={form.title} onChange={setField('title')} placeholder="Senior Backend Engineer" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Location</label>
              <input className={inputCls} value={form.location} onChange={setField('location')} />
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Employment Type</label>
              <select className={inputCls} value={form.employment_type} onChange={setField('employment_type')}>
                {EMPLOYMENT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Experience</label>
              <input className={inputCls} value={form.experience_required} onChange={setField('experience_required')} placeholder="3+ years" />
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Education</label>
              <input className={inputCls} value={form.education_required} onChange={setField('education_required')} placeholder="Bachelor's" />
            </div>
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1.5 block">Description *</label>
            <textarea className={`${inputCls} min-h-[90px] resize-y`} value={form.description} onChange={setField('description')} placeholder="What the role involves, the product, the team…" />
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1.5 block">Required Skills (comma-separated)</label>
            <input className={inputCls} value={form.required_skills} onChange={setField('required_skills')} placeholder="Python, FastAPI, MongoDB, Docker" />
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1.5 block">Preferred Skills (comma-separated)</label>
            <input className={inputCls} value={form.preferred_skills} onChange={setField('preferred_skills')} placeholder="NLP, AWS, Kubernetes" />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="ghost" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button type="submit" isLoading={saving}>Create Job</Button>
          </div>
        </form>
      </Modal>
    </>
  );
};

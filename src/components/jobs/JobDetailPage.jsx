import React, { useEffect, useState, useCallback } from 'react';
import {
  Briefcase, MapPin, Clock, GraduationCap, Building2, Loader2, ArrowLeft,
  Play, Users, Pencil, Trash2, Filter,
} from 'lucide-react';
import { jobsApi, candidatesApi, screeningApi } from '../../services/api';
import { useNotifications } from '../../context/NotificationContext';
import { Button } from '../common/Button';
import { Modal } from '../common/Modal';
import { Chip, EmptyState, ScoreRing, recommendationBadge, scoreColor } from '../common/widgets';

const EMPLOYMENT_TYPES = ['full-time', 'part-time', 'contract', 'internship', 'Full-Time', 'Part-Time', 'Contract', 'Internship'];

const inputCls = 'w-full bg-dark-bg border border-dark-border rounded-xl px-3.5 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/50';

export const JobDetailPage = ({ jobId, onNavigate }) => {
  const { addToast } = useNotifications();
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);
  const [showEdit, setShowEdit] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState(null);
  const [candidates, setCandidates] = useState(null);
  const [screeningNow, setScreeningNow] = useState(false);

  const load = useCallback(async () => {
    try {
      setError(null);
      const data = await jobsApi.get(jobId);
      setJob(data.job);
      const form = {
        title: data.job.title || '',
        department: data.job.department || 'General',
        location: data.job.location || '',
        employment_type: data.job.employment_type || 'full-time',
        experience_required: data.job.experience_required || '',
        education_required: data.job.education_required || '',
        salary_range: data.job.salary_range || '',
        description: data.job.description || '',
        required_skills: (data.job.required_skills || []).join(', '),
        preferred_skills: (data.job.preferred_skills || []).join(', '),
        status: data.job.status || 'Active',
      };
      setForm(form);
    } catch (err) {
      setError(err.message || 'Could not load job.');
    }
  }, [jobId]);

  useEffect(() => { load(); }, [load]);

  // Pipeline candidates for this job
  useEffect(() => {
    if (!jobId) return;
    (async () => {
      try {
        const data = await candidatesApi.list({ job_id: jobId, limit: 100 });
        setCandidates(data.candidates || []);
      } catch {
        setCandidates([]);
      }
    })();
  }, [jobId, job]);

  const setField = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const parseSkills = (s) => s.split(',').map((x) => x.trim()).filter(Boolean);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await jobsApi.update(jobId, {
        title: form.title,
        department: form.department || undefined,
        location: form.location,
        employment_type: form.employment_type,
        experience_required: form.experience_required,
        education_required: form.education_required,
        salary_range: form.salary_range || undefined,
        description: form.description,
        required_skills: parseSkills(form.required_skills),
        preferred_skills: parseSkills(form.preferred_skills),
        status: form.status,
      });
      addToast('Job updated.', 'success');
      setShowEdit(false);
      load();
    } catch (err) {
      addToast(err.message || 'Could not update job.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm(`Delete job "${job?.title}"? This cannot be undone.`)) return;
    try {
      await jobsApi.remove(jobId);
      addToast('Job deleted.', 'success');
      onNavigate('jobs');
    } catch (err) {
      addToast(err.message || 'Could not delete job.', 'error');
    }
  };

  const runScreening = async () => {
    setScreeningNow(true);
    try {
      const data = await screeningApi.runForJob(jobId);
      addToast(`Screened ${data.screened} candidate${data.screened === 1 ? '' : 's'} for ${job.title}.`, 'success');
      const refreshed = await candidatesApi.list({ job_id: jobId, limit: 100 });
      setCandidates(refreshed.candidates || []);
    } catch (err) {
      addToast(err.message || 'Screening failed.', 'error');
    } finally {
      setScreeningNow(false);
    }
  };

  if (error) {
    return (
      <EmptyState
        icon={Briefcase}
        title="Could not load job"
        hint={error}
        action={<Button icon={ArrowLeft} onClick={() => onNavigate('jobs')}>Back to Jobs</Button>}
      />
    );
  }
  if (!job) {
    return <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>;
  }

  return (
    <>
      <button
        onClick={() => onNavigate('jobs')}
        className="inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 mb-4 transition-colors"
      >
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Jobs
      </button>

      <PageHeaderish job={job} actions={
        <div className="flex items-center gap-2">
          <Button size="sm" icon={Pencil} variant="secondary" onClick={() => setShowEdit(true)}>Edit</Button>
          <Button size="sm" icon={Play} isLoading={screeningNow} onClick={runScreening}>Run Screening</Button>
          <button
            onClick={handleDelete}
            title="Delete job"
            className="p-2 rounded-lg text-slate-600 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      } />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* Description */}
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
            <h3 className="text-sm font-semibold text-slate-200 mb-3">Job Description</h3>
            <p className="text-sm text-slate-400 leading-relaxed whitespace-pre-wrap">{job.description}</p>
          </div>

          {/* Skills */}
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-slate-200 mb-2">Required Skills</h3>
              <div className="flex flex-wrap gap-1.5">
                {(job.required_skills || []).map((s) => (
                  <Chip key={s} className="bg-indigo-500/10 text-indigo-300 border-indigo-500/25">{s}</Chip>
                ))}
                {!(job.required_skills || []).length && <p className="text-xs text-slate-500">None specified.</p>}
              </div>
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-200 mb-2">Preferred Skills</h3>
              <div className="flex flex-wrap gap-1.5">
                {(job.preferred_skills || []).map((s) => (
                  <Chip key={s} className="bg-violet-500/10 text-violet-300 border-violet-500/25">{s}</Chip>
                ))}
                {!(job.preferred_skills || []).length && <p className="text-xs text-slate-500">None specified.</p>}
              </div>
            </div>
          </div>
        </div>

        <div className="space-y-6">
          {/* Facts */}
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 space-y-3">
            {[
              [MapPin, 'Location', job.location],
              [Building2, 'Department', job.department],
              [Clock, 'Employment Type', job.employment_type],
              [GraduationCap, 'Experience', job.experience_required],
              [GraduationCap, 'Education', job.education_required],
            ].map(([Icon, label, value], i) => (
              <div key={i} className="flex items-center gap-3">
                <Icon className="w-4 h-4 text-slate-500 shrink-0" />
                <div className="min-w-0">
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">{label}</p>
                  <p className="text-sm text-slate-200 truncate">{value || '—'}</p>
                </div>
              </div>
            ))}
            <div className="flex items-center gap-3 pt-2 border-t border-dark-border">
              <Chip className="bg-emerald-500/10 text-emerald-300 border-emerald-500/25">{job.status || 'Active'}</Chip>
              {job.created_at && <span className="text-xs text-slate-500 ml-auto">Created {new Date(job.created_at).toLocaleDateString()}</span>}
            </div>
          </div>

          {/* Pipeline candidates */}
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                <Users className="w-4 h-4 text-cyan-400" /> Pipeline ({candidates?.length ?? '…'})
              </h3>
              <Button size="xs" variant="ghost" onClick={() => onNavigate('candidates')}>View all</Button>
            </div>
            {candidates === null ? (
              <div className="flex justify-center py-6"><Loader2 className="w-5 h-5 animate-spin text-indigo-400" /></div>
            ) : candidates.length === 0 ? (
              <p className="text-xs text-slate-500 py-4 text-center">
                No candidates yet — upload resumes and run screening for this job.
              </p>
            ) : (
              <div className="space-y-3">
                {candidates.slice(0, 6).map((c) => (
                  <button
                    key={c.id}
                    onClick={() => onNavigate('candidate-detail', c.id)}
                    className="w-full flex items-center gap-3 p-2.5 rounded-xl bg-dark-bg border border-dark-border hover:border-slate-600 transition-colors text-left"
                  >
                    <ScoreRing score={c.match_score} size={38} stroke={4} />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm text-slate-200 truncate">{c.name}</p>
                      <p className="text-xs text-slate-500 truncate">{c.status || 'Screening'}</p>
                    </div>
                    {c.interview_recommendation?.verdict && (
                      <Chip className={`shrink-0 ${recommendationBadge(c.interview_recommendation.verdict)}`}>
                        {c.interview_recommendation.verdict}
                      </Chip>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Edit modal */}
      <Modal isOpen={showEdit} onClose={() => setShowEdit(false)} title="Edit Job Posting">
        {form && (
          <form onSubmit={handleSave} className="space-y-4">
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Job Title *</label>
              <input className={inputCls} value={form.title} onChange={setField('title')} required />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-slate-400 mb-1.5 block">Department</label>
                <input className={inputCls} value={form.department} onChange={setField('department')} />
              </div>
              <div>
                <label className="text-xs text-slate-400 mb-1.5 block">Location</label>
                <input className={inputCls} value={form.location} onChange={setField('location')} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-slate-400 mb-1.5 block">Employment Type</label>
                <select className={inputCls} value={form.employment_type} onChange={setField('employment_type')}>
                  {[...new Set(EMPLOYMENT_TYPES)].map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs text-slate-400 mb-1.5 block">Status</label>
                <select className={inputCls} value={form.status} onChange={setField('status')}>
                  {['Active', 'On Hold', 'Closed'].map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-slate-400 mb-1.5 block">Experience</label>
                <input className={inputCls} value={form.experience_required} onChange={setField('experience_required')} />
              </div>
              <div>
                <label className="text-xs text-slate-400 mb-1.5 block">Education</label>
                <input className={inputCls} value={form.education_required} onChange={setField('education_required')} />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Salary Range</label>
              <input className={inputCls} value={form.salary_range} onChange={setField('salary_range')} placeholder="$120,000 - $160,000" />
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Description *</label>
              <textarea className={`${inputCls} min-h-[90px] resize-y`} value={form.description} onChange={setField('description')} required />
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Required Skills (comma-separated)</label>
              <input className={inputCls} value={form.required_skills} onChange={setField('required_skills')} />
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Preferred Skills (comma-separated)</label>
              <input className={inputCls} value={form.preferred_skills} onChange={setField('preferred_skills')} />
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <Button variant="ghost" onClick={() => setShowEdit(false)}>Cancel</Button>
              <Button type="submit" isLoading={saving}>Save Changes</Button>
            </div>
          </form>
        )}
      </Modal>
    </>
  );
};

// Local header (PageHeader variant with breadcrumb-ish layout)
const PageHeaderish = ({ job, actions }) => (
  <div className="flex flex-wrap items-start justify-between gap-4 mb-8">
    <div className="min-w-0">
      <div className="flex items-center gap-3 flex-wrap">
        <h1 className="text-2xl font-bold text-slate-100 tracking-tight">{job.title}</h1>
        <Chip className="bg-indigo-500/10 text-indigo-300 border-indigo-500/25">{job.employment_type || '—'}</Chip>
      </div>
      <p className="text-sm text-slate-500 mt-1 flex items-center gap-2 flex-wrap">
        <span className="inline-flex items-center gap-1"><Building2 className="w-3.5 h-3.5" />{job.company || job.department || '—'}</span>
        <span className="inline-flex items-center gap-1"><MapPin className="w-3.5 h-3.5" />{job.location || '—'}</span>
        <span className="inline-flex items-center gap-1"><Filter className="w-3.5 h-3.5" />{job.experience_required || '—'}</span>
      </p>
    </div>
    {actions && <div className="flex items-center gap-2">{actions}</div>}
  </div>
);

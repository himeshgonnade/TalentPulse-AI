import React, { useEffect, useState } from 'react';
import { Plus, Edit3, Power, Users, Download, X, Sparkles } from 'lucide-react';
import { apiRequest, downloadResumeFile } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { Application, ApplicationStatus, Job } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { ScoreGauge } from '../components/ScoreGauge';

const STATUS_OPTIONS: ApplicationStatus[] = [
  'Applied',
  'Under Review',
  'Shortlisted',
  'Interview',
  'Offered',
  'Rejected',
];

export const HrDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [applicants, setApplicants] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Create / Edit modal
  const [showModal, setShowModal] = useState(false);
  const [editingJob, setEditingJob] = useState<Job | null>(null);
  const [title, setTitle] = useState('');
  const [company, setCompany] = useState(user?.company || '');
  const [location, setLocation] = useState('');
  const [experienceRequired, setExperienceRequired] = useState('');
  const [skillsInput, setSkillsInput] = useState('');
  const [description, setDescription] = useState('');
  const [saving, setSaving] = useState(false);

  const loadJobs = async () => {
    setLoading(true);
    setError('');
    try {
      const list = await apiRequest<Job[]>('/api/jobs/my');
      setJobs(list);
      if (selectedJob) {
        const updated = list.find((j) => j.id === selectedJob.id) || null;
        setSelectedJob(updated);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load HR jobs');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
  }, []);

  const loadApplicants = async (job: Job) => {
    setSelectedJob(job);
    setError('');
    try {
      const list = await apiRequest<Application[]>(`/api/applications/job/${job.id}`);
      setApplicants(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load applicants');
    }
  };

  const openCreateModal = () => {
    setEditingJob(null);
    setTitle('');
    setCompany(user?.company || '');
    setLocation('');
    setExperienceRequired('1-3 years');
    setSkillsInput('');
    setDescription('');
    setShowModal(true);
  };

  const openEditModal = (job: Job) => {
    setEditingJob(job);
    setTitle(job.title);
    setCompany(job.company);
    setLocation(job.location);
    setExperienceRequired(job.experience_required);
    setSkillsInput(job.required_skills.join(', '));
    setDescription(job.description);
    setShowModal(true);
  };

  const handleSaveJob = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    const required_skills = skillsInput
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      if (editingJob) {
        await apiRequest(`/api/jobs/${editingJob.id}`, {
          method: 'PATCH',
          body: JSON.stringify({
            title,
            company,
            location,
            experience_required: experienceRequired,
            required_skills,
            description,
          }),
        });
      } else {
        await apiRequest('/api/jobs', {
          method: 'POST',
          body: JSON.stringify({
            title,
            company,
            location,
            experience_required: experienceRequired,
            required_skills,
            description,
          }),
        });
      }
      setShowModal(false);
      await loadJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save job');
    } finally {
      setSaving(false);
    }
  };

  const toggleActive = async (job: Job) => {
    try {
      const action = job.is_active ? 'deactivate' : 'activate';
      await apiRequest(`/api/jobs/${job.id}/${action}`, { method: 'PATCH' });
      await loadJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to toggle job status');
    }
  };

  const handleStatusChange = async (appId: number, status: ApplicationStatus, hrNotes?: string) => {
    try {
      const updated = await apiRequest<Application>(`/api/applications/${appId}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status, hr_notes: hrNotes }),
      });
      setApplicants((prev) => prev.map((a) => (a.id === appId ? updated : a)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update status');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">HR Recruitment Portal</h1>
          <p className="text-sm text-slate-500">
            Create &amp; manage job postings and review AI-ranked applicants.
          </p>
        </div>
        <button
          onClick={openCreateModal}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold shadow-sm cursor-pointer"
        >
          <Plus className="w-4 h-4" /> Post New Job
        </button>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">{error}</div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Jobs List */}
        <div className="lg:col-span-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-700 uppercase tracking-wider">Your Job Postings</h2>
          {loading ? (
            <div className="text-sm text-slate-500 py-8">Loading postings...</div>
          ) : jobs.length === 0 ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">
              No job postings yet. Click &ldquo;Post New Job&rdquo; to create your first role.
            </div>
          ) : (
            jobs.map((job) => (
              <div
                key={job.id}
                onClick={() => loadApplicants(job)}
                className={`bg-white rounded-2xl border p-4 shadow-sm cursor-pointer transition-all space-y-2.5 ${
                  selectedJob?.id === job.id ? 'border-indigo-500 ring-2 ring-indigo-100' : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-bold text-slate-900 text-sm">{job.title}</h3>
                    <p className="text-xs text-slate-500">{job.company} · {job.location}</p>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                      job.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    {job.is_active ? 'Active' : 'Inactive'}
                  </span>
                </div>

                <div className="flex items-center justify-between pt-1 border-t border-slate-100">
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700">
                    <Users className="w-3.5 h-3.5" /> {job.applicant_count} Applicant(s)
                  </span>
                  <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                    <button
                      onClick={() => openEditModal(job)}
                      className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 cursor-pointer"
                      title="Edit job"
                    >
                      <Edit3 className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => toggleActive(job)}
                      className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-amber-700 cursor-pointer"
                      title={job.is_active ? 'Deactivate job' : 'Reactivate job'}
                    >
                      <Power className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Applicants Panel */}
        <div className="lg:col-span-7 space-y-3">
          <h2 className="text-sm font-bold text-slate-700 uppercase tracking-wider flex items-center gap-1.5">
            <Sparkles className="w-4 h-4 text-indigo-600" />
            {selectedJob ? `AI-Ranked Applicants · ${selectedJob.title}` : 'Select a job to view applicants'}
          </h2>

          {!selectedJob ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
              Click on any job posting on the left to inspect applicants, download resumes, and update statuses.
            </div>
          ) : applicants.length === 0 ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
              No candidates have applied to this job yet.
            </div>
          ) : (
            <div className="space-y-4">
              {applicants.map((app) => (
                <div key={app.id} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-bold text-slate-900">{app.candidate_name}</h3>
                        <StatusBadge status={app.status} />
                        {app.compatibility_score !== null && app.compatibility_score !== undefined && (
                          <ScoreGauge score={app.compatibility_score} label="AI Match" size="sm" />
                        )}
                      </div>
                      <p className="text-xs text-slate-500">{app.candidate_email} · Resume: {app.resume_filename}</p>
                    </div>

                    <button
                      onClick={() => downloadResumeFile(app.id, app.resume_filename)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 cursor-pointer"
                    >
                      <Download className="w-3.5 h-3.5" /> Download PDF
                    </button>
                  </div>

                  {app.cover_note && (
                    <p className="text-xs text-slate-700 bg-slate-50 p-3 rounded-xl border border-slate-200">
                      <strong>Cover Note:</strong> {app.cover_note}
                    </p>
                  )}

                  <div className="flex flex-wrap gap-1.5">
                    {app.matching_skills.map((s) => (
                      <span key={s} className="px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-medium">
                        ✓ {s}
                      </span>
                    ))}
                    {app.missing_skills.map((s) => (
                      <span key={s} className="px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200 text-xs font-medium">
                        Missing: {s}
                      </span>
                    ))}
                  </div>

                  <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 pt-2 border-t border-slate-100">
                    <label className="text-xs font-semibold text-slate-600">Update Status:</label>
                    <select
                      value={app.status}
                      onChange={(e) => handleStatusChange(app.id, e.target.value as ApplicationStatus, app.hr_notes || undefined)}
                      className="px-3 py-1.5 rounded-xl border border-slate-300 text-xs font-medium focus:ring-2 focus:ring-indigo-500 outline-none"
                    >
                      {STATUS_OPTIONS.map((st) => (
                        <option key={st} value={st}>{st}</option>
                      ))}
                    </select>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Create / Edit Job Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 shadow-xl border border-slate-200 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">
                {editingJob ? 'Edit Job Posting' : 'Create New Job Posting'}
              </h3>
              <button onClick={() => setShowModal(false)} className="text-slate-400 hover:text-slate-600 cursor-pointer">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSaveJob} className="space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Job Title</label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Senior Backend Engineer"
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div className="grid sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Company</label>
                  <input
                    type="text"
                    required
                    value={company}
                    onChange={(e) => setCompany(e.target.value)}
                    placeholder="Nexora Labs"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Location</label>
                  <input
                    type="text"
                    required
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="Remote / Hybrid"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>
              <div className="grid sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Experience Required</label>
                  <input
                    type="text"
                    required
                    value={experienceRequired}
                    onChange={(e) => setExperienceRequired(e.target.value)}
                    placeholder="2-4 years"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Required Skills (comma-separated)</label>
                  <input
                    type="text"
                    required
                    value={skillsInput}
                    onChange={(e) => setSkillsInput(e.target.value)}
                    placeholder="Python, FastAPI, React, Docker"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Job Description</label>
                <textarea
                  required
                  minLength={20}
                  rows={4}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe responsibilities, stack, and expectations..."
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-slate-700 text-sm font-medium cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-60 cursor-pointer"
                >
                  {saving ? 'Saving...' : editingJob ? 'Save Changes' : 'Publish Job'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};


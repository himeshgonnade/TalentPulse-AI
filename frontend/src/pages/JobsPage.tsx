import React, { useEffect, useState } from 'react';
import { Briefcase, MapPin, Clock, Search, Sparkles, CheckCircle2, Send, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { Job, JobRecommendation, Resume } from '../types';
import { ScoreGauge } from '../components/ScoreGauge';

interface JobsPageProps {
  onOpenStudioWithJob: (jobId: number) => void;
}

export const JobsPage: React.FC<JobsPageProps> = ({ onOpenStudioWithJob }) => {
  const { user } = useAuth();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [recommendations, setRecommendations] = useState<Record<number, JobRecommendation>>({});
  const [query, setQuery] = useState('');
  const [locationFilter, setLocationFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Apply modal state
  const [applyJob, setApplyJob] = useState<Job | null>(null);
  const [selectedResumeId, setSelectedResumeId] = useState<number | ''>('');
  const [coverNote, setCoverNote] = useState('');
  const [applying, setApplying] = useState(false);

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams();
      if (query.trim()) params.set('q', query.trim());
      if (locationFilter.trim()) params.set('location', locationFilter.trim());
      const jobList = await apiRequest<Job[]>(`/api/jobs?${params.toString()}`);
      setJobs(jobList);

      if (user?.role === 'candidate') {
        const myResumes = await apiRequest<Resume[]>('/api/resumes');
        setResumes(myResumes);
        if (myResumes.length > 0) {
          setSelectedResumeId((prev) => prev || myResumes[0].id);
          const recs = await apiRequest<JobRecommendation[]>(`/api/ai/recommendations/${myResumes[0].id}`);
          const map: Record<number, JobRecommendation> = {};
          recs.forEach((r) => { map[r.job.id] = r; });
          setRecommendations(map);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load jobs');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [user?.id]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadData();
  };

  const handleApplySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!applyJob || !selectedResumeId) return;
    setApplying(true);
    setError('');
    try {
      await apiRequest('/api/applications', {
        method: 'POST',
        body: JSON.stringify({
          job_id: applyJob.id,
          resume_id: Number(selectedResumeId),
          cover_note: coverNote || undefined,
        }),
      });
      setSuccessMsg(`Successfully applied to "${applyJob.title}" at ${applyJob.company}!`);
      setApplyJob(null);
      setCoverNote('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit application');
    } finally {
      setApplying(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Open Positions</h1>
          <p className="text-sm text-slate-500">
            {user?.role === 'candidate'
              ? 'Browse active roles, check your AI match score, and apply with one click.'
              : 'Publicly visible active job postings across the platform.'}
          </p>
        </div>
      </div>

      {/* Search Bar */}
      <form onSubmit={handleSearch} className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm flex flex-col sm:flex-row gap-3">
        <div className="flex-1 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by job title, company, or skill (e.g. FastAPI, React)..."
            className="w-full pl-10 pr-4 py-2 rounded-xl border border-slate-200 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
          />
        </div>
        <div className="sm:w-56 relative">
          <MapPin className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={locationFilter}
            onChange={(e) => setLocationFilter(e.target.value)}
            placeholder="Location (e.g. Remote)"
            className="w-full pl-10 pr-4 py-2 rounded-xl border border-slate-200 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
          />
        </div>
        <button
          type="submit"
          className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold cursor-pointer"
        >
          Search
        </button>
      </form>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">{error}</div>
      )}
      {successMsg && (
        <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm flex items-center justify-between">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg('')} className="text-emerald-700 font-bold cursor-pointer">×</button>
        </div>
      )}

      {loading ? (
        <div className="text-center py-12 text-slate-500 text-sm">Loading open roles...</div>
      ) : jobs.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-slate-500">
          No matching active jobs found.
        </div>
      ) : (
        <div className="grid gap-4">
          {jobs.map((job) => {
            const rec = recommendations[job.id];
            return (
              <div
                key={job.id}
                className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm hover:border-indigo-200 transition-all"
              >
                <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
                  <div className="space-y-2 flex-1">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h2 className="text-lg font-bold text-slate-900">{job.title}</h2>
                      {rec && <ScoreGauge score={rec.compatibility_score} label="AI Fit" size="sm" />}
                      {job.has_applied && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Applied
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-4 text-sm text-slate-600">
                      <span className="inline-flex items-center gap-1 font-medium text-slate-800">
                        <Briefcase className="w-4 h-4 text-slate-400" /> {job.company}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="w-4 h-4 text-slate-400" /> {job.location}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="w-4 h-4 text-slate-400" /> {job.experience_required}
                      </span>
                    </div>

                    <p className="text-sm text-slate-600 leading-relaxed pt-1">{job.description}</p>

                    <div className="flex flex-wrap gap-1.5 pt-2">
                      {job.required_skills.map((skill) => {
                        const isMatch = rec?.matching_skills.includes(skill);
                        return (
                          <span
                            key={skill}
                            className={`px-2.5 py-1 rounded-lg text-xs font-medium border ${
                              isMatch
                                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                                : 'bg-slate-50 text-slate-700 border-slate-200'
                            }`}
                          >
                            {skill}
                          </span>
                        );
                      })}
                    </div>
                  </div>

                  {user?.role === 'candidate' && (
                    <div className="flex sm:flex-row md:flex-col gap-2 shrink-0">
                      <button
                        onClick={() => onOpenStudioWithJob(job.id)}
                        className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100 text-sm font-semibold cursor-pointer"
                      >
                        <Sparkles className="w-4 h-4" /> Analyze Resume
                      </button>
                      <button
                        disabled={job.has_applied}
                        onClick={() => setApplyJob(job)}
                        className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:bg-slate-200 disabled:text-slate-500 cursor-pointer disabled:cursor-not-allowed"
                      >
                        <Send className="w-4 h-4" /> {job.has_applied ? 'Already Applied' : 'Apply Now'}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Apply Modal */}
      {applyJob && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl border border-slate-200 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="text-lg font-bold text-slate-900">Apply to {applyJob.title}</h3>
                <p className="text-sm text-slate-500">{applyJob.company} · {applyJob.location}</p>
              </div>
              <button onClick={() => setApplyJob(null)} className="text-slate-400 hover:text-slate-600 cursor-pointer">
                <X className="w-5 h-5" />
              </button>
            </div>

            {resumes.length === 0 ? (
              <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">
                You haven&apos;t uploaded a PDF resume yet. Go to <strong>AI Resume Studio</strong> first to upload your resume.
              </div>
            ) : (
              <form onSubmit={handleApplySubmit} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Select Resume (PDF)</label>
                  <select
                    required
                    value={selectedResumeId}
                    onChange={(e) => setSelectedResumeId(Number(e.target.value))}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
                  >
                    {resumes.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.filename} ({r.extracted_skills.length} skills · ~{r.estimated_years_experience} yrs)
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Cover Note <span className="text-slate-400 font-normal">(Optional)</span>
                  </label>
                  <textarea
                    rows={4}
                    value={coverNote}
                    onChange={(e) => setCoverNote(e.target.value)}
                    placeholder="Briefly highlight why your experience fits this role..."
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setApplyJob(null)}
                    className="px-4 py-2 rounded-xl border border-slate-200 text-slate-700 text-sm font-medium hover:bg-slate-50 cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={applying}
                    className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-60 cursor-pointer"
                  >
                    {applying ? 'Submitting...' : 'Submit Application'}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
};


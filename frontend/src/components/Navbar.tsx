import React from 'react';
import { Briefcase, FileText, LogOut, Sparkles, ClipboardList, LayoutDashboard } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export type NavTab = 'jobs' | 'resume-studio' | 'applications' | 'hr-dashboard';

interface NavbarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
}

export const Navbar: React.FC<NavbarProps> = ({ activeTab, onSelectTab }) => {
  const { user, logout } = useAuth();

  if (!user) return null;

  const candidateTabs: { id: NavTab; label: string; icon: React.ReactNode }[] = [
    { id: 'jobs', label: 'Browse Jobs', icon: <Briefcase className="w-4 h-4" /> },
    { id: 'resume-studio', label: 'AI Resume Studio', icon: <Sparkles className="w-4 h-4" /> },
    { id: 'applications', label: 'My Applications', icon: <ClipboardList className="w-4 h-4" /> },
  ];

  const hrTabs: { id: NavTab; label: string; icon: React.ReactNode }[] = [
    { id: 'hr-dashboard', label: 'HR Portal', icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: 'jobs', label: 'All Public Jobs', icon: <Briefcase className="w-4 h-4" /> },
  ];

  const tabs = user.role === 'hr' ? hrTabs : candidateTabs;

  return (
    <header className="sticky top-0 z-30 bg-white/90 backdrop-blur border-b border-slate-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-sm">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <span className="font-bold text-slate-900 tracking-tight text-lg">TalentPulse</span>
            <span className="ml-1.5 text-xs font-semibold px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200">
              AI
            </span>
          </div>
        </div>

        <nav className="flex items-center gap-1 sm:gap-2">
          {tabs.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => onSelectTab(tab.id)}
                className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors cursor-pointer ${
                  active
                    ? 'bg-indigo-50 text-indigo-700 border border-indigo-200'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                {tab.icon}
                <span className="hidden sm:inline">{tab.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="flex items-center gap-3">
          <div className="hidden md:flex flex-col items-end">
            <span className="text-sm font-semibold text-slate-800">{user.full_name}</span>
            <span className="text-xs text-slate-500 uppercase tracking-wider font-medium">
              {user.role === 'hr' ? `HR · ${user.company || 'Recruiter'}` : 'Candidate'}
            </span>
          </div>
          <button
            onClick={logout}
            title="Sign out"
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium text-slate-600 hover:text-rose-700 hover:bg-rose-50 border border-slate-200 transition-colors cursor-pointer"
          >
            <LogOut className="w-4 h-4" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        </div>
      </div>
    </header>
  );
};


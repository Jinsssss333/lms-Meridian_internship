import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'react-hot-toast';
import { AuthProvider, useAuth } from './store/auth';
import AppLayout from './components/Layout/AppLayout';

// Pages
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import LeadsPage from './pages/LeadsPage';
import LeadDetailPage from './pages/LeadDetailPage';
import ReportsPage from './pages/ReportsPage';
import PipelineReviewPage from './pages/PipelineReviewPage';
import UsersPage from './pages/UsersPage';
import TeamsPage from './pages/TeamsPage';
import SettingsPage from './pages/SettingsPage';
import LeadSourcesPage from './pages/master/LeadSourcesPage';
import LeadForPage from './pages/master/LeadForPage';
import FreshFollowupPage from './pages/contacts/FreshFollowupPage';
import RepeatFollowupPage from './pages/contacts/RepeatFollowupPage';
import AddFollowupPage from './pages/contacts/AddFollowupPage';
import BulkFollowupPage from './pages/contacts/BulkFollowupPage';
import TodayFollowupPage from './pages/contacts/TodayFollowupPage';
import TasksPage from './pages/tasks/TasksPage';
import TaskCategoryPage from './pages/tasks/TaskCategoryPage';
import LabelMasterPage from './pages/tasks/LabelMasterPage';
import EmailTemplatesPage from './pages/templates/EmailTemplatesPage';
import WhatsAppTemplatesPage from './pages/templates/WhatsAppTemplatesPage';
import AssignFunctionalityPage from './pages/admin/AssignFunctionalityPage';
import AssignMenuPage from './pages/admin/AssignMenuPage';
import AddContactPage from './pages/contacts/AddContactPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 30_000 },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  if (isLoading) return <div className="page-loading"><div className="spinner" /></div>;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function AppRoutes() {
  const { isAuthenticated } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={isAuthenticated ? <Navigate to="/dashboard" replace /> : <LoginPage />} />
      <Route path="/" element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="leads" element={<LeadsPage />} />
        <Route path="leads/:id" element={<LeadDetailPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="pipeline" element={<PipelineReviewPage />} />
        <Route path="admin/users" element={<UsersPage />} />
        <Route path="admin/teams" element={<TeamsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="master/lead-sources" element={<LeadSourcesPage />} />
        <Route path="master/lead-for" element={<LeadForPage />} />
        <Route path="leads/fresh" element={<FreshFollowupPage />} />
        <Route path="leads/repeat" element={<RepeatFollowupPage />} />
        <Route path="leads/bulk" element={<BulkFollowupPage />} />
        <Route path="leads/today" element={<TodayFollowupPage />} />
        <Route path="leads/:id/followup" element={<AddFollowupPage />} />
        <Route path="tasks" element={<TasksPage />} />
        <Route path="tasks/categories" element={<TaskCategoryPage />} />
        <Route path="tasks/labels" element={<LabelMasterPage />} />
        <Route path="templates/email" element={<EmailTemplatesPage />} />
        <Route path="templates/whatsapp" element={<WhatsAppTemplatesPage />} />
        <Route path="admin/permissions" element={<AssignFunctionalityPage />} />
        <Route path="admin/menu" element={<AssignMenuPage />} />
        <Route path="contacts/new" element={<AddContactPage />} />
        <Route path="leads/new" element={<AddContactPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
          <Toaster
            position="top-right"
            toastOptions={{
              style: {
                background: '#ffffff',
                color: '#1D1D1F',
                border: '1px solid rgba(226, 232, 240, 0.8)',
                borderRadius: '10px',
                boxShadow: '0 4px 20px rgba(0,0,0,0.01)',
              },
            }}
          />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

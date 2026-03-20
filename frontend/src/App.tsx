import { Navigate, Route, Routes } from 'react-router-dom';
import AuthGuard from './components/AuthGuard';
import MainLayout from './layouts/MainLayout';
import AnalysisPage from './pages/Analysis/AnalysisPage';
import LoginPage from './pages/Auth/LoginPage';
import RegisterPage from './pages/Auth/RegisterPage';
import BatchDetailPage from './pages/BatchDetail/BatchDetailPage';
import TaskMonitorPage from './pages/Monitor/TaskMonitorPage';
import NotificationsPage from './pages/Notifications/NotificationsPage';
import PipelineListPage from './pages/Pipeline/PipelineListPage';
import ProjectListPage from './pages/Project/ProjectListPage';
import ToolsPage from './pages/Tools/ToolsPage';
import { isAuthenticated } from './stores/auth';
import { ROUTES } from './utils/routes';

function RootRedirect() {
  if (isAuthenticated()) {
    return <Navigate replace to={ROUTES.pipeline} />;
  }

  return <Navigate replace to={ROUTES.login} />;
}

function App() {
  return (
    <Routes>
      <Route path={ROUTES.root} element={<RootRedirect />} />
      <Route path={ROUTES.login} element={<LoginPage />} />
      <Route path={ROUTES.register} element={<RegisterPage />} />

      <Route element={<AuthGuard />}>
        <Route element={<MainLayout />}>
          <Route path={ROUTES.pipeline} element={<PipelineListPage />} />
          <Route path={ROUTES.analysis} element={<AnalysisPage />} />
          <Route path={ROUTES.monitor} element={<TaskMonitorPage />} />
          <Route path={ROUTES.batchDetail} element={<BatchDetailPage />} />
          <Route path={ROUTES.projects} element={<ProjectListPage />} />
          <Route path={ROUTES.notifications} element={<NotificationsPage />} />
          <Route path={ROUTES.tools} element={<ToolsPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate replace to={ROUTES.root} />} />
    </Routes>
  );
}

export default App;

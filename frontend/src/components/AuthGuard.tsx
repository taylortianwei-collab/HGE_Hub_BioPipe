import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { isAuthenticated } from '../stores/auth';
import { ROUTES } from '../utils/routes';

function AuthGuard() {
  const location = useLocation();

  if (!isAuthenticated()) {
    return <Navigate replace to={ROUTES.login} state={{ from: location }} />;
  }

  return <Outlet />;
}

export default AuthGuard;

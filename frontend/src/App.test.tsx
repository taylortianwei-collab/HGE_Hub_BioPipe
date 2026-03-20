import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App';
import { ACCESS_TOKEN_STORAGE_KEY } from './stores/auth';
import { renderWithProviders } from './test/test-utils';
import { ROUTES } from './utils/routes';

describe('App routes', () => {
  it('redirects unauthenticated users to the login page', () => {
    renderWithProviders(<App />, { initialEntries: [ROUTES.pipeline] });

    expect(screen.getByRole('heading', { level: 3, name: 'Sign in' })).toBeInTheDocument();
  });

  it('switches routes from sidebar navigation when authenticated', async () => {
    const user = userEvent.setup();
    window.localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, 'test-token');

    renderWithProviders(<App />, { initialEntries: [ROUTES.pipeline] });

    expect(screen.getByRole('heading', { level: 2, name: 'Pipeline Management' })).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: 'Project Management' }));

    expect(screen.getByRole('heading', { level: 2, name: 'Project Management' })).toBeInTheDocument();
  });
});

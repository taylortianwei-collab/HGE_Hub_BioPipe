import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { vi } from 'vitest';
import MainLayout from './MainLayout';
import * as notificationsApi from '../api/notifications';
import { ACCESS_TOKEN_STORAGE_KEY, AUTH_USER_STORAGE_KEY } from '../stores/auth';
import { renderWithProviders } from '../test/test-utils';

vi.mock('../api/notifications', () => ({
  NOTIFICATIONS_QUERY_KEY: ['notifications', 'list'],
  NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY: ['notifications', 'unread-count'],
  getNotificationHref: vi.fn(),
  getUnreadNotificationCount: vi.fn(),
  listNotifications: vi.fn(),
  markAllNotificationsRead: vi.fn(),
  markNotificationRead: vi.fn(),
}));

const mockedGetNotificationHref = vi.mocked(notificationsApi.getNotificationHref);
const mockedGetUnreadNotificationCount = vi.mocked(notificationsApi.getUnreadNotificationCount);
const mockedListNotifications = vi.mocked(notificationsApi.listNotifications);
const mockedMarkAllNotificationsRead = vi.mocked(notificationsApi.markAllNotificationsRead);

function renderLayout(initialEntries = ['/pipelines']) {
  return renderWithProviders(
    <Routes>
      <Route element={<MainLayout />}>
        <Route path="/pipelines" element={<div>Layout content</div>} />
        <Route path="/notifications" element={<div>Notifications route</div>} />
      </Route>
    </Routes>,
    { initialEntries },
  );
}

describe('MainLayout', () => {
  beforeEach(() => {
    window.localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, 'test-token');
    window.localStorage.setItem(
      AUTH_USER_STORAGE_KEY,
      JSON.stringify({
        id: 1,
        email: 'operator@example.com',
        is_active: true,
        is_superuser: false,
        date_joined: '2026-03-19T00:00:00Z',
      }),
    );

    mockedGetUnreadNotificationCount.mockResolvedValue(2);
    mockedListNotifications.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 7,
          title: 'Batch failed',
          message: 'Batch GTD202603190007 needs review.',
          source: 'batch_monitor',
          level: 'error',
          is_read: false,
          created_at: '2026-03-19T12:00:00Z',
          related_type: 'Batch',
          related_id: 'GTD202603190007',
        },
      ],
    });
    mockedGetNotificationHref.mockReturnValue(null);
    mockedMarkAllNotificationsRead.mockResolvedValue({ marked_read: 2 });
  });

  it('renders the shell, primary navigation, and notification bell when authenticated', async () => {
    renderLayout();

    expect(await screen.findByText('BioPipe')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Pipeline Management' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Task Monitor' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Project Management' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Tools' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Open notifications' })).toBeInTheDocument();
    expect(screen.getByText('Layout content')).toBeInTheDocument();
  });

  it('opens the notification popover and marks all notifications as read', async () => {
    const user = userEvent.setup();
    renderLayout();

    await user.click(await screen.findByRole('button', { name: 'Open notifications' }));

    expect(await screen.findByText('Recent notifications')).toBeInTheDocument();
    expect(screen.getByText('Batch failed')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Mark All as Read' }));

    await waitFor(() => {
      expect(mockedMarkAllNotificationsRead).toHaveBeenCalledTimes(1);
    });
  });
});

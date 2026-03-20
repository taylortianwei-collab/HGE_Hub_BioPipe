import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import * as notificationsApi from '../../../api/notifications';
import { renderWithProviders } from '../../../test/test-utils';
import NotificationsPage from '../NotificationsPage';

vi.mock('../../../api/notifications', () => ({
  NOTIFICATIONS_QUERY_KEY: ['notifications', 'list'],
  NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY: ['notifications', 'unread-count'],
  deleteNotification: vi.fn(),
  getNotificationHref: vi.fn(),
  getUnreadNotificationCount: vi.fn(),
  listNotifications: vi.fn(),
  markAllNotificationsRead: vi.fn(),
  markNotificationRead: vi.fn(),
  notificationListQueryKey: (params: unknown) => ['notifications', 'list', params],
}));

const mockedDeleteNotification = vi.mocked(notificationsApi.deleteNotification);
const mockedGetNotificationHref = vi.mocked(notificationsApi.getNotificationHref);
const mockedGetUnreadNotificationCount = vi.mocked(notificationsApi.getUnreadNotificationCount);
const mockedListNotifications = vi.mocked(notificationsApi.listNotifications);
const mockedMarkNotificationRead = vi.mocked(notificationsApi.markNotificationRead);

describe('NotificationsPage', () => {
  beforeEach(() => {
    mockedGetUnreadNotificationCount.mockResolvedValue(1);
    mockedListNotifications.mockResolvedValue({
      count: 2,
      next: null,
      previous: null,
      results: [
        {
          id: 1,
          title: 'Batch completed',
          message: 'Batch GTD202603190001 finished successfully.',
          source: 'batch_monitor',
          level: 'info',
          is_read: false,
          created_at: '2026-03-19T12:00:00Z',
          related_type: 'Batch',
          related_id: 'GTD202603190001',
        },
        {
          id: 2,
          title: 'License warning',
          message: 'Pipeline META is running low on balance.',
          source: 'license',
          level: 'warning',
          is_read: true,
          created_at: '2026-03-19T11:00:00Z',
        },
      ],
    });
    mockedGetNotificationHref.mockImplementation((notification) =>
      notification.related_id === 'GTD202603190001' ? '/batches/GTD202603190001' : null,
    );
    mockedMarkNotificationRead.mockResolvedValue({ id: 1, is_read: true });
    mockedDeleteNotification.mockResolvedValue(undefined);
  });

  it('renders the notification list and supports mark-read and delete actions', async () => {
    const user = userEvent.setup();
    renderWithProviders(<NotificationsPage />, { initialEntries: ['/notifications'] });

    expect(await screen.findByRole('heading', { level: 2, name: 'Notifications' })).toBeInTheDocument();
    expect(await screen.findByText('Batch completed')).toBeInTheDocument();
    expect(await screen.findByText('License warning')).toBeInTheDocument();

    const unreadItem = screen.getByText('Batch completed').closest('.notifications-page__item');

    expect(unreadItem).toBeTruthy();

    await user.click(within(unreadItem as HTMLElement).getByRole('button', { name: /Mark as Read/i }));

    await waitFor(() => {
      expect(mockedMarkNotificationRead).toHaveBeenCalledWith(1, expect.anything());
    });

    await user.click(within(unreadItem as HTMLElement).getByRole('button', { name: /Delete/i }));

    await waitFor(() => {
      expect(mockedDeleteNotification).toHaveBeenCalledWith(1, expect.anything());
    });
  });
});

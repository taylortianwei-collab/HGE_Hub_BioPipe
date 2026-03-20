import { ROUTES } from '../utils/routes';
import apiClient from './axios';

export const NOTIFICATIONS_QUERY_KEY = ['notifications', 'list'] as const;
export const NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY = ['notifications', 'unread-count'] as const;

export type NotificationLevel = 'info' | 'success' | 'warning' | 'error' | string;

export type NotificationItem = {
  id: number;
  level: NotificationLevel;
  title: string;
  message: string;
  source: string;
  is_read: boolean;
  created_at: string;
  related_type?: string;
  related_id?: string;
};

export type NotificationListParams = {
  page?: number;
  pageSize?: number;
  unreadOnly?: boolean;
  level?: string;
  source?: string;
};

export type PaginatedNotificationsResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: NotificationItem[];
};

export type NotificationUnreadCountResponse = {
  count: number;
};

export type NotificationReadResponse = {
  id: number;
  is_read: boolean;
};

export type NotificationReadAllResponse = {
  marked_read: number;
};

export function notificationListQueryKey(params: NotificationListParams = {}) {
  return [...NOTIFICATIONS_QUERY_KEY, params] as const;
}

export async function listNotifications(
  params: NotificationListParams = {},
): Promise<PaginatedNotificationsResponse> {
  const response = await apiClient.get<PaginatedNotificationsResponse>('/v1/notifications/', {
    params: {
      level: params.level,
      page: params.page,
      page_size: params.pageSize,
      source: params.source,
      unread_only: params.unreadOnly ? 'true' : undefined,
    },
  });

  return response.data;
}

export async function getUnreadNotificationCount(): Promise<number> {
  const response = await apiClient.get<NotificationUnreadCountResponse>('/v1/notifications/unread-count/');
  return response.data.count;
}

export async function markNotificationRead(notificationId: number): Promise<NotificationReadResponse> {
  const response = await apiClient.post<NotificationReadResponse>(
    `/v1/notifications/${notificationId}/read/`,
  );

  return response.data;
}

export async function markAllNotificationsRead(): Promise<NotificationReadAllResponse> {
  const response = await apiClient.post<NotificationReadAllResponse>('/v1/notifications/read-all/');
  return response.data;
}

export async function deleteNotification(notificationId: number): Promise<void> {
  await apiClient.delete(`/v1/notifications/${notificationId}/`);
}

export function getNotificationHref(
  notification: Pick<NotificationItem, 'related_id' | 'related_type'>,
): string | null {
  if (!notification.related_id || !notification.related_type) {
    return null;
  }

  const normalizedType = notification.related_type.toLowerCase();

  if (normalizedType === 'batch') {
    return ROUTES.batchDetail.replace(':batchId', encodeURIComponent(notification.related_id));
  }

  return null;
}

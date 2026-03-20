import { DeleteOutlined, EyeOutlined, ReadOutlined, ReloadOutlined } from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { App, Alert, Button, Card, Empty, Pagination, Skeleton, Space, Typography } from 'antd';
import { AxiosError } from 'axios';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  deleteNotification,
  getNotificationHref,
  getUnreadNotificationCount,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  notificationListQueryKey,
  NOTIFICATIONS_QUERY_KEY,
  NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY,
} from '../../api/notifications';
import { formatNotificationRelativeTime, getNotificationLevelIcon, getNotificationLevelLabel } from '../../utils/notifications';
import './NotificationsPage.css';

const PAGE_SIZE = 10;

function getErrorMessage(error: unknown, fallback: string) {
  if (error instanceof AxiosError) {
    const detail = error.response?.data;

    if (typeof detail === 'string') {
      return detail;
    }

    if (detail && typeof detail === 'object' && 'detail' in detail && typeof detail.detail === 'string') {
      return detail.detail;
    }
  }

  if (error instanceof Error && error.message) {
    return error.message;
  }

  return fallback;
}

function NotificationsPage() {
  const { message } = App.useApp();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);

  const notificationsQuery = useQuery({
    queryKey: notificationListQueryKey({ page, pageSize: PAGE_SIZE }),
    queryFn: () => listNotifications({ page, pageSize: PAGE_SIZE }),
  });

  const unreadCountQuery = useQuery({
    queryKey: NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY,
    queryFn: getUnreadNotificationCount,
  });

  const notifications = notificationsQuery.data?.results ?? [];
  const totalNotifications = notificationsQuery.data?.count ?? 0;
  const unreadOnPage = useMemo(
    () => notifications.filter((notification) => !notification.is_read).length,
    [notifications],
  );
  const readOnPage = notifications.length - unreadOnPage;

  const refreshNotifications = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY }),
      queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY }),
    ]);
  };

  const markAllMutation = useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: async (response) => {
      await refreshNotifications();
      message.success(
        response.marked_read > 0
          ? `Marked ${response.marked_read} notification${response.marked_read === 1 ? '' : 's'} as read.`
          : 'All notifications are already read.',
      );
    },
    onError: () => {
      message.error('Unable to mark all notifications as read.');
    },
  });

  const markReadMutation = useMutation({
    mutationFn: markNotificationRead,
    onSuccess: async () => {
      await refreshNotifications();
      message.success('Notification marked as read.');
    },
    onError: () => {
      message.error('Unable to mark this notification as read.');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: deleteNotification,
    onSuccess: async () => {
      await refreshNotifications();
      message.success('Notification deleted.');
    },
    onError: () => {
      message.error('Unable to delete this notification.');
    },
  });

  const summaryCards = [
    {
      label: 'Total notifications',
      value: totalNotifications,
    },
    {
      label: 'Unread overall',
      value: unreadCountQuery.data ?? 0,
    },
    {
      label: 'Unread on this page',
      value: unreadOnPage,
    },
    {
      label: 'Read on this page',
      value: readOnPage,
    },
  ];

  return (
    <div className="notifications-page">
      <section className="notifications-page__hero">
        <div className="notifications-page__hero-copy">
          <Typography.Title className="notifications-page__hero-title" level={2}>
            Notifications
          </Typography.Title>
          <Typography.Paragraph className="notifications-page__hero-subtitle">
            Review pipeline events, clear unread items, and jump into related work whenever the API
            includes a routable resource reference.
          </Typography.Paragraph>
        </div>

        <Space className="notifications-page__hero-actions" size="middle" wrap>
          <Button icon={<ReloadOutlined />} onClick={() => void notificationsQuery.refetch()}>
            Refresh
          </Button>
          <Button
            disabled={(unreadCountQuery.data ?? 0) === 0}
            icon={<ReadOutlined />}
            loading={markAllMutation.isPending}
            onClick={() => markAllMutation.mutate()}
            type="primary"
          >
            Mark All as Read
          </Button>
        </Space>
      </section>

      <section className="notifications-page__summary-grid">
        {summaryCards.map((item) => (
          <Card className="notifications-page__summary-card" key={item.label}>
            <Typography.Text type="secondary">{item.label}</Typography.Text>
            <Typography.Title className="notifications-page__summary-value" level={3}>
              {item.value}
            </Typography.Title>
          </Card>
        ))}
      </section>

      {notificationsQuery.isError ? (
        <Alert
          action={
            <Button icon={<ReloadOutlined />} onClick={() => void notificationsQuery.refetch()} size="small">
              Retry
            </Button>
          }
          description={getErrorMessage(notificationsQuery.error, 'Unable to load notifications.')}
          showIcon
          title="Notification feed unavailable"
          type="error"
        />
      ) : null}

      <Card className="notifications-page__list-card">
        <div className="notifications-page__list-header">
          <div>
            <Typography.Title className="notifications-page__section-title" level={4}>
              Inbox
            </Typography.Title>
            <Typography.Paragraph className="notifications-page__section-copy">
              Open actions are visible only when the backend list payload exposes related resource
              fields such as related_type and related_id.
            </Typography.Paragraph>
          </div>
        </div>

        {notificationsQuery.isLoading || unreadCountQuery.isLoading ? (
          <div className="notifications-page__loading">
            <Skeleton active paragraph={{ rows: 4 }} title={false} />
          </div>
        ) : notifications.length === 0 ? (
          <Empty description="No notifications to show." image={Empty.PRESENTED_IMAGE_SIMPLE} />
        ) : (
          <div className="notifications-page__list">
            {notifications.map((notification) => {
              const href = getNotificationHref(notification);

              return (
                <div
                  className={`notifications-page__item ${notification.is_read ? '' : 'notifications-page__item--unread'}`}
                  key={notification.id}
                >
                  <div className="notifications-page__item-main">
                    <span
                      aria-label={getNotificationLevelLabel(notification.level)}
                      className={`notifications-page__item-icon notifications-page__item-icon--${notification.level}`}
                    >
                      {getNotificationLevelIcon(notification.level)}
                    </span>

                    <div className="notifications-page__item-copy">
                      <div className="notifications-page__item-row">
                        <Typography.Title className="notifications-page__item-title" level={5}>
                          {notification.title}
                        </Typography.Title>
                        <Typography.Text className="notifications-page__item-time">
                          {formatNotificationRelativeTime(notification.created_at)}
                        </Typography.Text>
                      </div>

                      <Typography.Paragraph className="notifications-page__item-message">
                        {notification.message}
                      </Typography.Paragraph>

                      <Typography.Text className="notifications-page__item-source">
                        Source: {notification.source}
                      </Typography.Text>
                    </div>
                  </div>

                  <Space className="notifications-page__item-actions" size="small" wrap>
                    {href ? (
                      <Button
                        icon={<EyeOutlined />}
                        onClick={async () => {
                          if (!notification.is_read) {
                            try {
                              await markReadMutation.mutateAsync(notification.id);
                            } catch {}
                          }

                          navigate(href);
                        }}
                      >
                        Open
                      </Button>
                    ) : null}

                    {!notification.is_read ? (
                      <Button
                        icon={<ReadOutlined />}
                        loading={markReadMutation.isPending && markReadMutation.variables === notification.id}
                        onClick={() => markReadMutation.mutate(notification.id)}
                      >
                        Mark as Read
                      </Button>
                    ) : null}

                    <Button
                      danger
                      icon={<DeleteOutlined />}
                      loading={deleteMutation.isPending && deleteMutation.variables === notification.id}
                      onClick={() => deleteMutation.mutate(notification.id)}
                    >
                      Delete
                    </Button>
                  </Space>
                </div>
              );
            })}
          </div>
        )}

        {totalNotifications > PAGE_SIZE ? (
          <Pagination
            align="end"
            current={page}
            onChange={(nextPage) => setPage(nextPage)}
            pageSize={PAGE_SIZE}
            total={totalNotifications}
          />
        ) : null}
      </Card>
    </div>
  );
}

export default NotificationsPage;

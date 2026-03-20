import {
  ApartmentOutlined,
  BellOutlined,
  DashboardOutlined,
  FolderOpenOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  ToolOutlined,
} from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  App,
  Avatar,
  Badge,
  Breadcrumb,
  Button,
  Empty,
  Layout,
  Menu,
  Popover,
  Skeleton,
  Typography,
} from 'antd';
import type { ReactNode } from 'react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import './MainLayout.css';
import {
  getUnreadNotificationCount,
  getNotificationHref,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  NOTIFICATIONS_QUERY_KEY,
  NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY,
} from '../api/notifications';
import { usePolling } from '../hooks/usePolling';
import { clearAuthState, getAuthUser, isAuthenticated } from '../stores/auth';
import { formatNotificationRelativeTime, getNotificationLevelIcon, getNotificationLevelLabel } from '../utils/notifications';
import { NAVIGATION_ITEMS, ROUTES, getSelectedNavigationKey } from '../utils/routes';

const { Content, Footer, Header, Sider } = Layout;

const navigationIcons: Record<string, ReactNode> = {
  pipeline: <ApartmentOutlined />,
  monitor: <DashboardOutlined />,
  projects: <FolderOpenOutlined />,
  tools: <ToolOutlined />,
};

function getBreadcrumbItems(pathname: string) {
  if (pathname.startsWith(ROUTES.analysis)) {
    return [
      { href: ROUTES.pipeline, title: 'Pipeline Management' },
      { title: 'Analysis Workspace' },
    ];
  }

  if (pathname.startsWith('/batches/')) {
    const batchId = decodeURIComponent(pathname.replace('/batches/', ''));

    return [
      { href: ROUTES.monitor, title: 'Task Monitor' },
      { title: batchId || 'Batch detail' },
    ];
  }

  if (pathname.startsWith(ROUTES.monitor)) {
    return [{ title: 'Task Monitor' }];
  }

  if (pathname.startsWith(ROUTES.projects)) {
    return [{ title: 'Project Management' }];
  }

  if (pathname.startsWith(ROUTES.tools)) {
    return [{ title: 'Tools' }];
  }

  if (pathname.startsWith(ROUTES.notifications)) {
    return [{ title: 'Notifications' }];
  }

  return [{ title: 'Pipeline Management' }];
}

function MainLayout() {
  const { message } = App.useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const currentUser = getAuthUser();
  const selectedKey = getSelectedNavigationKey(location.pathname);
  const breadcrumbItems = useMemo(() => getBreadcrumbItems(location.pathname), [location.pathname]);
  const isUserAuthenticated = isAuthenticated();
  const [collapsed, setCollapsed] = useState(false);
  const [isNotificationOpen, setIsNotificationOpen] = useState(false);
  const [isBellAnimating, setIsBellAnimating] = useState(false);
  const previousUnreadCount = useRef<number | null>(null);

  const unreadCountQuery = useQuery({
    enabled: isUserAuthenticated,
    queryKey: NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY,
    queryFn: getUnreadNotificationCount,
  });

  const recentNotificationsQuery = useQuery({
    enabled: isUserAuthenticated,
    queryKey: [...NOTIFICATIONS_QUERY_KEY, { pageSize: 6 }],
    queryFn: () => listNotifications({ pageSize: 6 }),
  });

  const unreadCount = unreadCountQuery.data ?? 0;
  const recentNotifications = recentNotificationsQuery.data?.results ?? [];
  const refetchRecentNotifications = recentNotificationsQuery.refetch;

  const refreshNotifications = async (refreshList: boolean) => {
    await unreadCountQuery.refetch();

    if (refreshList) {
      await recentNotificationsQuery.refetch();
    }
  };

  usePolling({
    enabled: isUserAuthenticated,
    intervalMs: 10000,
    onPoll: async () => {
      await refreshNotifications(isNotificationOpen);
    },
  });

  useEffect(() => {
    if (!isNotificationOpen) {
      return;
    }

    void refetchRecentNotifications();
  }, [isNotificationOpen, refetchRecentNotifications]);

  useEffect(() => {
    if (previousUnreadCount.current === null) {
      previousUnreadCount.current = unreadCount;
      return;
    }

    if (unreadCount > previousUnreadCount.current) {
      setIsBellAnimating(true);
      const timerId = window.setTimeout(() => setIsBellAnimating(false), 700);
      previousUnreadCount.current = unreadCount;

      return () => {
        window.clearTimeout(timerId);
      };
    }

    previousUnreadCount.current = unreadCount;
    return undefined;
  }, [unreadCount]);

  const markAllReadMutation = useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: async (response) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY }),
      ]);

      message.success(
        response.marked_read > 0
          ? `Marked ${response.marked_read} notification${response.marked_read === 1 ? '' : 's'} as read.`
          : 'All notifications are already read.',
      );
    },
    onError: () => {
      message.error('Unable to mark notifications as read.');
    },
  });

  const handleNotificationSelect = async (notificationId: number, href: string) => {
    const targetNotification = recentNotifications.find((notification) => notification.id === notificationId);

    try {
      if (targetNotification && !targetNotification.is_read) {
        await markNotificationRead(notificationId);
        await Promise.all([
          queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY }),
          queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_UNREAD_COUNT_QUERY_KEY }),
        ]);
      }
    } catch {
      message.error('Unable to refresh notification status before opening.');
    }

    setIsNotificationOpen(false);
    navigate(href);
  };

  const handleLogout = () => {
    clearAuthState();
    navigate(ROUTES.login, { replace: true });
  };

  const notificationPanel = (
    <div className="main-layout__notifications-panel">
      <div className="main-layout__notifications-panel-header">
        <div>
          <Typography.Title className="main-layout__notifications-title" level={5}>
            Recent notifications
          </Typography.Title>
          <Typography.Paragraph className="main-layout__notifications-copy">
            Open actions appear only when the API returns related resource fields.
          </Typography.Paragraph>
        </div>

        <Button
          disabled={unreadCount === 0}
          loading={markAllReadMutation.isPending}
          onClick={() => markAllReadMutation.mutate()}
          size="small"
          type="link"
        >
          Mark All as Read
        </Button>
      </div>

      {recentNotificationsQuery.isLoading ? (
        <div className="main-layout__notifications-loading">
          <Skeleton active paragraph={{ rows: 3 }} title={false} />
        </div>
      ) : recentNotifications.length === 0 ? (
        <Empty description="No notifications yet." image={Empty.PRESENTED_IMAGE_SIMPLE} />
      ) : (
        <div className="main-layout__notifications-list">
          {recentNotifications.map((notification) => {
            const href = getNotificationHref(notification);
            const content = (
              <>
                <span
                  aria-label={getNotificationLevelLabel(notification.level)}
                  className={`main-layout__notification-icon main-layout__notification-icon--${notification.level}`}
                >
                  {getNotificationLevelIcon(notification.level)}
                </span>

                <span className="main-layout__notification-body">
                  <span className="main-layout__notification-row">
                    <span className="main-layout__notification-title">{notification.title}</span>
                    <span className="main-layout__notification-time">
                      {formatNotificationRelativeTime(notification.created_at)}
                    </span>
                  </span>

                  <span className="main-layout__notification-message">{notification.message}</span>
                </span>
              </>
            );

            return href ? (
              <button
                className={`main-layout__notification-item main-layout__notification-item--clickable ${
                  notification.is_read ? '' : 'main-layout__notification-item--unread'
                }`}
                key={notification.id}
                onClick={() => void handleNotificationSelect(notification.id, href)}
                type="button"
              >
                {content}
              </button>
            ) : (
              <div
                className={`main-layout__notification-item ${
                  notification.is_read ? '' : 'main-layout__notification-item--unread'
                }`}
                key={notification.id}
              >
                {content}
              </div>
            );
          })}
        </div>
      )}

      <div className="main-layout__notifications-footer">
        <Button
          block
          onClick={() => {
            setIsNotificationOpen(false);
            navigate(ROUTES.notifications);
          }}
        >
          View All
        </Button>
      </div>
    </div>
  );

  const selectedMenuKeys = selectedKey ? [selectedKey] : [];
  const userRoleLabel = currentUser?.is_superuser ? 'Administrator' : 'Authenticated user';

  return (
    <Layout className="main-layout">
      <Sider
        breakpoint="lg"
        className="main-layout__sider"
        collapsed={collapsed}
        collapsible
        collapsedWidth={calcCollapsedWidth()}
        onCollapse={setCollapsed}
        theme="dark"
        trigger={null}
        width={calcExpandedWidth()}
      >
        <div className="main-layout__sider-copy">
          <Typography.Text className="main-layout__sider-kicker">Workspace</Typography.Text>
          <Typography.Title className="main-layout__sider-title" level={5}>
            Navigation
          </Typography.Title>
        </div>
        <Menu
          className="main-layout__menu"
          mode="inline"
          selectedKeys={selectedMenuKeys}
          theme="dark"
          items={NAVIGATION_ITEMS.map((item) => ({
            key: item.key,
            icon: navigationIcons[item.key],
            label: <NavLink to={item.path}>{item.label}</NavLink>,
          }))}
        />
      </Sider>
      <Layout className="main-layout__shell">
        <Header className="main-layout__header">
          <div className="main-layout__header-group">
            <Button
              aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}
              className="main-layout__toggle"
              icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              onClick={() => setCollapsed((currentValue) => !currentValue)}
              type="text"
            />

            <div className="main-layout__brand" role="presentation">
              <div className="main-layout__brand-mark">
                <span className="main-layout__brand-glyph">B</span>
              </div>

              <div className="main-layout__brand-copy">
                <Typography.Text className="main-layout__brand-kicker">Open Source</Typography.Text>
                <Typography.Title className="main-layout__brand-title" level={4}>
                  BioPipe
                </Typography.Title>
              </div>
            </div>
          </div>

          <div className="main-layout__header-actions">
            <Popover
              classNames={{ root: 'main-layout__notifications-popover' }}
              content={notificationPanel}
              onOpenChange={setIsNotificationOpen}
              open={isNotificationOpen}
              placement="bottomRight"
              trigger="click"
            >
              <Badge count={unreadCount} overflowCount={99} size="small">
                <Button
                  aria-label="Open notifications"
                  className={`main-layout__notification-trigger ${
                    isBellAnimating ? 'main-layout__notification-trigger--animate' : ''
                  }`}
                  icon={<BellOutlined />}
                  type="text"
                />
              </Badge>
            </Popover>

            <div className="main-layout__user-chip">
              <Avatar className="main-layout__user-avatar">{(currentUser?.email ?? 'B').slice(0, 1).toUpperCase()}</Avatar>

              <div className="main-layout__user-copy">
                <Typography.Text className="main-layout__user-name">
                  {currentUser?.email ?? 'BioPipe operator'}
                </Typography.Text>
                <Typography.Text className="main-layout__user-role">{userRoleLabel}</Typography.Text>
              </div>
            </div>

            <Button icon={<LogoutOutlined />} onClick={handleLogout}>
              Logout
            </Button>
          </div>
        </Header>

        <Content className="main-layout__content">
          <div className="main-layout__page-shell">
            <Breadcrumb
              className="main-layout__breadcrumb"
              items={breadcrumbItems.map((item) => ({
                title: item.href ? <NavLink to={item.href}>{item.title}</NavLink> : item.title,
              }))}
            />

            <div className="main-layout__page-content">
              <Outlet />
            </div>
          </div>
        </Content>

        <Footer className="main-layout__footer">
          BioPipe © 2026 — Open Source Bioinformatics Pipeline Management
        </Footer>
      </Layout>
    </Layout>
  );
}

function calcExpandedWidth() {
  return 280;
}

function calcCollapsedWidth() {
  return 88;
}

export default MainLayout;

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, Input, Select, Space, Switch, Table, Tag, Typography, message, type TableColumnsType } from 'antd';
import { useMemo, useState } from 'react';
import { USERS_QUERY_KEY, createUsersQueryKey, listUsers, toggleUserActive, type UserAdminRecord } from '../../api/users';
import { formatDateTime, formatDisplayValue, getErrorMessage } from './shared';

type UsersTabProps = {
  currentUserId?: number;
};

function UsersTab({ currentUserId }: UsersTabProps) {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [searchValue, setSearchValue] = useState('');
  const [submittedSearch, setSubmittedSearch] = useState('');
  const [activeFilter, setActiveFilter] = useState<'all' | 'active' | 'inactive'>('all');
  const [pendingUserId, setPendingUserId] = useState<number | null>(null);

  const usersQuery = useQuery({
    queryKey: createUsersQueryKey({
      isActive:
        activeFilter === 'all' ? undefined : activeFilter === 'active',
      page,
      pageSize,
      search: submittedSearch,
    }),
    queryFn: () =>
      listUsers({
        isActive:
          activeFilter === 'all' ? undefined : activeFilter === 'active',
        page,
        pageSize,
        search: submittedSearch,
      }),
  });

  const toggleMutation = useMutation({
    mutationFn: async (user: UserAdminRecord) => {
      setPendingUserId(user.id);
      return toggleUserActive(user.id);
    },
    onSuccess: async (response) => {
      message.success(`${response.email} is now ${response.is_active ? 'active' : 'inactive'}.`);
      await queryClient.invalidateQueries({ queryKey: USERS_QUERY_KEY });
    },
    onError: (error) => {
      message.error(getErrorMessage(error, 'Unable to update the selected account.'));
    },
    onSettled: () => {
      setPendingUserId(null);
    },
  });

  const activeCount = useMemo(
    () => (usersQuery.data?.results ?? []).filter((user) => user.is_active).length,
    [usersQuery.data?.results],
  );

  const columns: TableColumnsType<UserAdminRecord> = [
    {
      title: 'Email',
      dataIndex: 'email',
      key: 'email',
    },
    {
      title: 'Name',
      key: 'name',
      render: (_value, user) => formatDisplayValue(`${user.first_name} ${user.last_name}`.trim()),
    },
    {
      title: 'Status',
      dataIndex: 'is_active',
      key: 'is_active',
      render: (isActive: boolean) => (
        <Tag color={isActive ? 'green' : 'default'}>{isActive ? 'Active' : 'Inactive'}</Tag>
      ),
    },
    {
      title: 'Superuser',
      dataIndex: 'is_superuser',
      key: 'is_superuser',
      render: (isSuperuser: boolean) => (
        <Tag color={isSuperuser ? 'blue' : 'default'}>{isSuperuser ? 'Yes' : 'No'}</Tag>
      ),
    },
    {
      title: 'Last login',
      dataIndex: 'last_login',
      key: 'last_login',
      render: (value: string | null) => formatDateTime(value),
    },
    {
      title: 'Joined',
      dataIndex: 'date_joined',
      key: 'date_joined',
      render: (value: string) => formatDateTime(value),
    },
    {
      title: 'Toggle active',
      key: 'toggle-active',
      render: (_value, user) => (
        <Switch
          aria-label={`Toggle active status for ${user.email}`}
          checked={user.is_active}
          checkedChildren="Active"
          disabled={user.id === currentUserId}
          loading={toggleMutation.isPending && pendingUserId === user.id}
          onChange={() => toggleMutation.mutate(user)}
          unCheckedChildren="Inactive"
        />
      ),
    },
  ];

  return (
    <div className="tools-page__tab-shell">
      <div className="tools-page__tab-header">
        <div>
          <Typography.Title className="tools-page__tab-title" level={4}>
            Users
          </Typography.Title>
          <Typography.Paragraph className="tools-page__tab-copy">
            Review account access and quickly enable or disable users without leaving the tools workspace.
          </Typography.Paragraph>
        </div>

        <Space size="large" wrap>
          <div className="tools-page__stat-pill">
            <Typography.Text type="secondary">Visible users</Typography.Text>
            <Typography.Title level={5}>{usersQuery.data?.count ?? 0}</Typography.Title>
          </div>
          <div className="tools-page__stat-pill">
            <Typography.Text type="secondary">Active on page</Typography.Text>
            <Typography.Title level={5}>{activeCount}</Typography.Title>
          </div>
        </Space>
      </div>

      {usersQuery.isError ? (
        <Alert
          title={getErrorMessage(usersQuery.error, 'Unable to load the user list.')}
          type="error"
        />
      ) : null}

      <div className="tools-page__toolbar">
        <Input.Search
          allowClear
          className="tools-page__toolbar-search"
          onChange={(event) => setSearchValue(event.target.value)}
          onSearch={(value) => {
            setPage(1);
            setSubmittedSearch(value.trim());
          }}
          placeholder="Search users by email"
          value={searchValue}
        />

        <Select
          className="tools-page__toolbar-select"
          onChange={(value: 'all' | 'active' | 'inactive') => {
            setActiveFilter(value);
            setPage(1);
          }}
          options={[
            { label: 'All users', value: 'all' },
            { label: 'Active only', value: 'active' },
            { label: 'Inactive only', value: 'inactive' },
          ]}
          value={activeFilter}
        />
      </div>

      <Table<UserAdminRecord>
        columns={columns}
        dataSource={usersQuery.data?.results ?? []}
        loading={usersQuery.isLoading}
        pagination={{
          current: page,
          onChange: (nextPage, nextPageSize) => {
            setPage(nextPage);
            setPageSize(nextPageSize);
          },
          pageSize,
          showSizeChanger: true,
          total: usersQuery.data?.count ?? 0,
        }}
        rowKey="id"
        scroll={{ x: 960 }}
      />
    </div>
  );
}

export default UsersTab;

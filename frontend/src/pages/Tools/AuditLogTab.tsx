import { useQuery } from '@tanstack/react-query';
import { Alert, Button, DatePicker, Select, Space, Table, Typography, type TableColumnsType } from 'antd';
import { useMemo, useState } from 'react';
import { createAuditLogsQueryKey, listAuditLogs, type AuditLogRecord } from '../../api/audit';
import { formatDateTime, formatDisplayValue, getErrorMessage } from './shared';

type AuditFilters = {
  action?: string;
  dateFrom?: string;
  dateTo?: string;
  user?: string;
};

function AuditLogTab() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [draftFilters, setDraftFilters] = useState<AuditFilters>({});
  const [appliedFilters, setAppliedFilters] = useState<AuditFilters>({});

  const auditQuery = useQuery({
    queryKey: createAuditLogsQueryKey({ page, pageSize, ...appliedFilters }),
    queryFn: () => listAuditLogs({ page, pageSize, ...appliedFilters }),
  });

  const actionOptions = useMemo(
    () =>
      Array.from(new Set((auditQuery.data?.results ?? []).map((entry) => entry.action)))
        .sort((left, right) => left.localeCompare(right))
        .map((action) => ({ label: action, value: action })),
    [auditQuery.data?.results],
  );

  const userOptions = useMemo(
    () =>
      Array.from(
        new Map(
          (auditQuery.data?.results ?? [])
            .filter((entry) => entry.user && entry.user_email)
            .map((entry) => [String(entry.user), { label: entry.user_email ?? '-', value: String(entry.user) }]),
        ).values(),
      ),
    [auditQuery.data?.results],
  );

  const columns: TableColumnsType<AuditLogRecord> = [
    {
      title: 'Time',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (value: string) => formatDateTime(value),
      width: 190,
    },
    {
      title: 'User',
      dataIndex: 'user_email',
      key: 'user_email',
      render: (value: string | null) => formatDisplayValue(value),
      width: 220,
    },
    {
      title: 'Action',
      dataIndex: 'action',
      key: 'action',
      width: 180,
    },
    {
      title: 'Target',
      key: 'target',
      render: (_value, record) => `${record.target_type}:${record.target_id}`,
      width: 220,
    },
    {
      title: 'Details',
      dataIndex: 'details',
      key: 'details',
      render: (details: Record<string, unknown> | null) => (
        <Typography.Text code>{details ? JSON.stringify(details) : '-'}</Typography.Text>
      ),
    },
  ];

  return (
    <div className="tools-page__tab-shell">
      <div className="tools-page__tab-header">
        <div>
          <Typography.Title className="tools-page__tab-title" level={4}>
            Audit Log
          </Typography.Title>
          <Typography.Paragraph className="tools-page__tab-copy">
            Filter operational events by date, action, or user to reconstruct what changed and when.
          </Typography.Paragraph>
        </div>
      </div>

      {auditQuery.isError ? (
        <Alert
          title={getErrorMessage(auditQuery.error, 'Unable to load the audit log.')}
          type="error"
        />
      ) : null}

      <div className="tools-page__toolbar tools-page__toolbar--wrap">
        <DatePicker.RangePicker
          onChange={(_dates, dateStrings) => {
            setDraftFilters((current) => ({
              ...current,
              dateFrom: dateStrings[0] || undefined,
              dateTo: dateStrings[1] || undefined,
            }));
          }}
        />
        <Select
          aria-label="Audit action filter"
          allowClear
          className="tools-page__toolbar-select"
          onChange={(value) => setDraftFilters((current) => ({ ...current, action: value }))}
          options={actionOptions}
          placeholder="Action type"
          value={draftFilters.action}
        />
        <Select
          aria-label="Audit user filter"
          allowClear
          className="tools-page__toolbar-select"
          onChange={(value) => setDraftFilters((current) => ({ ...current, user: value }))}
          options={userOptions}
          placeholder="User"
          value={draftFilters.user}
        />
        <Space wrap>
          <Button
            onClick={() => {
              setPage(1);
              setAppliedFilters(draftFilters);
            }}
            type="primary"
          >
            Apply filters
          </Button>
          <Button
            onClick={() => {
              setDraftFilters({});
              setAppliedFilters({});
              setPage(1);
            }}
          >
            Clear filters
          </Button>
        </Space>
      </div>

      {actionOptions.length ? (
        <Space size={[8, 8]} wrap>
          <Typography.Text type="secondary">Quick actions:</Typography.Text>
          {actionOptions.map((option) => (
            <Button
              key={option.value}
              onClick={() => {
                setPage(1);
                setDraftFilters((current) => ({ ...current, action: option.value }));
                setAppliedFilters((current) => ({ ...current, action: option.value }));
              }}
            >
              {option.label}
            </Button>
          ))}
        </Space>
      ) : null}

      <Table<AuditLogRecord>
        columns={columns}
        dataSource={auditQuery.data?.results ?? []}
        loading={auditQuery.isLoading}
        pagination={{
          current: page,
          onChange: (nextPage, nextPageSize) => {
            setPage(nextPage);
            setPageSize(nextPageSize);
          },
          pageSize,
          showSizeChanger: true,
          total: auditQuery.data?.count ?? 0,
        }}
        rowKey="id"
        scroll={{ x: 960 }}
      />
    </div>
  );
}

export default AuditLogTab;

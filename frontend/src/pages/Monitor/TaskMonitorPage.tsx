import {
  DeleteOutlined,
  PauseCircleOutlined,
  ReloadOutlined,
  RetweetOutlined,
} from '@ant-design/icons';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  App,
  Alert,
  Button,
  Card,
  Empty,
  Input,
  Progress,
  Table,
  Typography,
  type TableColumnsType,
} from 'antd';
import { AxiosError } from 'axios';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  MONITOR_BATCHES_QUERY_KEY,
  MONITOR_SETTINGS_QUERY_KEY,
  createMonitorBatchesQueryKey,
  deleteMonitorBatch,
  getMonitorSettings,
  listMonitorBatchSamples,
  listMonitorBatches,
  pauseMonitorBatch,
  rerunMonitorBatch,
  type MonitorBatch,
  type MonitorBatchColumnKey,
  type MonitorSettings,
} from '../../api/monitor';
import { usePolling } from '../../hooks/usePolling';
import BatchStatusTag from './BatchStatusTag';
import './TaskMonitorPage.css';

const PAGE_SIZE_OPTIONS = [20, 50, 100];
const FALLBACK_PAGE_SIZE = 20;

const DEFAULT_COLUMN_LABELS: Record<MonitorBatchColumnKey, string> = {
  batch_id: 'Batch ID',
  pipeline_abbreviation: 'Pipeline',
  created_by: 'Created By',
  project_id: 'Project',
  status: 'Status',
  completed_samples: 'Completed',
  failed_samples: 'Failed',
  total_samples: 'Total',
  progress_percentage: 'Progress',
  created_at: 'Created',
  started_at: 'Started',
  completed_at: 'Completed',
  run_time_seconds: 'Run Time',
};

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

function formatDisplayValue(value: number | string | null | undefined) {
  if (value === null || value === undefined || value === '') {
    return '-';
  }

  return String(value);
}

function formatDateTime(value: string | null | undefined) {
  if (!value) {
    return '-';
  }

  const parsedDate = new Date(value);
  if (Number.isNaN(parsedDate.getTime())) {
    return '-';
  }

  return new Intl.DateTimeFormat('en-US', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(parsedDate);
}

function formatRunTime(seconds: number | null | undefined) {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) {
    return '-';
  }

  const safeSeconds = Math.max(0, Math.round(seconds));
  const hours = Math.floor(safeSeconds / 3600);
  const minutes = Math.floor((safeSeconds % 3600) / 60);
  const remainingSeconds = safeSeconds % 60;

  if (hours > 0) {
    return `${hours}h ${minutes}m`;
  }

  if (minutes > 0) {
    return `${minutes}m ${remainingSeconds}s`;
  }

  return `${remainingSeconds}s`;
}

function normalizePageSize(pageSize: number | undefined) {
  if (!pageSize) {
    return FALLBACK_PAGE_SIZE;
  }

  return PAGE_SIZE_OPTIONS.includes(pageSize) ? pageSize : FALLBACK_PAGE_SIZE;
}

function buildVisibleColumnKeys(settings?: MonitorSettings) {
  const visibleColumns = settings?.visible_columns?.length
    ? settings.visible_columns
    : (Object.keys(DEFAULT_COLUMN_LABELS) as MonitorBatchColumnKey[]);
  const orderedColumns = settings?.column_order?.length ? settings.column_order : visibleColumns;

  return [
    ...orderedColumns.filter((columnKey) => visibleColumns.includes(columnKey)),
    ...visibleColumns.filter((columnKey) => !orderedColumns.includes(columnKey)),
  ];
}

function TaskMonitorPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(FALLBACK_PAGE_SIZE);
  const [hasInitializedPageSize, setHasInitializedPageSize] = useState(false);
  const [searchInput, setSearchInput] = useState('');
  const [searchKeyword, setSearchKeyword] = useState('');
  const [selectedBatchIds, setSelectedBatchIds] = useState<string[]>([]);
  const [actionError, setActionError] = useState<string | null>(null);

  const settingsQuery = useQuery({
    queryKey: MONITOR_SETTINGS_QUERY_KEY,
    queryFn: getMonitorSettings,
  });

  useEffect(() => {
    if (hasInitializedPageSize || !settingsQuery.data) {
      return;
    }

    setPageSize(normalizePageSize(settingsQuery.data.default_page_size));
    setHasInitializedPageSize(true);
  }, [hasInitializedPageSize, settingsQuery.data]);

  const batchListQuery = useQuery({
    queryKey: createMonitorBatchesQueryKey({ page, pageSize, search: searchKeyword }),
    queryFn: () => listMonitorBatches({ page, pageSize, search: searchKeyword }),
    placeholderData: keepPreviousData,
  });

  const batches = batchListQuery.data?.results ?? [];
  const totalBatches = batchListQuery.data?.count ?? 0;
  const selectedBatches = useMemo(
    () => batches.filter((batch) => selectedBatchIds.includes(batch.batch_id)),
    [batches, selectedBatchIds],
  );
  const runningBatchCount = useMemo(
    () => batches.filter((batch) => batch.status === 'running').length,
    [batches],
  );

  useEffect(() => {
    setSelectedBatchIds((currentIds) => {
      const nextIds = currentIds.filter((batchId) => batches.some((batch) => batch.batch_id === batchId));

      return nextIds.length === currentIds.length && nextIds.every((id, index) => id === currentIds[index])
        ? currentIds
        : nextIds;
    });
  }, [batches]);

  usePolling({
    enabled: runningBatchCount > 0,
    intervalMs: 5000,
    onPoll: async () => {
      await batchListQuery.refetch();
    },
  });

  const refreshBatchList = async () => {
    await queryClient.invalidateQueries({ queryKey: MONITOR_BATCHES_QUERY_KEY });
  };

  const handleActionSuccess = async (successMessage: string) => {
    setActionError(null);
    setSelectedBatchIds([]);
    message.success(successMessage);
    await refreshBatchList();
  };

  const handleActionError = (error: unknown, fallbackMessage: string) => {
    const nextError = getErrorMessage(error, fallbackMessage);
    setActionError(nextError);
    message.error(nextError);
  };

  const pauseMutation = useMutation({
    mutationFn: async (rows: MonitorBatch[]) => {
      const pausableRows = rows.filter((row) => row.status === 'pending' || row.status === 'running');

      if (pausableRows.length === 0) {
        throw new Error('Select at least one pending or running batch to pause.');
      }

      await Promise.all(pausableRows.map((row) => pauseMonitorBatch(row.batch_id)));
      return pausableRows.length;
    },
    onSuccess: async (count) => {
      await handleActionSuccess(`Paused ${count} batch${count === 1 ? '' : 'es'}.`);
    },
    onError: (error) => {
      handleActionError(error, 'Unable to pause the selected batches.');
    },
  });

  const rerunMutation = useMutation({
    mutationFn: async (rows: MonitorBatch[]) => {
      if (rows.length === 0) {
        throw new Error('Select at least one batch to rerun.');
      }

      await Promise.all(
        rows.map(async (row) => {
          const samples = await listMonitorBatchSamples(row.batch_id);
          const sampleIds = samples.map((sample) => sample.sample_id).filter(Boolean);

          if (sampleIds.length === 0) {
            throw new Error(`Batch ${row.batch_id} has no samples to rerun.`);
          }

          await rerunMonitorBatch(row.batch_id, { sample_ids: sampleIds });
        }),
      );

      return rows.length;
    },
    onSuccess: async (count) => {
      await handleActionSuccess(`Queued rerun for ${count} batch${count === 1 ? '' : 'es'}.`);
    },
    onError: (error) => {
      handleActionError(error, 'Unable to rerun the selected batches.');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (rows: MonitorBatch[]) => {
      if (rows.length === 0) {
        throw new Error('Select at least one batch to delete.');
      }

      await Promise.all(rows.map((row) => deleteMonitorBatch(row.batch_id)));
      return rows.length;
    },
    onSuccess: async (count) => {
      await handleActionSuccess(`Deleted ${count} batch${count === 1 ? '' : 'es'}.`);
    },
    onError: (error) => {
      handleActionError(error, 'Unable to delete the selected batches.');
    },
  });

  const isActionPending = pauseMutation.isPending || rerunMutation.isPending || deleteMutation.isPending;
  const canPauseSelection = selectedBatches.some(
    (batch) => batch.status === 'pending' || batch.status === 'running',
  );

  const columnLabels = {
    ...DEFAULT_COLUMN_LABELS,
    ...(settingsQuery.data?.column_labels ?? {}),
  };
  const visibleColumnKeys = buildVisibleColumnKeys(settingsQuery.data);
  const columnsByKey: Record<MonitorBatchColumnKey, TableColumnsType<MonitorBatch>[number]> = {
    batch_id: {
      title: columnLabels.batch_id,
      dataIndex: 'batch_id',
      key: 'batch_id',
      fixed: 'left',
      width: 180,
      render: (value: string, record) =>
        value ? (
          <Link className="task-monitor-page__batch-link" to={`/batches/${encodeURIComponent(record.batch_id)}`}>
            {value}
          </Link>
        ) : (
          '-'
        ),
    },
    pipeline_abbreviation: {
      title: columnLabels.pipeline_abbreviation,
      dataIndex: 'pipeline_abbreviation',
      key: 'pipeline_abbreviation',
      fixed: 'left',
      width: 160,
      render: (value: string) => formatDisplayValue(value),
    },
    created_by: {
      title: columnLabels.created_by,
      dataIndex: 'created_by',
      key: 'created_by',
      width: 220,
      render: (value: string) => formatDisplayValue(value),
    },
    project_id: {
      title: columnLabels.project_id,
      dataIndex: 'project_id',
      key: 'project_id',
      width: 120,
      render: (value: number | null) => formatDisplayValue(value),
    },
    status: {
      title: columnLabels.status,
      dataIndex: 'status',
      key: 'status',
      width: 140,
      render: (value: string) => (value ? <BatchStatusTag status={value} /> : '-'),
    },
    completed_samples: {
      title: columnLabels.completed_samples,
      dataIndex: 'completed_samples',
      key: 'completed_samples',
      width: 120,
      render: (value: number) => formatDisplayValue(value),
    },
    failed_samples: {
      title: columnLabels.failed_samples,
      dataIndex: 'failed_samples',
      key: 'failed_samples',
      width: 120,
      render: (value: number) => formatDisplayValue(value),
    },
    total_samples: {
      title: columnLabels.total_samples,
      dataIndex: 'total_samples',
      key: 'total_samples',
      width: 120,
      render: (value: number) => formatDisplayValue(value),
    },
    progress_percentage: {
      title: columnLabels.progress_percentage,
      dataIndex: 'progress_percentage',
      key: 'progress_percentage',
      width: 220,
      render: (value: number, record) => {
        if (value === null || value === undefined || Number.isNaN(value)) {
          return '-';
        }

        const roundedPercent = Math.max(0, Math.min(100, Math.round(value)));
        const progressStatus =
          record.status === 'failed'
            ? 'exception'
            : record.status === 'completed'
              ? 'success'
              : record.status === 'running'
                ? 'active'
                : 'normal';

        return (
          <div className="task-monitor-page__progress-cell">
            <Progress percent={roundedPercent} showInfo={false} size="small" status={progressStatus} />
            <Typography.Text type="secondary">{roundedPercent}%</Typography.Text>
          </div>
        );
      },
    },
    created_at: {
      title: columnLabels.created_at,
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (value: string) => formatDateTime(value),
    },
    started_at: {
      title: columnLabels.started_at,
      dataIndex: 'started_at',
      key: 'started_at',
      width: 180,
      render: (value: string | null) => formatDateTime(value),
    },
    completed_at: {
      title: columnLabels.completed_at,
      dataIndex: 'completed_at',
      key: 'completed_at',
      width: 180,
      render: (value: string | null) => formatDateTime(value),
    },
    run_time_seconds: {
      title: columnLabels.run_time_seconds,
      dataIndex: 'run_time_seconds',
      key: 'run_time_seconds',
      width: 140,
      render: (value: number) => formatRunTime(value),
    },
  };

  const columns = visibleColumnKeys.map((columnKey) => columnsByKey[columnKey]).filter(Boolean);

  const metaBadges = [
    {
      label: 'Visible Rows',
      value: batches.length,
    },
    {
      label: 'Running Now',
      value: runningBatchCount,
    },
    {
      label: 'Selected',
      value: selectedBatchIds.length,
    },
  ];

  const handleSearch = (nextValue: string) => {
    setActionError(null);
    setSelectedBatchIds([]);
    setPage(1);
    setSearchInput(nextValue);
    setSearchKeyword(nextValue.trim());
  };

  return (
    <div className="task-monitor-page">
      <section className="task-monitor-page__hero">
        <div className="task-monitor-page__hero-copy">
          <Typography.Title level={2} className="task-monitor-page__hero-title">
            Task Monitor
          </Typography.Title>
          <Typography.Paragraph className="task-monitor-page__hero-subtitle">
            Watch live batch execution, keep the queue under control, and jump into any batch the
            moment it needs attention.
          </Typography.Paragraph>
        </div>

        <div className="task-monitor-page__hero-stats">
          <div className="task-monitor-page__meta-badges">
            {metaBadges.map((badge) => (
              <div className="task-monitor-page__meta-badge" key={badge.label}>
                <Typography.Text strong className="task-monitor-page__meta-badge-value">
                  {badge.value}
                </Typography.Text>
                <Typography.Paragraph className="task-monitor-page__meta-badge-copy">
                  {badge.label}
                </Typography.Paragraph>
              </div>
            ))}
          </div>
          <Typography.Paragraph className="task-monitor-page__hero-subtitle">
            Showing {totalBatches} batch{totalBatches === 1 ? '' : 'es'} across the current result
            set.
          </Typography.Paragraph>
        </div>
      </section>

      {settingsQuery.isError ? (
        <Alert
          action={
            <Button icon={<ReloadOutlined />} onClick={() => void settingsQuery.refetch()} size="small">
              Retry
            </Button>
          }
          description={getErrorMessage(settingsQuery.error, 'Unable to load monitor settings.')}
          title="Monitor settings unavailable"
          showIcon
          type="error"
        />
      ) : null}

      {batchListQuery.isError ? (
        <Alert
          action={
            <Button icon={<ReloadOutlined />} onClick={() => void batchListQuery.refetch()} size="small">
              Retry
            </Button>
          }
          description={getErrorMessage(batchListQuery.error, 'Unable to load monitor batches.')}
          title="Batch list unavailable"
          showIcon
          type="error"
        />
      ) : null}

      {actionError ? <Alert title={actionError} showIcon type="error" /> : null}

      <Card className="task-monitor-page__table-card">
        <div className="task-monitor-page__toolbar">
          <Input.Search
            allowClear
            className="task-monitor-page__search"
            enterButton="Search"
            onChange={(event) => {
              const nextValue = event.target.value;
              setSearchInput(nextValue);

              if (!nextValue) {
                handleSearch('');
              }
            }}
            onSearch={handleSearch}
            placeholder="Search by batch code, pipeline, or status"
            value={searchInput}
          />

          <div className="task-monitor-page__toolbar-actions">
            <Button
              disabled={!canPauseSelection || isActionPending}
              icon={<PauseCircleOutlined />}
              loading={pauseMutation.isPending}
              onClick={() => pauseMutation.mutate(selectedBatches)}
            >
              Pause
            </Button>
            <Button
              disabled={selectedBatches.length === 0 || isActionPending}
              icon={<RetweetOutlined />}
              loading={rerunMutation.isPending}
              onClick={() => rerunMutation.mutate(selectedBatches)}
            >
              Rerun
            </Button>
            <Button
              danger
              disabled={selectedBatches.length === 0 || isActionPending}
              icon={<DeleteOutlined />}
              loading={deleteMutation.isPending}
              onClick={() => deleteMutation.mutate(selectedBatches)}
            >
              Delete
            </Button>
          </div>
        </div>

        <div className="task-monitor-page__selection-summary">
          <Typography.Paragraph className="task-monitor-page__selection-copy">
            {selectedBatchIds.length > 0
              ? `${selectedBatchIds.length} batch${selectedBatchIds.length === 1 ? '' : 'es'} selected.`
              : 'Select one or more batches to enable actions.'}
          </Typography.Paragraph>
          <Button disabled={selectedBatchIds.length === 0 || isActionPending} onClick={() => setSelectedBatchIds([])}>
            Clear selection
          </Button>
        </div>

        <Table<MonitorBatch>
          className="task-monitor-page__table"
          columns={columns}
          dataSource={batches}
          loading={batchListQuery.isLoading || settingsQuery.isLoading}
          locale={{
            emptyText: batchListQuery.isLoading ? 'Loading batches…' : <Empty description="No batches found." />,
          }}
          pagination={{
            current: page,
            onChange: (nextPage, nextPageSize) => {
              setActionError(null);
              setSelectedBatchIds([]);
              setPage(nextPage);
              setPageSize(normalizePageSize(nextPageSize));
            },
            pageSize,
            pageSizeOptions: PAGE_SIZE_OPTIONS,
            showSizeChanger: true,
            showTotal: (total, range) => `${range[0]}-${range[1]} of ${total} batches`,
            total: totalBatches,
          }}
          rowKey="batch_id"
          rowSelection={{
            fixed: true,
            onChange: (selectedRowKeys) => setSelectedBatchIds(selectedRowKeys.map(String)),
            selectedRowKeys: selectedBatchIds,
          }}
          scroll={{ x: 1200 }}
        />
      </Card>
    </div>
  );
}

export default TaskMonitorPage;

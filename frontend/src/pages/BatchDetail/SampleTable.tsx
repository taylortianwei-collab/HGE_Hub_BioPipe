import { DeleteOutlined, RedoOutlined } from '@ant-design/icons';
import { Button, Table, Tag, Typography, type TableColumnsType, type TableProps } from 'antd';
import type { BatchSample } from '../../api/batch';
import './BatchDetailPage.css';

type SampleTableProps = {
  samples: BatchSample[];
  selectedSampleIds: string[];
  actionPending?: boolean;
  onSelectionChange: (sampleIds: string[]) => void;
  onDeleteSelected: () => void;
  onRerunSelected: () => void;
};

type StatusTagProps = {
  status: string;
};

function normalizeStatus(status: string) {
  const normalizedStatus = status.trim().toLowerCase();

  if (!normalizedStatus) {
    return 'unknown';
  }

  return normalizedStatus;
}

function toStatusLabel(status: string) {
  const normalizedStatus = normalizeStatus(status);

  if (normalizedStatus === 'unknown') {
    return 'Unknown';
  }

  return normalizedStatus
    .split(/[_\s-]+/)
    .map((segment) => (segment ? `${segment[0].toUpperCase()}${segment.slice(1)}` : segment))
    .join(' ');
}

function PathLink({ href, label }: { href: string; label: string }) {
  return (
    <Typography.Link className="sample-table__link" href={href} rel="noreferrer" target="_blank">
      {label}
    </Typography.Link>
  );
}

export function BatchStatusTag({ status }: StatusTagProps) {
  const normalizedStatus = normalizeStatus(status);

  return (
    <Tag className={`sample-table__status-tag sample-table__status-tag--${normalizedStatus}`}>
      {toStatusLabel(status)}
    </Tag>
  );
}

function formatDateTime(value: string | null) {
  if (!value) {
    return '—';
  }

  return new Intl.DateTimeFormat('en', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));
}

function TimestampCell({ value, caption }: { value: string | null; caption: string }) {
  return (
    <div className="sample-table__cell">
      <Typography.Text>{formatDateTime(value)}</Typography.Text>
      {value ? <Typography.Text className="sample-table__cell-copy">{caption}</Typography.Text> : null}
    </div>
  );
}

function SampleTable({
  samples,
  selectedSampleIds,
  actionPending = false,
  onSelectionChange,
  onDeleteSelected,
  onRerunSelected,
}: SampleTableProps) {
  const selectedCount = selectedSampleIds.length;

  const columns: TableColumnsType<BatchSample> = [
    {
      title: 'Sample ID',
      dataIndex: 'sample_id',
      key: 'sample_id',
      fixed: 'left',
      width: 180,
      render: (value: string) => <Typography.Text strong>{value}</Typography.Text>,
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      width: 140,
      render: (value: string) => <BatchStatusTag status={value} />,
    },
    {
      title: 'Log',
      dataIndex: 'log_path',
      key: 'log_path',
      width: 140,
      render: (value: string) => (value ? <PathLink href={value} label="Open log" /> : '—'),
    },
    {
      title: 'Result',
      dataIndex: 'result_dir',
      key: 'result_dir',
      width: 150,
      render: (value: string) => (value ? <PathLink href={value} label="Open result" /> : '—'),
    },
    {
      title: 'Report',
      dataIndex: 'report_path',
      key: 'report_path',
      width: 150,
      render: (value: string) => (value ? <PathLink href={value} label="Open report" /> : '—'),
    },
    {
      title: 'Started',
      dataIndex: 'started_at',
      key: 'started_at',
      width: 220,
      render: (value: string | null) => <TimestampCell caption="Execution start" value={value} />,
    },
    {
      title: 'Completed',
      dataIndex: 'completed_at',
      key: 'completed_at',
      width: 220,
      render: (value: string | null) => <TimestampCell caption="Execution end" value={value} />,
    },
  ];

  const rowSelection: TableProps<BatchSample>['rowSelection'] = {
    columnTitle: 'Select',
    selectedRowKeys: selectedSampleIds,
    onChange: (keys) => onSelectionChange(keys.map((key) => String(key))),
  };

  return (
    <div className="sample-table">
      <div className="sample-table__toolbar">
        <Typography.Paragraph className="sample-table__selection-copy">
          {selectedCount === 0
            ? 'Select one or more samples to enable batch actions.'
            : `${selectedCount} sample${selectedCount === 1 ? '' : 's'} selected.`}
        </Typography.Paragraph>

        <div className="sample-table__actions">
          <Button
            className="sample-table__button"
            danger
            disabled={selectedCount === 0 || actionPending}
            icon={<DeleteOutlined />}
            onClick={onDeleteSelected}
          >
            Delete selected samples
          </Button>
          <Button
            className="sample-table__button"
            disabled={selectedCount === 0 || actionPending}
            icon={<RedoOutlined />}
            loading={actionPending}
            onClick={onRerunSelected}
            type="primary"
          >
            Rerun selected samples
          </Button>
        </div>
      </div>

      <Table
        className="sample-table__table"
        columns={columns}
        dataSource={samples}
        locale={{ emptyText: 'No samples found for this batch.' }}
        pagination={{ pageSize: 10, showSizeChanger: true, pageSizeOptions: [10, 20, 50] }}
        rowKey="sample_id"
        rowSelection={rowSelection}
        scroll={{ x: 1200 }}
      />
    </div>
  );
}

export default SampleTable;

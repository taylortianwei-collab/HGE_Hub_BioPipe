import { Tag } from 'antd';
import type { MonitorBatchStatus } from '../../api/monitor';

type BatchStatusTagProps = {
  status: MonitorBatchStatus;
};

const STATUS_COLOR_MAP: Record<string, string> = {
  pending: 'default',
  running: 'blue',
  completed: 'green',
  failed: 'red',
  canceled: 'orange',
  paused: 'gold',
};

const STATUS_PALETTE_MAP: Record<string, string> = {
  pending: 'gray',
  running: 'blue',
  completed: 'green',
  failed: 'red',
  canceled: 'orange',
  paused: 'yellow',
};

function toStatusLabel(status: string) {
  if (!status) {
    return 'Unknown';
  }

  return status
    .split('_')
    .map((segment) => (segment ? `${segment[0].toUpperCase()}${segment.slice(1)}` : segment))
    .join(' ');
}

function BatchStatusTag({ status }: BatchStatusTagProps) {
  const normalizedStatus = String(status ?? '').trim().toLowerCase();
  const color = STATUS_COLOR_MAP[normalizedStatus] ?? 'default';
  const palette = STATUS_PALETTE_MAP[normalizedStatus] ?? 'gray';

  return (
    <Tag
      color={color}
      data-palette={palette}
      data-status={normalizedStatus || 'unknown'}
      data-testid={`batch-status-tag-${normalizedStatus || 'unknown'}`}
    >
      {toStatusLabel(normalizedStatus)}
    </Tag>
  );
}

export default BatchStatusTag;

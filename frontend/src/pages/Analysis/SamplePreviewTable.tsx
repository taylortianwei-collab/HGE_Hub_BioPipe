import { DeleteOutlined } from '@ant-design/icons';
import { Button, Input, Table, Typography, type TableColumnsType } from 'antd';
import type { AnalysisSamplePreviewRow } from '../../types/analysis';

type SamplePreviewTableProps = {
  rows: AnalysisSamplePreviewRow[];
  onChange: (rows: AnalysisSamplePreviewRow[]) => void;
};

type SamplePreviewTableRow = AnalysisSamplePreviewRow & {
  __key: string;
};

function getColumnOrder(rows: AnalysisSamplePreviewRow[]) {
  const keys = new Set<string>();

  rows.forEach((row) => {
    Object.keys(row).forEach((key) => {
      if (key !== 'sample_id') {
        keys.add(key);
      }
    });
  });

  return ['sample_id', ...Array.from(keys)];
}

function toColumnTitle(key: string) {
  return key
    .split('_')
    .map((part) => (part ? `${part[0].toUpperCase()}${part.slice(1)}` : part))
    .join(' ');
}

function SamplePreviewTable({ rows, onChange }: SamplePreviewTableProps) {
  const orderedColumns = getColumnOrder(rows);

  const updateCell = (rowIndex: number, key: string, value: string) => {
    onChange(
      rows.map((row, index) =>
        index === rowIndex
          ? {
              ...row,
              [key]: value,
            }
          : row,
      ),
    );
  };

  const deleteRow = (rowIndex: number) => {
    onChange(rows.filter((_, index) => index !== rowIndex));
  };

  const columns: TableColumnsType<SamplePreviewTableRow> = [
    {
      title: 'Action',
      key: 'action',
      width: 88,
      fixed: 'left',
      render: (_value, _row, index) => (
        <Button
          aria-label={`Delete sample ${rows[index]?.sample_id ?? index + 1}`}
          danger
          icon={<DeleteOutlined />}
          onClick={() => deleteRow(index)}
          type="text"
        />
      ),
    },
    ...orderedColumns.map<TableColumnsType<SamplePreviewTableRow>[number]>((key) => ({
      title: key === 'sample_id' ? 'Sample ID' : toColumnTitle(key),
      dataIndex: key,
      key,
      render: (value: string, _row, index) => {
        if (key === 'sample_id') {
          return <Typography.Text strong>{value}</Typography.Text>;
        }

        return (
          <Input
            aria-label={`${key} ${rows[index]?.sample_id ?? index + 1}`}
            onChange={(event) => updateCell(index, key, event.target.value)}
            value={String(value ?? '')}
          />
        );
      },
    })),
  ];

  return (
    <Table
      columns={columns}
      dataSource={rows.map((row, index) => ({ ...row, __key: `${row.sample_id}-${index}` }))}
      locale={{ emptyText: 'No samples available.' }}
      pagination={false}
      rowKey="__key"
      scroll={{ x: true }}
      size="small"
    />
  );
}

export default SamplePreviewTable;

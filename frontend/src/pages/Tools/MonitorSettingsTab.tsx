import { ArrowDownOutlined, ArrowUpOutlined, SaveOutlined } from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, Button, Checkbox, Input, Select, Space, Table, Typography, message, type TableColumnsType } from 'antd';
import { useEffect, useMemo, useState } from 'react';
import {
  MONITOR_SETTINGS_QUERY_KEY,
  getMonitorSettings,
  updateMonitorSettings,
  type MonitorBatchColumnKey,
  type MonitorSettings,
} from '../../api/monitor';
import {
  DEFAULT_MONITOR_COLUMN_LABELS,
  MONITOR_COLUMN_OPTIONS,
  MONITOR_PAGE_SIZE_OPTIONS,
  formatDisplayValue,
  getErrorMessage,
} from './shared';

const PREVIEW_ROW: Partial<Record<MonitorBatchColumnKey, string | number>> = {
  batch_id: 'BT-24019',
  pipeline_abbreviation: 'RNA',
  created_by: 'owner@example.com',
  status: 'running',
  completed_samples: 14,
  total_samples: 20,
  progress_percentage: 70,
  created_at: 'Mar 19, 2026',
};

function buildDraftSettings(settings: MonitorSettings): MonitorSettings {
  const columnOrder = settings.column_order?.length
    ? settings.column_order
    : MONITOR_COLUMN_OPTIONS.map((option) => option.key);

  const visibleColumns = settings.visible_columns?.length
    ? settings.visible_columns
    : MONITOR_COLUMN_OPTIONS.map((option) => option.key);

  return {
    column_labels: {
      ...DEFAULT_MONITOR_COLUMN_LABELS,
      ...(settings.column_labels ?? {}),
    },
    column_order: [
      ...columnOrder,
      ...MONITOR_COLUMN_OPTIONS.map((option) => option.key).filter((key) => !columnOrder.includes(key)),
    ],
    default_page_size: settings.default_page_size,
    visible_columns: visibleColumns,
  };
}

function MonitorSettingsTab() {
  const queryClient = useQueryClient();
  const settingsQuery = useQuery({
    queryKey: MONITOR_SETTINGS_QUERY_KEY,
    queryFn: getMonitorSettings,
  });
  const [draftSettings, setDraftSettings] = useState<MonitorSettings | null>(null);

  useEffect(() => {
    if (settingsQuery.data) {
      setDraftSettings(buildDraftSettings(settingsQuery.data));
    }
  }, [settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: (payload: MonitorSettings) => updateMonitorSettings(payload),
    onSuccess: (response) => {
      queryClient.setQueryData(MONITOR_SETTINGS_QUERY_KEY, response);
      setDraftSettings(buildDraftSettings(response));
      message.success('Task monitor settings saved.');
    },
    onError: (error) => {
      message.error(getErrorMessage(error, 'Unable to save the monitor settings.'));
    },
  });

  const previewColumns = useMemo<TableColumnsType<Record<string, string | number>>>(
    () =>
      (draftSettings?.column_order ?? [])
        .filter((columnKey) => draftSettings?.visible_columns.includes(columnKey))
        .map((columnKey) => ({
          title: draftSettings?.column_labels[columnKey] || DEFAULT_MONITOR_COLUMN_LABELS[columnKey],
          dataIndex: columnKey,
          key: columnKey,
          render: (value: string | number | undefined) => formatDisplayValue(value),
        })),
    [draftSettings],
  );

  const moveColumn = (columnKey: MonitorBatchColumnKey, direction: -1 | 1) => {
    setDraftSettings((current) => {
      if (!current) {
        return current;
      }

      const currentIndex = current.column_order.indexOf(columnKey);
      const nextIndex = currentIndex + direction;

      if (currentIndex < 0 || nextIndex < 0 || nextIndex >= current.column_order.length) {
        return current;
      }

      const nextOrder = [...current.column_order];
      [nextOrder[currentIndex], nextOrder[nextIndex]] = [nextOrder[nextIndex], nextOrder[currentIndex]];

      return {
        ...current,
        column_order: nextOrder,
      };
    });
  };

  return (
    <div className="tools-page__tab-shell">
      <div className="tools-page__tab-header">
        <div>
          <Typography.Title className="tools-page__tab-title" level={4}>
            Monitor Settings
          </Typography.Title>
          <Typography.Paragraph className="tools-page__tab-copy">
            Decide which task monitor columns are visible, rename headers, reorder them, and choose the default page size.
          </Typography.Paragraph>
        </div>

        <Button
          disabled={!draftSettings}
          icon={<SaveOutlined />}
          loading={saveMutation.isPending}
          onClick={() => {
            if (draftSettings) {
              saveMutation.mutate(draftSettings);
            }
          }}
          type="primary"
        >
          Save settings
        </Button>
      </div>

      {settingsQuery.isError ? (
        <Alert
          title={getErrorMessage(settingsQuery.error, 'Unable to load monitor settings.')}
          type="error"
        />
      ) : null}

      {draftSettings ? (
        <>
          <div className="tools-page__panel-grid">
            <div className="tools-page__section-card">
              <Typography.Title level={5}>Column editor</Typography.Title>
              <Typography.Paragraph className="tools-page__hint">
                Hidden columns stay in the order list so the Task Monitor can adopt your layout instantly after saving.
              </Typography.Paragraph>

              <div className="tools-page__sortable-list">
                {draftSettings.column_order.map((columnKey, index) => {
                  const option = MONITOR_COLUMN_OPTIONS.find((item) => item.key === columnKey);
                  const isVisible = draftSettings.visible_columns.includes(columnKey);

                  return (
                    <div className="tools-page__sortable-item" key={columnKey}>
                      <Checkbox
                        checked={isVisible}
                        onChange={(event) => {
                          setDraftSettings((current) => {
                            if (!current) {
                              return current;
                            }

                            const nextVisibleColumns = event.target.checked
                              ? [...current.visible_columns, columnKey]
                              : current.visible_columns.filter((visibleColumn) => visibleColumn !== columnKey);

                            return {
                              ...current,
                              visible_columns: nextVisibleColumns,
                            };
                          });
                        }}
                      >
                        {DEFAULT_MONITOR_COLUMN_LABELS[columnKey]}
                      </Checkbox>

                      <div className="tools-page__sortable-content">
                        <Input
                          aria-label={`Label for ${columnKey}`}
                          disabled={!isVisible}
                          onChange={(event) => {
                            const nextLabel = event.target.value;
                            setDraftSettings((current) =>
                              current
                                ? {
                                    ...current,
                                    column_labels: {
                                      ...current.column_labels,
                                      [columnKey]: nextLabel,
                                    },
                                  }
                                : current,
                            );
                          }}
                          value={draftSettings.column_labels[columnKey] ?? ''}
                        />
                        <Typography.Paragraph className="tools-page__hint">
                          {option?.helper ?? 'No helper text available.'}
                        </Typography.Paragraph>
                      </div>

                      <Space>
                        <Button
                          aria-label={`Move ${columnKey} up`}
                          disabled={index === 0}
                          icon={<ArrowUpOutlined />}
                          onClick={() => moveColumn(columnKey, -1)}
                        />
                        <Button
                          aria-label={`Move ${columnKey} down`}
                          disabled={index === draftSettings.column_order.length - 1}
                          icon={<ArrowDownOutlined />}
                          onClick={() => moveColumn(columnKey, 1)}
                        />
                      </Space>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="tools-page__section-card">
              <Typography.Title level={5}>Pagination</Typography.Title>
              <Typography.Paragraph className="tools-page__hint">
                The monitor page uses this saved page size as soon as its settings query refreshes.
              </Typography.Paragraph>
              <Select
                aria-label="Default page size"
                className="tools-page__full-width"
                onChange={(value: number) => {
                  setDraftSettings((current) =>
                    current
                      ? {
                          ...current,
                          default_page_size: value,
                        }
                      : current,
                  );
                }}
                options={MONITOR_PAGE_SIZE_OPTIONS.map((pageSize) => ({
                  label: `${pageSize} rows`,
                  value: pageSize,
                }))}
                value={draftSettings.default_page_size}
              />

              <Typography.Title level={5}>Missing value preview</Typography.Title>
              <Typography.Paragraph className="tools-page__hint">
                Columns without data continue to render a dash so the monitor stays readable.
              </Typography.Paragraph>
              <Table<Record<string, string | number>>
                columns={previewColumns}
                dataSource={[{ key: 'preview', ...PREVIEW_ROW }]}
                pagination={false}
                rowKey="key"
                scroll={{ x: true }}
                size="small"
              />
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}

export default MonitorSettingsTab;

import { DownloadOutlined } from '@ant-design/icons';
import { useMutation } from '@tanstack/react-query';
import { Alert, Button, Input, Select, Space, Table, Typography, Upload, message, type UploadFile } from 'antd';
import { useEffect, useMemo, useState } from 'react';
import { mergeExpressionFiles } from '../../api/tools';
import { buildExpressionPreview, downloadBlob, getErrorMessage, getNativeFiles, readTableHeaders } from './shared';

function ExpressionMergeTab() {
  const [uploadFiles, setUploadFiles] = useState<UploadFile[]>([]);
  const [columnOptions, setColumnOptions] = useState<string[]>([]);
  const [idColumn, setIdColumn] = useState<string>();
  const [valueColumn, setValueColumn] = useState<string>();
  const [previewColumns, setPreviewColumns] = useState<string[]>([]);
  const [previewRows, setPreviewRows] = useState<Array<{ key: string; id: string; values: Record<string, string> }>>([]);
  const [previewNotice, setPreviewNotice] = useState<string | null>(null);
  const [downloadFile, setDownloadFile] = useState<{ blob: Blob; filename: string } | null>(null);

  useEffect(() => {
    const files = getNativeFiles(uploadFiles);

    if (!files.length) {
      setColumnOptions([]);
      return;
    }

    void Promise.all(files.map((file) => readTableHeaders(file).catch(() => []))).then((headerGroups) => {
      const headers = Array.from(new Set(headerGroups.flat()));
      setColumnOptions(headers);
      setIdColumn((current) => current ?? headers[0]);
      setValueColumn((current) => current ?? headers[1] ?? headers[0]);
    });
  }, [uploadFiles]);

  const mergeMutation = useMutation({
    mutationFn: async () => {
      const files = getNativeFiles(uploadFiles);

      if (!files.length) {
        throw new Error('Upload one or more expression files before merging.');
      }

      if (!idColumn?.trim() || !valueColumn?.trim()) {
        throw new Error('Select both the ID and value columns.');
      }

      const preview = await buildExpressionPreview(files, idColumn, valueColumn);
      const result = await mergeExpressionFiles(files, idColumn, valueColumn);

      return {
        preview,
        result,
      };
    },
    onSuccess: ({ preview, result }) => {
      setPreviewColumns(preview.columns);
      setPreviewRows(preview.rows);
      setPreviewNotice(
        preview.unsupportedFiles.length
          ? `Preview skipped for unsupported files: ${preview.unsupportedFiles.join(', ')}.`
          : null,
      );
      setDownloadFile(result);
      message.success('Expression files merged successfully.');
    },
    onError: (error) => {
      setPreviewColumns([]);
      setPreviewRows([]);
      setDownloadFile(null);
      setPreviewNotice(null);
      message.error(getErrorMessage(error, 'Unable to merge the expression files.'));
    },
  });

  const tableColumns = useMemo(
    () => [
      { title: 'ID', dataIndex: 'id', key: 'id', fixed: 'left' as const, width: 180 },
      ...previewColumns.map((column) => ({
        title: column,
        dataIndex: ['values', column],
        key: column,
      })),
    ],
    [previewColumns],
  );

  return (
    <div className="tools-page__tab-shell">
      <div className="tools-page__tab-header">
        <div>
          <Typography.Title className="tools-page__tab-title" level={4}>
            Expression Merge
          </Typography.Title>
          <Typography.Paragraph className="tools-page__tab-copy">
            Combine expression matrices into a single workbook and preview how missing values collapse to dashes.
          </Typography.Paragraph>
        </div>
      </div>

      <div className="tools-page__panel-grid">
        <div className="tools-page__section-card">
          <Typography.Title level={5}>Merge inputs</Typography.Title>
          <div className="tools-page__form-grid">
            <div>
              <Typography.Text strong>Expression files</Typography.Text>
              <Upload
                accept=".csv,.tsv,.txt,.xlsx,.xls"
                beforeUpload={() => false}
                data-testid="expression-upload"
                fileList={uploadFiles}
                multiple
                name="expression-files"
                onChange={({ fileList }) => setUploadFiles(fileList)}
              >
                <Button>Upload expression files</Button>
              </Upload>
            </div>
            <div>
              <Typography.Text strong>ID column</Typography.Text>
              {columnOptions.length ? (
                <Select
                  aria-label="Expression ID column"
                  className="tools-page__full-width"
                  onChange={setIdColumn}
                  options={columnOptions.map((column) => ({ label: column, value: column }))}
                  value={idColumn}
                />
              ) : (
                <Input aria-label="Expression ID column" onChange={(event) => setIdColumn(event.target.value)} value={idColumn} />
              )}
            </div>
            <div>
              <Typography.Text strong>Value column</Typography.Text>
              {columnOptions.length ? (
                <Select
                  aria-label="Expression value column"
                  className="tools-page__full-width"
                  onChange={setValueColumn}
                  options={columnOptions.map((column) => ({ label: column, value: column }))}
                  value={valueColumn}
                />
              ) : (
                <Input
                  aria-label="Expression value column"
                  onChange={(event) => setValueColumn(event.target.value)}
                  value={valueColumn}
                />
              )}
            </div>
          </div>

          <Space wrap>
            <Button loading={mergeMutation.isPending} onClick={() => mergeMutation.mutate()} type="primary">
              Merge files
            </Button>
            <Button
              disabled={!downloadFile}
              icon={<DownloadOutlined />}
              onClick={() => {
                if (downloadFile) {
                  downloadBlob(downloadFile.blob, downloadFile.filename);
                  message.success('Merged workbook downloaded.');
                }
              }}
            >
              Download workbook
            </Button>
          </Space>
        </div>

        <div className="tools-page__section-card">
          <Typography.Title level={5}>Merged preview</Typography.Title>
          {previewNotice ? <Alert title={previewNotice} type="warning" /> : null}
          {previewRows.length ? (
            <Table
              columns={tableColumns}
              dataSource={previewRows}
              pagination={{ pageSize: 5 }}
              rowKey="key"
              scroll={{ x: true }}
              size="small"
            />
          ) : (
            <Alert title="Merge the selected files to inspect the combined expression table." type="info" />
          )}
        </div>
      </div>
    </div>
  );
}

export default ExpressionMergeTab;

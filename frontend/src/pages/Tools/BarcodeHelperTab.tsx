import { DownloadOutlined, FileAddOutlined } from '@ant-design/icons';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  Alert,
  Button,
  Empty,
  Input,
  Select,
  Segmented,
  Space,
  Table,
  Typography,
  Upload,
  message,
  type TableColumnsType,
  type UploadFile,
} from 'antd';
import { useEffect, useMemo, useState } from 'react';
import { listPipelines } from '../../api/pipeline';
import {
  downloadTsvTemplate,
  generateBarcodeTsv,
  getToolPipelineDefinition,
  type BarcodePreviewRow,
} from '../../api/tools';
import {
  buildBarcodePreviewFromDelimitedFile,
  buildTsvContent,
  downloadBlob,
  getErrorMessage,
  getNativeFiles,
  readTableHeaders,
} from './shared';

type ManualRow = {
  key: string;
  values: Record<string, string>;
};

function createManualRow(columns: string[], index: number): ManualRow {
  return {
    key: `manual-${index}`,
    values: columns.reduce<Record<string, string>>((accumulator, column) => {
      accumulator[column] = '';
      return accumulator;
    }, {}),
  };
}

function BarcodeHelperTab() {
  const [mode, setMode] = useState<'basic' | 'mapping'>('basic');
  const [selectedPipelineId, setSelectedPipelineId] = useState<string>();
  const [manualRows, setManualRows] = useState<ManualRow[]>([]);
  const [mappingFiles, setMappingFiles] = useState<UploadFile[]>([]);
  const [columnOptions, setColumnOptions] = useState<string[]>([]);
  const [sampleIdColumn, setSampleIdColumn] = useState<string>();
  const [barcodeColumn, setBarcodeColumn] = useState<string>();
  const [fastqPattern, setFastqPattern] = useState('/data/{flowcell_id}_{lane_id}_{barcode_id}_R{read}.fastq.gz');
  const [flowcellId, setFlowcellId] = useState('FC001');
  const [laneIdsInput, setLaneIdsInput] = useState('L001');
  const [readSuffixesInput, setReadSuffixesInput] = useState('1,2');
  const [previewRows, setPreviewRows] = useState<BarcodePreviewRow[]>([]);
  const [generatedFile, setGeneratedFile] = useState<{ blob: Blob; filename: string } | null>(null);

  const pipelinesQuery = useQuery({
    queryKey: ['tools', 'pipelines'],
    queryFn: listPipelines,
  });

  const pipelineDetailQuery = useQuery({
    enabled: Boolean(selectedPipelineId),
    queryKey: ['tools', 'pipeline-detail', selectedPipelineId],
    queryFn: () => getToolPipelineDefinition(selectedPipelineId ?? ''),
  });

  useEffect(() => {
    if (pipelineDetailQuery.data?.tsv_columns?.length) {
      setManualRows([createManualRow(pipelineDetailQuery.data.tsv_columns, 1)]);
    }
  }, [pipelineDetailQuery.data]);

  useEffect(() => {
    const mappingFile = getNativeFiles(mappingFiles)[0];

    if (!mappingFile) {
      setColumnOptions([]);
      return;
    }

    void readTableHeaders(mappingFile)
      .then((headers) => {
        setColumnOptions(headers);
        setSampleIdColumn((current) => current ?? headers[0]);
        setBarcodeColumn((current) => current ?? headers[1] ?? headers[0]);
      })
      .catch(() => {
        setColumnOptions([]);
      });
  }, [mappingFiles]);

  const templateMutation = useMutation({
    mutationFn: (pipelineId: string) => downloadTsvTemplate(pipelineId),
    onSuccess: (result) => {
      downloadBlob(result.blob, result.filename);
      message.success('Template downloaded.');
    },
    onError: (error) => {
      message.error(getErrorMessage(error, 'Unable to download the template file.'));
    },
  });

  const generateMutation = useMutation({
    mutationFn: async () => {
      const mappingFile = getNativeFiles(mappingFiles)[0];

      if (!mappingFile) {
        throw new Error('Upload one mapping file before generating the TSV.');
      }

      if (!sampleIdColumn?.trim() || !barcodeColumn?.trim()) {
        throw new Error('Select both the sample ID and barcode columns.');
      }

      const laneIds = laneIdsInput
        .split(',')
        .map((laneId) => laneId.trim())
        .filter(Boolean);
      const readSuffixes = readSuffixesInput
        .split(',')
        .map((suffix) => suffix.trim())
        .filter(Boolean);

      if (laneIds.length === 0) {
        throw new Error('Enter at least one lane ID.');
      }

      const result = await generateBarcodeTsv({
        barcodeColumn,
        fastqPattern,
        flowcellId,
        laneIds,
        mappingFile,
        readSuffixes,
        sampleIdColumn,
      });

      const fallbackPreview = result.preview.length
        ? result.preview
        : ((await buildBarcodePreviewFromDelimitedFile(
            mappingFile,
            sampleIdColumn,
            barcodeColumn,
            fastqPattern,
            flowcellId,
            laneIds,
            readSuffixes,
          )) as BarcodePreviewRow[]);

      return {
        ...result,
        preview: fallbackPreview,
      };
    },
    onSuccess: (result) => {
      setPreviewRows(result.preview);
      setGeneratedFile({ blob: result.blob, filename: result.filename });
      message.success('Barcode TSV generated. Review the preview, then download the file.');
    },
    onError: (error) => {
      setGeneratedFile(null);
      setPreviewRows([]);
      message.error(getErrorMessage(error, 'Unable to generate the barcode TSV.'));
    },
  });

  const manualColumns = pipelineDetailQuery.data?.tsv_columns ?? [];
  const manualTableColumns: TableColumnsType<ManualRow> = [
    ...manualColumns.map((column) => ({
      title: column,
      dataIndex: ['values', column],
      key: column,
      render: (_value: string, row: ManualRow) => (
        <Input
          aria-label={`${column}-${row.key}`}
          onChange={(event) => {
            const nextValue = event.target.value;
            setManualRows((current) =>
              current.map((item) =>
                item.key === row.key
                  ? {
                      ...item,
                      values: {
                        ...item.values,
                        [column]: nextValue,
                      },
                    }
                  : item,
              ),
            );
          }}
          value={row.values[column] ?? ''}
        />
      ),
    })),
    {
      title: 'Row',
      key: 'row-actions',
      render: (_value: unknown, row: ManualRow) => (
        <Button
          danger
          disabled={manualRows.length === 1}
          onClick={() => setManualRows((current) => current.filter((item) => item.key !== row.key))}
        >
          Remove
        </Button>
      ),
    },
  ];

  const pipelineOptions = useMemo(
    () =>
      (pipelinesQuery.data ?? []).map((pipeline) => ({
        label: `${pipeline.abbreviation} · ${pipeline.name}`,
        value: pipeline.pipeline_id,
      })),
    [pipelinesQuery.data],
  );

  return (
    <div className="tools-page__tab-shell">
      <div className="tools-page__tab-header">
        <div>
          <Typography.Title className="tools-page__tab-title" level={4}>
            TSV Barcode Helper
          </Typography.Title>
          <Typography.Paragraph className="tools-page__tab-copy">
            Build TSV manifests from pipeline templates or expand barcode mapping files into lane-aware FASTQ paths.
          </Typography.Paragraph>
        </div>
      </div>

      <Segmented
        onChange={(value) => setMode(value as 'basic' | 'mapping')}
        options={[
          { label: 'Basic mode', value: 'basic' },
          { label: 'Barcode mapping mode', value: 'mapping' },
        ]}
        value={mode}
      />

      {mode === 'basic' ? (
        <div className="tools-page__panel-grid">
          <div className="tools-page__section-card">
            <Typography.Title level={5}>Pipeline TSV template</Typography.Title>
            <div className="tools-page__stack">
              <Select
                className="tools-page__full-width"
                loading={pipelinesQuery.isLoading}
                onChange={(value) => setSelectedPipelineId(value)}
                options={pipelineOptions}
                placeholder="Select pipeline"
                value={selectedPipelineId}
              />
              <Space wrap>
                <Button
                  disabled={!selectedPipelineId}
                  icon={<DownloadOutlined />}
                  loading={templateMutation.isPending}
                  onClick={() => {
                    if (selectedPipelineId) {
                      templateMutation.mutate(selectedPipelineId);
                    }
                  }}
                >
                  Download template
                </Button>
                <Button
                  disabled={!manualColumns.length}
                  icon={<FileAddOutlined />}
                  onClick={() =>
                    setManualRows((current) => [...current, createManualRow(manualColumns, current.length + 1)])
                  }
                >
                  Add row
                </Button>
                <Button
                  disabled={!manualColumns.length}
                  type="primary"
                  onClick={() => {
                    if (!pipelineDetailQuery.data) {
                      return;
                    }

                    const content = buildTsvContent(
                      pipelineDetailQuery.data.tsv_columns,
                      manualRows.map((row) => row.values),
                    );
                    downloadBlob(
                      new Blob([content], { type: 'text/tab-separated-values' }),
                      `${pipelineDetailQuery.data.abbreviation.toLowerCase()}_manual.tsv`,
                    );
                    message.success('Manual TSV downloaded.');
                  }}
                >
                  Download TSV
                </Button>
              </Space>
              <Typography.Paragraph className="tools-page__hint">
                Columns from the selected pipeline: {manualColumns.length ? manualColumns.join(', ') : 'select a pipeline to begin.'}
              </Typography.Paragraph>
            </div>
          </div>

          <div className="tools-page__section-card">
            <Typography.Title level={5}>Manual TSV rows</Typography.Title>
            {manualColumns.length ? (
              <Table<ManualRow>
                columns={manualTableColumns}
                dataSource={manualRows}
                pagination={false}
                rowKey="key"
                scroll={{ x: true }}
              />
            ) : (
              <Empty description="Choose a pipeline to reveal its TSV columns." image={Empty.PRESENTED_IMAGE_SIMPLE} />
            )}
          </div>
        </div>
      ) : (
        <div className="tools-page__panel-grid">
          <div className="tools-page__section-card">
            <Typography.Title level={5}>Barcode mapping inputs</Typography.Title>
            <div className="tools-page__form-grid">
              <div>
                <Typography.Text strong>Mapping file</Typography.Text>
                <Upload
                  accept=".csv,.tsv,.txt,.xlsx,.xls"
                  beforeUpload={() => false}
                  data-testid="barcode-upload"
                  fileList={mappingFiles}
                  maxCount={1}
                  name="barcode-mapping-file"
                  onChange={({ fileList }) => setMappingFiles(fileList)}
                >
                  <Button>Upload mapping file</Button>
                </Upload>
              </div>
              <div>
                <Typography.Text strong>Sample ID column</Typography.Text>
                {columnOptions.length ? (
                  <Select
                    aria-label="Barcode sample ID column"
                    className="tools-page__full-width"
                    onChange={setSampleIdColumn}
                    options={columnOptions.map((column) => ({ label: column, value: column }))}
                    placeholder="Select sample ID column"
                    value={sampleIdColumn}
                  />
                ) : (
                  <Input
                    aria-label="Barcode sample ID column"
                    onChange={(event) => setSampleIdColumn(event.target.value)}
                    value={sampleIdColumn}
                  />
                )}
              </div>
              <div>
                <Typography.Text strong>Barcode column</Typography.Text>
                {columnOptions.length ? (
                  <Select
                    aria-label="Barcode value column"
                    className="tools-page__full-width"
                    onChange={setBarcodeColumn}
                    options={columnOptions.map((column) => ({ label: column, value: column }))}
                    placeholder="Select barcode column"
                    value={barcodeColumn}
                  />
                ) : (
                  <Input
                    aria-label="Barcode value column"
                    onChange={(event) => setBarcodeColumn(event.target.value)}
                    value={barcodeColumn}
                  />
                )}
              </div>
              <div>
                <Typography.Text strong>FASTQ pattern</Typography.Text>
                <Input aria-label="FASTQ pattern" onChange={(event) => setFastqPattern(event.target.value)} value={fastqPattern} />
              </div>
              <div>
                <Typography.Text strong>Flowcell ID</Typography.Text>
                <Input aria-label="Flowcell ID" onChange={(event) => setFlowcellId(event.target.value)} value={flowcellId} />
              </div>
              <div>
                <Typography.Text strong>Lane IDs</Typography.Text>
                <Input aria-label="Lane IDs" onChange={(event) => setLaneIdsInput(event.target.value)} value={laneIdsInput} />
              </div>
              <div>
                <Typography.Text strong>Read suffixes</Typography.Text>
                <Input
                  aria-label="Read suffixes"
                  onChange={(event) => setReadSuffixesInput(event.target.value)}
                  value={readSuffixesInput}
                />
              </div>
            </div>

            <Space wrap>
              <Button loading={generateMutation.isPending} onClick={() => generateMutation.mutate()} type="primary">
                Generate preview
              </Button>
              <Button
                disabled={!generatedFile}
                icon={<DownloadOutlined />}
                onClick={() => {
                  if (generatedFile) {
                    downloadBlob(generatedFile.blob, generatedFile.filename);
                    message.success('Barcode TSV downloaded.');
                  }
                }}
              >
                Download TSV
              </Button>
            </Space>
          </div>

          <div className="tools-page__section-card">
            <Typography.Title level={5}>Preview</Typography.Title>
            {previewRows.length ? (
              <Table<BarcodePreviewRow>
                columns={[
                  { title: 'Sample ID', dataIndex: 'sample_id', key: 'sample_id' },
                  { title: 'Barcode', dataIndex: 'barcode', key: 'barcode' },
                  { title: 'Lane', dataIndex: 'lane_id', key: 'lane_id' },
                  { title: 'FASTQ 1', dataIndex: 'fastq_1', key: 'fastq_1' },
                  { title: 'FASTQ 2', dataIndex: 'fastq_2', key: 'fastq_2' },
                ]}
                dataSource={previewRows.map((row, index) => ({ key: `${row.sample_id}-${index}`, ...row }))}
                pagination={{ pageSize: 5 }}
                rowKey={(row) => `${row.sample_id}-${row.lane_id}-${row.barcode}`}
                scroll={{ x: 960 }}
                size="small"
              />
            ) : (
              <Alert title="Generate a preview to inspect the expanded FASTQ paths." type="info" />
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default BarcodeHelperTab;

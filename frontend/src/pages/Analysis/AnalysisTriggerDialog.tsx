import {
  EyeOutlined,
  PlayCircleOutlined,
  PlusOutlined,
  UploadOutlined,
} from '@ant-design/icons';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  App,
  Alert,
  Button,
  Collapse,
  Form,
  Input,
  Modal,
  Steps,
  Tag,
  Typography,
  Upload,
  type UploadFile,
} from 'antd';
import { AxiosError } from 'axios';
import { useEffect, useState, type Dispatch, type SetStateAction } from 'react';
import { getPipelineDefaults, previewAnalysis, triggerAnalysis } from '../../api/analysis';
import type {
  AnalysisParameterObject,
  AnalysisParameters,
  AnalysisParameterValue,
  AnalysisPreviewResponse,
  AnalysisSamplePreviewRow,
  AnalysisTriggerBatch,
  AnalysisTriggerResponse,
} from '../../types/analysis';
import SamplePreviewTable from './SamplePreviewTable';
import './AnalysisTriggerDialog.css';

type AnalysisMode = 'single' | 'multi';

type AnalysisTriggerDialogProps = {
  open: boolean;
  mode: AnalysisMode;
  pipelineId?: string;
  pipelineName?: string;
  onCancel: () => void;
};

type AnalysisFormValues = {
  output_dir?: string;
  sif_path?: string;
  profile?: string;
  pipelineProfiles?: Record<string, string>;
};

type RuntimeParamRow = {
  id: string;
  key: string;
  value: string;
};

const SAMPLE_FILE_ACCEPT = '.tsv,.csv,.json,.xlsx';

function createParamRow(key = '', value = ''): RuntimeParamRow {
  return {
    id: `param-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
    key,
    value,
  };
}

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

  return fallback;
}

function getUploadFile(fileList: UploadFile[]) {
  return fileList[0]?.originFileObj ?? null;
}

function isObjectRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

function stringifyParamValue(value: AnalysisParameterValue) {
  if (typeof value === 'string') {
    return value;
  }

  return JSON.stringify(value);
}

function parseRuntimeParamValue(rawValue: string): AnalysisParameterValue {
  const normalizedValue = rawValue.trim();

  if (!normalizedValue) {
    return '';
  }

  try {
    return JSON.parse(normalizedValue) as AnalysisParameterValue;
  } catch {
    return rawValue;
  }
}

function toRuntimeParamRows(parameters: AnalysisParameterObject | undefined) {
  if (!parameters) {
    return [] as RuntimeParamRow[];
  }

  return Object.entries(parameters).map(([key, value]) => createParamRow(key, stringifyParamValue(value)));
}

function buildRuntimeParams(rows: RuntimeParamRow[]) {
  return rows.reduce<AnalysisParameterObject>((accumulator, row) => {
    const key = row.key.trim();

    if (!key) {
      return accumulator;
    }

    accumulator[key] = parseRuntimeParamValue(row.value);
    return accumulator;
  }, {});
}

function extractExtraParameters(parameters: AnalysisParameters | undefined) {
  if (!parameters) {
    return {} as AnalysisParameterObject;
  }

  const { profile: _profile, params: _params, ...extraParameters } = parameters;
  return extraParameters;
}

function buildParametersPayload(
  profile: string | undefined,
  rows: RuntimeParamRow[],
  extraRows: RuntimeParamRow[] = [],
) {
  const runtimeParams = buildRuntimeParams(rows);
  const extraParameters = buildRuntimeParams(extraRows);
  const payload: AnalysisParameters = {
    ...extraParameters,
    params: runtimeParams,
  };

  const normalizedProfile = profile?.trim();
  if (normalizedProfile) {
    payload.profile = normalizedProfile;
  }

  return payload;
}

function hasMeaningfulParameters(parameters: AnalysisParameters | undefined) {
  if (!parameters) {
    return false;
  }

  const params = isObjectRecord(parameters.params) ? parameters.params : {};
  const otherKeys = Object.keys(parameters).filter((key) => key !== 'params' && key !== 'profile');
  return Boolean(parameters.profile?.trim()) || Object.keys(params).length > 0 || otherKeys.length > 0;
}

function getBatchResults(response: AnalysisTriggerResponse | null) {
  if (!response) {
    return [] as AnalysisTriggerBatch[];
  }

  return 'batches' in response ? response.batches : [response];
}

function buildEditedSampleFile(rows: AnalysisSamplePreviewRow[], originalName: string) {
  const nextName = originalName.replace(/\.[^.]+$/, '') || 'samples';
  return new File([JSON.stringify(rows, null, 2)], `${nextName}-edited.json`, {
    type: 'application/json',
  });
}

async function detectPipelineIds(file: File) {
  const lowerName = file.name.toLowerCase();

  if (lowerName.endsWith('.xlsx')) {
    return [] as string[];
  }

  try {
    const content = await file.text();

    if (lowerName.endsWith('.json')) {
      const parsed = JSON.parse(content) as unknown;
      const rows = Array.isArray(parsed)
        ? parsed
        : isObjectRecord(parsed) && Array.isArray(parsed.samples)
          ? parsed.samples
          : [];

      return Array.from(
        new Set(
          rows
            .filter(isObjectRecord)
            .map((row) => String(row.pipeline_id ?? '').trim())
            .filter(Boolean),
        ),
      );
    }

    const delimiter = lowerName.endsWith('.csv') ? ',' : '\t';
    const lines = content
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);

    if (lines.length === 0) {
      return [] as string[];
    }

    const headers = lines[0].split(delimiter).map((header) => header.trim());
    const pipelineIndex = headers.indexOf('pipeline_id');

    if (pipelineIndex === -1) {
      return [] as string[];
    }

    return Array.from(
      new Set(
        lines
          .slice(1)
          .map((line) => line.split(delimiter)[pipelineIndex]?.trim() ?? '')
          .filter(Boolean),
      ),
    );
  } catch {
    return [] as string[];
  }
}

function AnalysisTriggerDialog({ open, mode, pipelineId, pipelineName, onCancel }: AnalysisTriggerDialogProps) {
  const { message } = App.useApp();
  const [form] = Form.useForm<AnalysisFormValues>();
  const [currentStep, setCurrentStep] = useState(0);
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [runtimeParams, setRuntimeParams] = useState<RuntimeParamRow[]>([]);
  const [extraParameterRows, setExtraParameterRows] = useState<RuntimeParamRow[]>([]);
  const [multiPipelineParams, setMultiPipelineParams] = useState<Record<string, RuntimeParamRow[]>>({});
  const [actionError, setActionError] = useState<string | null>(null);
  const [fileValidationMessage, setFileValidationMessage] = useState<string | null>(null);
  const [previewData, setPreviewData] = useState<AnalysisPreviewResponse | null>(null);
  const [previewRows, setPreviewRows] = useState<AnalysisSamplePreviewRow[]>([]);
  const [triggerData, setTriggerData] = useState<AnalysisTriggerResponse | null>(null);
  const [detectedPipelineIds, setDetectedPipelineIds] = useState<string[]>([]);
  const [draftFormValues, setDraftFormValues] = useState<AnalysisFormValues>({});
  const [submittedFormValues, setSubmittedFormValues] = useState<AnalysisFormValues | null>(null);

  const resolvedPipelineId = pipelineId?.trim() ?? '';
  const batchResults = getBatchResults(triggerData);

  const defaultsQuery = useQuery({
    queryKey: ['analysis', 'pipeline-defaults', resolvedPipelineId],
    queryFn: () => getPipelineDefaults(resolvedPipelineId),
    enabled: open && mode === 'single' && Boolean(resolvedPipelineId),
  });

  const previewMutation = useMutation({ mutationFn: previewAnalysis });
  const triggerMutation = useMutation({ mutationFn: triggerAnalysis });

  useEffect(() => {
    if (!open) {
      return;
    }

    form.resetFields();
    setCurrentStep(0);
    setFileList([]);
    setRuntimeParams([]);
    setExtraParameterRows([]);
    setMultiPipelineParams({});
    setActionError(null);
    setFileValidationMessage(null);
    setPreviewData(null);
    setPreviewRows([]);
    setTriggerData(null);
    setDetectedPipelineIds([]);
    setDraftFormValues({});
    setSubmittedFormValues(null);
  }, [form, mode, open, pipelineId]);

  useEffect(() => {
    if (!defaultsQuery.data?.parameters || mode !== 'single' || !open) {
      return;
    }

    const nextParameters = defaultsQuery.data.parameters;
    form.setFieldValue('profile', typeof nextParameters.profile === 'string' ? nextParameters.profile : '');
    setDraftFormValues((current) => ({
      ...current,
      profile: typeof nextParameters.profile === 'string' ? nextParameters.profile : '',
    }));
    setRuntimeParams(toRuntimeParamRows(isObjectRecord(nextParameters.params) ? nextParameters.params : undefined));
    setExtraParameterRows(toRuntimeParamRows(extractExtraParameters(nextParameters)));
  }, [defaultsQuery.data, form, mode, open]);

  const resetFeedback = () => {
    setActionError(null);
    setTriggerData(null);
  };

  const ensureSampleFile = () => {
    const sampleFile = getUploadFile(fileList);

    if (!sampleFile) {
      setFileValidationMessage('Please upload a sample file before continuing.');
      return null;
    }

    setFileValidationMessage(null);
    return sampleFile;
  };

  const buildMultiPipelineOverrides = (pipelineProfiles?: Record<string, string>) => {
    return detectedPipelineIds.reduce<Record<string, AnalysisParameters>>((accumulator, nextPipelineId) => {
      const payload = buildParametersPayload(
        pipelineProfiles?.[nextPipelineId],
        multiPipelineParams[nextPipelineId] ?? [],
      );

      if (hasMeaningfulParameters(payload)) {
        accumulator[nextPipelineId] = payload;
      }

      return accumulator;
    }, {});
  };

  const handlePreview = async () => {
    resetFeedback();

    const sampleFile = ensureSampleFile();
    if (!sampleFile || !resolvedPipelineId) {
      return;
    }

    try {
      await form.validateFields(['output_dir', 'sif_path']);
      setSubmittedFormValues(draftFormValues);

      const previewResponse = await previewMutation.mutateAsync({
        pipeline_id: resolvedPipelineId,
        sample_file: sampleFile,
        params: buildParametersPayload(draftFormValues.profile, runtimeParams, extraParameterRows),
      });

      setPreviewData(previewResponse);
      setPreviewRows(previewResponse.samples);
      setCurrentStep(1);
      message.success('Preview generated successfully.');
    } catch (error) {
      const nextError = getErrorMessage(error, 'Unable to preview this analysis configuration.');
      setActionError(nextError);
      message.error(nextError);
    }
  };

  const handleReviewMultiMode = async () => {
    resetFeedback();
    const sampleFile = ensureSampleFile();
    if (!sampleFile) {
      return;
    }

    try {
      await form.validateFields(['output_dir', 'sif_path']);
      setSubmittedFormValues(draftFormValues);
      setCurrentStep(1);
    } catch {
      return;
    }
  };

  const handleProceed = async () => {
    resetFeedback();
    const sampleFile = ensureSampleFile();
    if (!sampleFile) {
      return;
    }

    if (mode === 'single' && previewRows.length === 0) {
      const nextError = 'Please generate a preview before proceeding.';
      setActionError(nextError);
      message.error(nextError);
      return;
    }

    try {
      const values = submittedFormValues ?? draftFormValues;

      const triggerResponse = await triggerMutation.mutateAsync({
        pipeline_id: mode === 'single' ? resolvedPipelineId : undefined,
        sample_file:
          mode === 'single' ? buildEditedSampleFile(previewRows, sampleFile.name) : sampleFile,
        output_dir: values.output_dir?.trim() ?? '',
        sif_path: values.sif_path?.trim() ?? '',
        params: buildParametersPayload(values.profile, runtimeParams, extraParameterRows),
        params_per_pipeline: mode === 'multi' ? buildMultiPipelineOverrides(values.pipelineProfiles) : undefined,
      });

      setTriggerData(triggerResponse);
      message.success('Analysis triggered successfully.');
    } catch (error) {
      const nextError = getErrorMessage(error, 'Unable to trigger this analysis.');
      setActionError(nextError);
      message.error(nextError);
    }
  };

  const updateRows = (
    rows: RuntimeParamRow[],
    setRows: Dispatch<SetStateAction<RuntimeParamRow[]>>,
    rowId: string,
    field: 'key' | 'value',
    value: string,
  ) => {
    setRows(rows.map((row) => (row.id === rowId ? { ...row, [field]: value } : row)));
  };

  const renderParamEditor = (
    title: string,
    rows: RuntimeParamRow[],
    setRows: Dispatch<SetStateAction<RuntimeParamRow[]>>,
    addLabel: string,
    emptyLabel: string,
  ) => (
    <div className="analysis-trigger-dialog__param-block">
      <div className="analysis-trigger-dialog__param-header">
        <Typography.Text strong>{title}</Typography.Text>
        <Typography.Paragraph className="analysis-trigger-dialog__muted">
          Configure values as plain text or valid JSON.
        </Typography.Paragraph>
      </div>

      {rows.length === 0 ? (
        <Typography.Paragraph className="analysis-trigger-dialog__empty">{emptyLabel}</Typography.Paragraph>
      ) : null}

      {rows.map((row) => (
        <div className="analysis-trigger-dialog__param-grid" key={row.id}>
          <Input
            aria-label={`Parameter key ${row.id}`}
            onChange={(event) => updateRows(rows, setRows, row.id, 'key', event.target.value)}
            placeholder="threads"
            value={row.key}
          />
          <Input
            aria-label={`Parameter value ${row.id}`}
            onChange={(event) => updateRows(rows, setRows, row.id, 'value', event.target.value)}
            placeholder="8"
            value={row.value}
          />
          <Button danger onClick={() => setRows(rows.filter((item) => item.id !== row.id))} type="text">
            Remove
          </Button>
        </div>
      ))}

      <Button icon={<PlusOutlined />} onClick={() => setRows((current) => [...current, createParamRow()])}>
        {addLabel}
      </Button>
    </div>
  );

  const effectiveFormValues = currentStep === 0 ? draftFormValues : (submittedFormValues ?? draftFormValues);
  const parameterSummary = buildParametersPayload(
    effectiveFormValues.profile,
    runtimeParams,
    extraParameterRows,
  );
  const pipelineOverrides = buildMultiPipelineOverrides(effectiveFormValues.pipelineProfiles);

  return (
    <Modal
      destroyOnHidden
      footer={null}
      onCancel={onCancel}
      open={open}
      title="Analysis Trigger"
      width={960}
    >
      <div className="analysis-trigger-dialog__content">
        <Steps
          className="analysis-trigger-dialog__steps"
          current={currentStep}
          items={[
            { title: 'Inputs' },
            { title: mode === 'single' ? 'Preview & Proceed' : 'Review & Proceed' },
          ]}
        />

        {actionError ? <Alert showIcon title={actionError} type="error" /> : null}

        {mode === 'single' ? (
          <Alert showIcon title={`Pipeline locked to ${pipelineName ?? resolvedPipelineId}`} type="info" />
        ) : (
          <Alert
            showIcon
            title="Multi-pipeline mode expects the uploaded sample file to include a pipeline_id column."
            type="info"
          />
        )}

        {currentStep === 0 ? (
          <div className="analysis-trigger-dialog__section">
            {defaultsQuery.isError ? (
              <Alert
                showIcon
                title={getErrorMessage(defaultsQuery.error, 'Unable to load pipeline defaults.')}
                type="error"
              />
            ) : null}

            <Form form={form} layout="vertical" onValuesChange={(_changedValues, allValues) => setDraftFormValues(allValues)}>
              <Form.Item label="Sample file">
                <Upload.Dragger
                  accept={SAMPLE_FILE_ACCEPT}
                  beforeUpload={() => false}
                  fileList={fileList}
                  maxCount={1}
                  multiple={false}
                  onChange={({ fileList: nextFileList }) => {
                    const limitedFileList = nextFileList.slice(-1);
                    const selectedFile = limitedFileList[0]?.originFileObj;

                    setFileList(limitedFileList);
                    setFileValidationMessage(null);
                    setPreviewData(null);
                    setPreviewRows([]);
                    setTriggerData(null);
                    setActionError(null);

                    if (mode === 'multi' && selectedFile) {
                      void detectPipelineIds(selectedFile).then((pipelineIds) => {
                        setDetectedPipelineIds(pipelineIds);
                        setMultiPipelineParams((current) =>
                          pipelineIds.reduce<Record<string, RuntimeParamRow[]>>((accumulator, nextPipelineId) => {
                            accumulator[nextPipelineId] = current[nextPipelineId] ?? [];
                            return accumulator;
                          }, {}),
                        );
                      });
                    }
                  }}
                  onRemove={() => {
                    setDetectedPipelineIds([]);
                    setMultiPipelineParams({});
                    setFileValidationMessage(null);
                    return true;
                  }}
                >
                  <p className="ant-upload-drag-icon">
                    <UploadOutlined />
                  </p>
                  <Typography.Text strong>Upload sample file</Typography.Text>
                  <Typography.Paragraph className="analysis-trigger-dialog__upload-hint">
                    Supported formats: .tsv, .csv, .json, .xlsx
                  </Typography.Paragraph>
                </Upload.Dragger>
              </Form.Item>

              {fileValidationMessage ? <Alert showIcon title={fileValidationMessage} type="warning" /> : null}

              <Form.Item
                label="Output directory"
                name="output_dir"
                rules={[{ required: true, message: 'Please enter an output directory.' }]}
              >
                <Input placeholder="/tmp/test_output" />
              </Form.Item>

              <Form.Item
                label="SIF path"
                name="sif_path"
                rules={[{ required: true, message: 'Please enter a SIF path.' }]}
              >
                <Input placeholder="/path/to/pipeline.sif" />
              </Form.Item>

              <Form.Item label={mode === 'single' ? 'Profile' : 'Global profile'} name="profile">
                <Input placeholder="local" />
              </Form.Item>
            </Form>

            {mode === 'single' && defaultsQuery.isFetching ? (
              <Typography.Paragraph className="analysis-trigger-dialog__muted">
                Loading pipeline defaults…
              </Typography.Paragraph>
            ) : null}

            {renderParamEditor(
              mode === 'single' ? 'Runtime parameters' : 'Global parameters',
              runtimeParams,
              setRuntimeParams,
              mode === 'single' ? 'Add parameter' : 'Add global parameter',
              mode === 'single' ? 'No runtime parameters loaded yet.' : 'No global parameters added yet.',
            )}

            {mode === 'single'
              ? renderParamEditor(
                  'Additional settings',
                  extraParameterRows,
                  setExtraParameterRows,
                  'Add setting',
                  'No additional settings loaded yet.',
                )
              : null}

            {mode === 'multi' && detectedPipelineIds.length > 0 ? (
              <Collapse
                items={detectedPipelineIds.map((nextPipelineId) => ({
                  key: nextPipelineId,
                  label: `Overrides for ${nextPipelineId}`,
                  children: (
                    <div className="analysis-trigger-dialog__section">
                      <Form
                        form={form}
                        layout="vertical"
                        onValuesChange={(_changedValues, allValues) => setDraftFormValues(allValues)}
                      >
                        <Form.Item label="Profile override" name={['pipelineProfiles', nextPipelineId]}>
                          <Input placeholder="cluster" />
                        </Form.Item>
                      </Form>

                      {renderParamEditor(
                        `${nextPipelineId} parameters`,
                        multiPipelineParams[nextPipelineId] ?? [],
                        (updater) =>
                          setMultiPipelineParams((current) => ({
                            ...current,
                            [nextPipelineId]:
                              typeof updater === 'function' ? updater(current[nextPipelineId] ?? []) : updater,
                          })),
                        'Add override',
                        'No overrides added yet.',
                      )}
                    </div>
                  ),
                }))}
              />
            ) : null}

            {mode === 'multi' && fileList.length > 0 && detectedPipelineIds.length === 0 ? (
              <Alert
                showIcon
                title="No pipeline_id values were detected client-side. The backend will still validate the uploaded file."
                type="warning"
              />
            ) : null}

            <div className="analysis-trigger-dialog__footer">
              {mode === 'single' ? (
                <Button
                  icon={<EyeOutlined />}
                  loading={previewMutation.isPending}
                  onClick={() => void handlePreview()}
                  type="primary"
                >
                  Preview
                </Button>
              ) : (
                <Button onClick={() => void handleReviewMultiMode()} type="primary">
                  Review
                </Button>
              )}
            </div>
          </div>
        ) : (
          <div className="analysis-trigger-dialog__section">
            {mode === 'single' && previewData ? (
              <div className="analysis-trigger-dialog__review-card">
                <div className="analysis-trigger-dialog__review-header">
                  <Typography.Text strong>Sample preview</Typography.Text>
                  <Typography.Paragraph className="analysis-trigger-dialog__summary-copy">
                    Review, edit, or remove sample rows before submitting the trigger request.
                  </Typography.Paragraph>
                </div>

                <SamplePreviewTable onChange={setPreviewRows} rows={previewRows} />
              </div>
            ) : (
              <div className="analysis-trigger-dialog__review-card">
                <div className="analysis-trigger-dialog__review-header">
                  <Typography.Text strong>Multi-pipeline review</Typography.Text>
                  <Typography.Paragraph className="analysis-trigger-dialog__summary-copy">
                    Preview is available only in single-pipeline mode. Review grouped overrides before proceeding.
                  </Typography.Paragraph>
                </div>

                {detectedPipelineIds.length > 1 ? (
                  <Alert
                    showIcon
                    title={`Proceeding will create ${detectedPipelineIds.length} independent batches.`}
                    type="info"
                  />
                ) : null}

                {detectedPipelineIds.length > 0 ? (
                  <div className="analysis-trigger-dialog__batch-tags">
                    {detectedPipelineIds.map((nextPipelineId) => (
                      <Tag color="blue" key={nextPipelineId}>
                        {nextPipelineId}
                      </Tag>
                    ))}
                  </div>
                ) : (
                  <Typography.Paragraph className="analysis-trigger-dialog__empty">
                    No pipeline groups were detected locally.
                  </Typography.Paragraph>
                )}
              </div>
            )}

            <Collapse
              items={[
                {
                  key: 'params',
                  label: 'Parameter summary',
                  children: <pre>{JSON.stringify(parameterSummary, null, 2)}</pre>,
                },
                ...(mode === 'multi' && Object.keys(pipelineOverrides).length > 0
                  ? [
                      {
                        key: 'pipeline-overrides',
                        label: 'Per-pipeline overrides',
                        children: <pre>{JSON.stringify(pipelineOverrides, null, 2)}</pre>,
                      },
                    ]
                  : []),
              ]}
            />

            {batchResults.length > 0 ? (
              <div className="analysis-trigger-dialog__result">
                <div className="analysis-trigger-dialog__result-header">
                  <Typography.Text strong>
                    {batchResults.length === 1
                      ? 'Created 1 batch successfully.'
                      : `Created ${batchResults.length} batches successfully.`}
                  </Typography.Text>
                  <Typography.Paragraph className="analysis-trigger-dialog__summary-copy">
                    Save these identifiers for the task monitor.
                  </Typography.Paragraph>
                </div>

                <div className="analysis-trigger-dialog__batch-tags">
                  {batchResults.map((batch) => (
                    <Tag className="analysis-trigger-dialog__batch-tag" color="success" key={batch.batch_id}>
                      {batch.batch_id}
                    </Tag>
                  ))}
                </div>
              </div>
            ) : null}

            <div className="analysis-trigger-dialog__footer analysis-trigger-dialog__footer--between">
              <Button onClick={() => setCurrentStep(0)}>Back</Button>
              <Button
                icon={<PlayCircleOutlined />}
                loading={triggerMutation.isPending}
                onClick={() => void handleProceed()}
                type="primary"
              >
                Proceed
              </Button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}

export default AnalysisTriggerDialog;

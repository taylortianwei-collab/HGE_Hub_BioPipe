import { ArrowLeftOutlined, ReloadOutlined } from '@ant-design/icons';
import { useMutation, useQuery } from '@tanstack/react-query';
import { App, Alert, Button, Card, Descriptions, Modal, Progress, Tag, Typography } from 'antd';
import { AxiosError } from 'axios';
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  deleteBatchSamples,
  getBatchDetail,
  getBatchDetailQueryKey,
  getBatchSamplesQueryKey,
  listBatchSamples,
  rerunBatchSamples,
  type BatchSample,
} from '../../api/batch';
import { ROUTES } from '../../utils/routes';
import SampleTable, { BatchStatusTag } from './SampleTable';
import './BatchDetailPage.css';

type ConfirmationAction = 'delete' | 'rerun' | null;

const EMPTY_SAMPLES: BatchSample[] = [];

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

function formatDateTime(value: string | null) {
  if (!value) {
    return '—';
  }

  return new Intl.DateTimeFormat('en', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));
}

function formatRuntime(value: number) {
  if (!Number.isFinite(value) || value <= 0) {
    return '—';
  }

  const totalSeconds = Math.round(value);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;

  if (hours > 0) {
    return `${hours}h ${minutes}m`;
  }

  if (minutes > 0) {
    return `${minutes}m ${seconds}s`;
  }

  return `${seconds}s`;
}

function PathBlock({ title, value, linkLabel }: { title: string; value: string; linkLabel: string }) {
  return (
    <div className="batch-detail-page__path-block">
      <div className="batch-detail-page__path-header">
        <Typography.Text strong>{title}</Typography.Text>
        {value ? (
          <Typography.Link className="batch-detail-page__path-link" href={value} rel="noreferrer" target="_blank">
            {linkLabel}
          </Typography.Link>
        ) : null}
      </div>
      <Typography.Paragraph className="batch-detail-page__path-copy batch-detail-page__path-value" copyable={Boolean(value) ? { text: value } : false}>
        {value || '—'}
      </Typography.Paragraph>
    </div>
  );
}

function BatchDetailPage() {
  const { message } = App.useApp();
  const navigate = useNavigate();
  const { batchId = '' } = useParams<{ batchId: string }>();
  const [selectedSampleIds, setSelectedSampleIds] = useState<string[]>([]);
  const [confirmationAction, setConfirmationAction] = useState<ConfirmationAction>(null);

  const batchDetailQuery = useQuery({
    queryKey: getBatchDetailQueryKey(batchId),
    queryFn: () => getBatchDetail(batchId),
    enabled: Boolean(batchId),
  });

  const batchSamplesQuery = useQuery({
    queryKey: getBatchSamplesQueryKey(batchId),
    queryFn: () => listBatchSamples(batchId),
    enabled: Boolean(batchId),
  });

  const samples = batchSamplesQuery.data ?? EMPTY_SAMPLES;

  useEffect(() => {
    setSelectedSampleIds([]);
  }, [batchId]);

  useEffect(() => {
    const availableSampleIds = new Set(samples.map((sample) => sample.sample_id));
    setSelectedSampleIds((current) => current.filter((sampleId) => availableSampleIds.has(sampleId)));
  }, [samples]);

  const deleteMutation = useMutation({
    mutationFn: (sampleIds: string[]) => deleteBatchSamples(batchId, { sample_ids: sampleIds }),
    onSuccess: async (response) => {
      await Promise.all([batchDetailQuery.refetch(), batchSamplesQuery.refetch()]);
      setSelectedSampleIds([]);
      setConfirmationAction(null);
      message.success(`Deleted ${response.deleted} sample${response.deleted === 1 ? '' : 's'}.`);
    },
    onError: (error) => {
      message.error(getErrorMessage(error, 'Unable to delete selected samples.'));
    },
  });

  const rerunMutation = useMutation({
    mutationFn: (sampleIds: string[]) => rerunBatchSamples(batchId, { sample_ids: sampleIds }),
    onSuccess: (response) => {
      message.success(`Created rerun batch ${response.batch_id}.`);
      setConfirmationAction(null);
      setSelectedSampleIds([]);
      navigate(`/batches/${response.batch_id}`);
    },
  });

  const batchDetail = batchDetailQuery.data;
  const isLoading = batchDetailQuery.isLoading || batchSamplesQuery.isLoading;
  const isError = batchDetailQuery.isError || batchSamplesQuery.isError;

  const handleRefresh = () => {
    void batchDetailQuery.refetch();
    void batchSamplesQuery.refetch();
  };

  const handleDeleteSelected = () => {
    deleteMutation.mutate(selectedSampleIds);
  };

  const handleRerunSelected = () => {
    rerunMutation.mutate(selectedSampleIds);
  };

  if (isError) {
    return (
      <Alert
        action={
          <Button icon={<ReloadOutlined />} onClick={handleRefresh} size="small">
            Retry
          </Button>
        }
        description={getErrorMessage(batchDetailQuery.error ?? batchSamplesQuery.error, 'Unable to load batch details.')}
        title="Batch detail unavailable"
        showIcon
        type="error"
      />
    );
  }

  if (isLoading || !batchDetail) {
    return (
      <div className="batch-detail-page">
        <Card className="batch-detail-page__summary-card" loading />
        <Card className="batch-detail-page__summary-card" loading />
      </div>
    );
  }

  const progressPercent = Math.max(0, Math.min(100, Math.round(batchDetail.progress_percentage)));
  const selectedCount = selectedSampleIds.length;

  return (
    <>
      <div className="batch-detail-page">
        <div className="batch-detail-page__hero">
          <div className="batch-detail-page__hero-copy">
            <Button
              className="batch-detail-page__back-button"
              icon={<ArrowLeftOutlined />}
              onClick={() => navigate(ROUTES.monitor)}
              type="text"
            >
              Back to Task Monitor
            </Button>

            <Typography.Title className="batch-detail-page__heading" level={2}>
              Batch {batchDetail.batch_id}
            </Typography.Title>

            <Typography.Paragraph className="batch-detail-page__subtitle">
              Review execution health, inspect generated artifacts, and act on the exact samples that need attention.
            </Typography.Paragraph>

            <div className="batch-detail-page__hero-tags">
              <BatchStatusTag status={batchDetail.status} />
              <Tag className="batch-detail-page__project-tag">{batchDetail.pipeline_name}</Tag>
              {batchDetail.project_name ? <Tag className="batch-detail-page__project-tag">{batchDetail.project_name}</Tag> : null}
            </div>
          </div>

          <div className="batch-detail-page__hero-actions">
            <Button icon={<ReloadOutlined />} onClick={handleRefresh}>
              Refresh
            </Button>
          </div>
        </div>

        <div className="batch-detail-page__stats-grid">
          <Card className="batch-detail-page__stat-card">
            <Typography.Text className="batch-detail-page__stat-caption">Samples in batch</Typography.Text>
            <Typography.Title className="batch-detail-page__stat-value" level={3}>
              {batchDetail.total_samples}
            </Typography.Title>
            <Typography.Paragraph className="batch-detail-page__compact-paragraph">
              {batchDetail.completed_samples} completed · {batchDetail.failed_samples} failed
            </Typography.Paragraph>
          </Card>

          <Card className="batch-detail-page__stat-card">
            <Typography.Text className="batch-detail-page__stat-caption">Batch progress</Typography.Text>
            <Typography.Title className="batch-detail-page__stat-value" level={3}>
              {progressPercent}%
            </Typography.Title>
            <Progress percent={progressPercent} showInfo={false} strokeColor="var(--bp-color-brand)" />
          </Card>

          <Card className="batch-detail-page__stat-card">
            <Typography.Text className="batch-detail-page__stat-caption">Run time</Typography.Text>
            <Typography.Title className="batch-detail-page__stat-value" level={3}>
              {formatRuntime(batchDetail.run_time_seconds)}
            </Typography.Title>
            <Typography.Paragraph className="batch-detail-page__compact-paragraph">
              Started {formatDateTime(batchDetail.started_at)}
            </Typography.Paragraph>
          </Card>
        </div>

        <div className="batch-detail-page__summary-grid">
          <Card className="batch-detail-page__summary-card">
            <div className="batch-detail-page__summary-header">
              <Typography.Title className="batch-detail-page__summary-title" level={4}>
                Batch summary
              </Typography.Title>
              <Typography.Paragraph className="batch-detail-page__section-copy">
                Core metadata stays visible while you drill into sample-level output.
              </Typography.Paragraph>
            </div>

            <Descriptions className="batch-detail-page__descriptions" column={1} size="small">
              <Descriptions.Item label="Batch ID">{batchDetail.batch_id}</Descriptions.Item>
              <Descriptions.Item label="Pipeline">{batchDetail.pipeline_name}</Descriptions.Item>
              <Descriptions.Item label="Pipeline ID">{batchDetail.pipeline_id}</Descriptions.Item>
              <Descriptions.Item label="Created by">{batchDetail.created_by || '—'}</Descriptions.Item>
              <Descriptions.Item label="Created at">{formatDateTime(batchDetail.created_at)}</Descriptions.Item>
              <Descriptions.Item label="Completed at">{formatDateTime(batchDetail.completed_at)}</Descriptions.Item>
            </Descriptions>
          </Card>

          <Card className="batch-detail-page__summary-card">
            <div className="batch-detail-page__summary-header">
              <Typography.Title className="batch-detail-page__summary-title" level={4}>
                Batch paths
              </Typography.Title>
              <Typography.Paragraph className="batch-detail-page__section-copy">
                Open the generated artifacts directly or copy the filesystem locations for downstream review.
              </Typography.Paragraph>
            </div>

            <div className="batch-detail-page__path-grid">
              <PathBlock linkLabel="Open output" title="Output directory" value={batchDetail.output_dir} />
              <PathBlock linkLabel="Open script" title="Work script" value={batchDetail.work_sh_path} />
              <PathBlock linkLabel="Open log" title="Batch log" value={batchDetail.log_path} />
            </div>
          </Card>
        </div>

        <Card className="batch-detail-page__samples-card">
          <div className="batch-detail-page__samples-header">
            <Typography.Title className="batch-detail-page__samples-title" level={4}>
              Sample detail
            </Typography.Title>
            <Typography.Paragraph className="batch-detail-page__section-copy">
              Select the exact rows you want to remove from view or rerun as a new batch.
            </Typography.Paragraph>
          </div>

            <SampleTable
              actionPending={rerunMutation.isPending}
              onDeleteSelected={() => setConfirmationAction('delete')}
              onRerunSelected={() => setConfirmationAction('rerun')}
              onSelectionChange={setSelectedSampleIds}
              samples={samples}
              selectedSampleIds={selectedSampleIds}
            />
        </Card>
      </div>

      <Modal
        destroyOnHidden
        open={confirmationAction === 'delete'}
        title="Delete selected samples"
        okButtonProps={{ danger: true, loading: deleteMutation.isPending }}
        okText="Delete"
        cancelButtonProps={{ disabled: deleteMutation.isPending }}
        cancelText="Cancel"
        onCancel={() => {
          deleteMutation.reset();
          setConfirmationAction(null);
        }}
        onOk={handleDeleteSelected}
      >
        <Typography.Paragraph>
          Delete {selectedCount} selected sample{selectedCount === 1 ? '' : 's'} from this batch?
        </Typography.Paragraph>
        <Typography.Paragraph className="batch-detail-page__compact-paragraph">
          This removes the selected sample records from the current batch and refreshes the page data.
        </Typography.Paragraph>

        {deleteMutation.isError ? (
          <Alert
            description={getErrorMessage(deleteMutation.error, 'Unable to delete selected samples.')}
            showIcon
            type="error"
          />
        ) : null}
      </Modal>

      <Modal
        destroyOnHidden
        open={confirmationAction === 'rerun'}
        title="Rerun selected samples"
        okButtonProps={{ loading: rerunMutation.isPending }}
        okText="Create rerun batch"
        cancelButtonProps={{ disabled: rerunMutation.isPending }}
        cancelText="Cancel"
        onCancel={() => setConfirmationAction(null)}
        onOk={handleRerunSelected}
      >
        <Typography.Paragraph>
          Create a new batch from {selectedCount} selected sample{selectedCount === 1 ? '' : 's'}?
        </Typography.Paragraph>
        <Typography.Paragraph className="batch-detail-page__compact-paragraph">
          Successful reruns navigate directly to the newly created batch detail page.
        </Typography.Paragraph>

        {rerunMutation.isError ? (
          <Alert
            title={getErrorMessage(rerunMutation.error, 'Unable to create a rerun batch.')}
            showIcon
            type="error"
          />
        ) : null}
      </Modal>
    </>
  );
}

export default BatchDetailPage;

import {
  ApartmentOutlined,
  KeyOutlined,
  PlayCircleOutlined,
  ReloadOutlined,
  UploadOutlined,
} from '@ant-design/icons';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { App, Alert, Avatar, Button, Card, Col, Empty, Progress, Row, Tag, Typography } from 'antd';
import { AxiosError } from 'axios';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  PIPELINE_QUERY_KEY,
  listPipelineCards,
  requestPipelineTopUp,
} from '../../api/pipeline';
import type { PipelineCardItem } from '../../types/pipeline';
import { ROUTES } from '../../utils/routes';
import AnalysisTriggerDialog from '../Analysis/AnalysisTriggerDialog';
import DeleteConfirmDialog from './DeleteConfirmDialog';
import LicenseImportDialog from './LicenseImportDialog';
import PipelineImportDialog from './PipelineImportDialog';
import './PipelineListPage.css';

function getErrorMessage(error: unknown, fallback: string) {
  if (error instanceof AxiosError) {
    return error.response?.data?.detail ?? fallback;
  }

  return fallback;
}

function getLicensePercent(balance: number, totalGranted: number) {
  if (totalGranted <= 0) {
    return 0;
  }

  return Math.max(0, Math.min(100, Math.round((balance / totalGranted) * 100)));
}

function PipelineListPage() {
  const { message } = App.useApp();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [isPipelineImportOpen, setIsPipelineImportOpen] = useState(false);
  const [isLicenseImportOpen, setIsLicenseImportOpen] = useState(false);
  const [pipelineToDelete, setPipelineToDelete] = useState<PipelineCardItem | null>(null);
  const [topUpPipelineId, setTopUpPipelineId] = useState<string | null>(null);
  const [analysisPipeline, setAnalysisPipeline] = useState<PipelineCardItem | null>(null);

  const pipelineQuery = useQuery({
    queryKey: PIPELINE_QUERY_KEY,
    queryFn: listPipelineCards,
  });

  const pipelines = pipelineQuery.data ?? [];

  const refreshPipelines = () => queryClient.invalidateQueries({ queryKey: PIPELINE_QUERY_KEY });

  const handleAnalysis = (pipelineId: string) => {
    const selectedPipeline = pipelines.find((pipeline) => pipeline.pipeline_id === pipelineId) ?? null;

    if (!selectedPipeline) {
      navigate(`${ROUTES.analysis}?pipelineId=${encodeURIComponent(pipelineId)}`);
      return;
    }

    setAnalysisPipeline(selectedPipeline);
  };

  const handleTopUp = async (pipeline: PipelineCardItem) => {
    setTopUpPipelineId(pipeline.pipeline_id);

    try {
      const response = await requestPipelineTopUp(pipeline.pipeline_id, { message: '' });
      message.success(`${pipeline.name}: ${response.detail}`);
    } catch (error) {
      message.error(getErrorMessage(error, 'Unable to send the top-up request.'));
    } finally {
      setTopUpPipelineId(null);
    }
  };

  return (
    <div className="pipeline-page">
      <div className="pipeline-page__hero">
        <div>
          <Typography.Title level={2} className="pipeline-page__heading">
            Pipeline Management
          </Typography.Title>
          <Typography.Paragraph className="pipeline-page__subtitle">
            Import licensed pipelines, review balance health, and jump straight into the analysis
            workspace when a pipeline is ready to run.
          </Typography.Paragraph>
        </div>

        <div className="pipeline-page__actions">
          <Button
            className="pipeline-page__button"
            icon={<KeyOutlined />}
            onClick={() => setIsLicenseImportOpen(true)}
          >
            Import License
          </Button>
          <Button
            className="pipeline-page__button"
            icon={<UploadOutlined />}
            onClick={() => setIsPipelineImportOpen(true)}
            type="primary"
          >
            Import Pipeline
          </Button>
        </div>
      </div>

      {pipelineQuery.isError ? (
        <Alert
          action={
            <Button icon={<ReloadOutlined />} onClick={() => void pipelineQuery.refetch()} size="small">
              Retry
            </Button>
          }
          description={getErrorMessage(pipelineQuery.error, 'Unable to load pipelines.')}
          title="Pipeline list unavailable"
          showIcon
          type="error"
        />
      ) : null}

      {pipelineQuery.isLoading ? (
        <Row gutter={[24, 24]}>
          {Array.from({ length: 4 }).map((_, index) => (
            <Col key={`pipeline-skeleton-${index}`} lg={6} md={8} sm={12} xs={24}>
              <Card loading className="pipeline-card" />
            </Col>
          ))}
        </Row>
      ) : pipelines.length === 0 ? (
        <Card className="pipeline-empty-state">
          <Empty description="No pipelines imported yet." />
        </Card>
      ) : (
        <Row gutter={[24, 24]}>
          {pipelines.map((pipeline) => {
          const licensePercent = getLicensePercent(pipeline.license.balance, pipeline.license.total_granted);

          return (
            <Col key={pipeline.pipeline_id} lg={6} md={8} sm={12} xs={24}>
              <Card
                actions={[
                  <Button
                    key="analysis"
                    icon={<PlayCircleOutlined />}
                    onClick={() => handleAnalysis(pipeline.pipeline_id)}
                    type="link"
                  >
                    Analysis
                  </Button>,
                  <Button
                    key="top-up"
                    loading={topUpPipelineId === pipeline.pipeline_id}
                    onClick={() => void handleTopUp(pipeline)}
                    type="link"
                  >
                    Top Up
                  </Button>,
                  <Button
                    danger
                    key="delete"
                    onClick={() => setPipelineToDelete(pipeline)}
                    type="link"
                  >
                    Delete
                  </Button>,
                ]}
                className="pipeline-card"
                data-testid={`pipeline-card-${pipeline.pipeline_id}`}
              >
                <div className="pipeline-card__header">
                  <Avatar
                    className="pipeline-card__icon"
                    icon={<ApartmentOutlined />}
                    shape="square"
                    size={56}
                    src={pipeline.icon_url}
                  />

                  <div className="pipeline-card__title-group">
                    <Typography.Title level={4} className="pipeline-card__title">
                      {pipeline.name}
                    </Typography.Title>
                    <Typography.Text className="pipeline-card__id" code>
                      {pipeline.pipeline_id}
                    </Typography.Text>
                  </div>
                </div>

                <div className="pipeline-card__meta-grid">
                  <div className="pipeline-card__meta-item">
                    <Typography.Text className="pipeline-card__meta-label">Abbreviation</Typography.Text>
                    <Typography.Text className="pipeline-card__meta-value" strong>
                      {pipeline.abbreviation}
                    </Typography.Text>
                  </div>

                  <div className="pipeline-card__meta-item">
                    <Typography.Text className="pipeline-card__meta-label">Version</Typography.Text>
                    <Typography.Text className="pipeline-card__meta-value" strong>
                      {pipeline.version}
                    </Typography.Text>
                  </div>
                </div>

                <div className="pipeline-card__license">
                  <div className="pipeline-card__license-header">
                    <Typography.Text strong>License balance</Typography.Text>
                    <Typography.Text className="pipeline-card__license-value" strong>
                      {pipeline.license.balance}/{pipeline.license.total_granted}
                    </Typography.Text>
                  </div>
                  <Progress percent={licensePercent} showInfo={false} />
                  <div className="pipeline-card__footer">
                    <Typography.Text type="secondary">{pipeline.category || 'Uncategorized'}</Typography.Text>
                    <Tag
                      className={`pipeline-card__status ${
                        pipeline.is_active
                          ? 'pipeline-card__status--active'
                          : 'pipeline-card__status--inactive'
                      }`}
                    >
                      {pipeline.is_active ? 'Active' : 'Inactive'}
                    </Tag>
                  </div>
                </div>
              </Card>
            </Col>
          );
          })}
        </Row>
      )}

      <PipelineImportDialog
        onCancel={() => setIsPipelineImportOpen(false)}
        onSuccess={() => {
          void refreshPipelines();
        }}
        open={isPipelineImportOpen}
      />

      <LicenseImportDialog
        onCancel={() => setIsLicenseImportOpen(false)}
        onSuccess={() => {
          void refreshPipelines();
        }}
        open={isLicenseImportOpen}
      />

      <DeleteConfirmDialog
        onCancel={() => setPipelineToDelete(null)}
        onSuccess={() => {
          void refreshPipelines();
        }}
        open={Boolean(pipelineToDelete)}
        pipeline={pipelineToDelete}
      />

      {analysisPipeline ? (
        <AnalysisTriggerDialog
          mode="single"
          onCancel={() => setAnalysisPipeline(null)}
          open
          pipelineId={analysisPipeline.pipeline_id}
          pipelineName={analysisPipeline.name}
        />
      ) : null}
    </div>
  );
}

export default PipelineListPage;

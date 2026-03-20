import { PlayCircleOutlined } from '@ant-design/icons';
import { Button, Card, Typography } from 'antd';
import { useState } from 'react';
import AnalysisTriggerDialog from './AnalysisTriggerDialog';
import './AnalysisTriggerPage.css';

function AnalysisPage() {
  const [isDialogOpen, setIsDialogOpen] = useState(false);

  return (
    <div className="analysis-page">
      <div className="analysis-page__hero">
        <div className="analysis-page__hero-copy">
          <Typography.Title className="analysis-page__heading" level={2}>
            Analysis Workspace
          </Typography.Title>
          <Typography.Paragraph className="analysis-page__subtitle">
            Launch multi-pipeline analyses from a guided dialog, review grouped overrides, and keep
            multipart requests aligned with the backend contract.
          </Typography.Paragraph>
        </div>

        <Button icon={<PlayCircleOutlined />} onClick={() => setIsDialogOpen(true)} type="primary">
          Open analysis dialog
        </Button>
      </div>

      <Card className="analysis-page__card">
        <Typography.Title level={4}>Multi-pipeline entry</Typography.Title>
        <Typography.Paragraph className="analysis-page__card-copy">
          Upload a sample file that includes a pipeline_id column to create one or more independent
          batches from a single review flow.
        </Typography.Paragraph>
      </Card>

      {isDialogOpen ? (
        <AnalysisTriggerDialog mode="multi" onCancel={() => setIsDialogOpen(false)} open={isDialogOpen} />
      ) : null}
    </div>
  );
}

export default AnalysisPage;

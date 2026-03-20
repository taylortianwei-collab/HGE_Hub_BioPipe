import { Card, Tabs, Typography } from 'antd';
import { useMemo } from 'react';
import { getAuthUser } from '../../stores/auth';
import AuditLogTab from './AuditLogTab';
import BarcodeHelperTab from './BarcodeHelperTab';
import ExpressionMergeTab from './ExpressionMergeTab';
import LimsConfigTab from './LimsConfigTab';
import MonitorSettingsTab from './MonitorSettingsTab';
import UsersTab from './UsersTab';
import VcfMergeTab from './VcfMergeTab';
import './ToolsPage.css';

function ToolsPage() {
  const currentUser = useMemo(() => getAuthUser(), []);
  const isSuperuser = Boolean(currentUser?.is_superuser);

  const tabItems = [
    ...(isSuperuser
      ? [
          {
            children: <UsersTab currentUserId={currentUser?.id} />,
            key: 'users',
            label: 'Users',
          },
        ]
      : []),
    {
      children: <AuditLogTab />,
      key: 'audit-log',
      label: 'Audit Log',
    },
    {
      children: <MonitorSettingsTab />,
      key: 'monitor-settings',
      label: 'Monitor Settings',
    },
    {
      children: <BarcodeHelperTab />,
      key: 'tsv-barcode-helper',
      label: 'TSV Barcode Helper',
    },
    {
      children: <ExpressionMergeTab />,
      key: 'expression-merge',
      label: 'Expression Merge',
    },
    {
      children: <VcfMergeTab />,
      key: 'vcf-merge',
      label: 'VCF Merge',
    },
    {
      children: <LimsConfigTab isSuperuser={isSuperuser} />,
      key: 'lims-config',
      label: 'LIMS Config',
    },
  ];

  return (
    <div className="tools-page">
      <section className="tools-page__hero">
        <div className="tools-page__hero-copy">
          <Typography.Title className="tools-page__hero-title" level={2}>
            Utility Tools
          </Typography.Title>
          <Typography.Paragraph>
            Centralize operational helpers for user administration, audit review, monitor preferences,
            manifest generation, file merges, and LIMS connection setup.
          </Typography.Paragraph>
        </div>

        <div className="tools-page__hero-stats">
          <div className="tools-page__stat-pill">
            <Typography.Text type="secondary">Available tabs</Typography.Text>
            <Typography.Title level={4}>{tabItems.length}</Typography.Title>
          </div>
          <div className="tools-page__stat-pill">
            <Typography.Text type="secondary">Access level</Typography.Text>
            <Typography.Title level={4}>{isSuperuser ? 'Superuser' : 'Standard user'}</Typography.Title>
          </div>
        </div>
      </section>

      <Card className="tools-page__tabs-card">
        <Tabs defaultActiveKey={isSuperuser ? 'users' : 'audit-log'} items={tabItems} />
      </Card>
    </div>
  );
}

export default ToolsPage;

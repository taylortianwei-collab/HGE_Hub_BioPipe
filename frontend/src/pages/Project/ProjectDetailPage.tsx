import { CloseCircleOutlined, DeleteOutlined, SearchOutlined, SendOutlined } from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  App,
  Alert,
  Button,
  Card,
  Empty,
  Form,
  Input,
  Space,
  Table,
  Tag,
  Typography,
  type TableColumnsType,
} from 'antd';
import { AxiosError } from 'axios';
import { useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  attachProjectSample,
  closeProject,
  detachProjectSample,
  getProject,
  PROJECTS_QUERY_KEY,
  projectDetailQueryKey,
  type ProjectDeliveryItem,
  type ProjectDeliveryStartResponse,
  type ProjectDetailItem,
  type ProjectListItem,
  type ProjectSampleAssociation,
  type ProjectStatus,
} from '../../api/project';
import ProjectDeliveryDialog from './ProjectDeliveryDialog';
import './ProjectPage.css';

type ProjectDetailPageProps = {
  projectId?: number;
};

type AttachSampleFormValues = {
  sample_id: string;
  batch_id?: string;
};

type ProjectSampleRow = ProjectSampleAssociation & {
  key: string;
};

type ProjectDeliveryRow = ProjectDeliveryItem & {
  key: string;
};

const projectStatusLabels: Record<ProjectStatus, string> = {
  active: 'Active',
  closed: 'Closed',
  delivered: 'Delivered',
};

const dateTimeFormatter = new Intl.DateTimeFormat('en', {
  dateStyle: 'medium',
  timeStyle: 'short',
});

function formatDateTime(value: string | null | undefined) {
  if (!value) {
    return '—';
  }

  const parsed = new Date(value);

  if (Number.isNaN(parsed.getTime())) {
    return '—';
  }

  return dateTimeFormatter.format(parsed);
}

function getErrorMessage(error: unknown, fallback: string) {
  if (error instanceof AxiosError) {
    const data = error.response?.data as Record<string, string[] | string> | undefined;

    if (typeof data?.detail === 'string') {
      return data.detail;
    }

    if (Array.isArray(data?.sample_id) && data.sample_id[0]) {
      return data.sample_id[0];
    }
  }

  return fallback;
}

function getProjectStatusClass(status: ProjectStatus) {
  if (status === 'closed') {
    return 'project-status-tag--closed';
  }

  if (status === 'delivered') {
    return 'project-status-tag--delivered';
  }

  return 'project-status-tag--active';
}

function getDeliveryStatusClass(status: ProjectDeliveryItem['status']) {
  if (status === 'failed') {
    return 'project-delivery-tag--failed';
  }

  if (status === 'completed') {
    return 'project-delivery-tag--completed';
  }

  if (status === 'pending') {
    return 'project-delivery-tag--pending';
  }

  return 'project-delivery-tag--in-progress';
}

function ProjectDetailPage({ projectId }: ProjectDetailPageProps) {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const [attachForm] = Form.useForm<AttachSampleFormValues>();
  const [searchForm] = Form.useForm<{ search: string }>();
  const [isDeliveryDialogOpen, setIsDeliveryDialogOpen] = useState(false);
  const routeParams = useParams<{ id: string }>();

  const resolvedProjectId = useMemo(() => {
    if (typeof projectId === 'number') {
      return projectId;
    }

    const routeProjectId = Number(routeParams.id);

    return Number.isFinite(routeProjectId) ? routeProjectId : null;
  }, [projectId, routeParams.id]);

  const projectQuery = useQuery({
    queryKey: resolvedProjectId ? projectDetailQueryKey(resolvedProjectId) : ['projects', 'detail', 'missing'],
    queryFn: () => getProject(resolvedProjectId as number),
    enabled: resolvedProjectId !== null,
  });

  const currentProject = projectQuery.data ?? null;
  const sampleSearchValue = Form.useWatch('search', searchForm) ?? '';
  const isClosed = currentProject?.status === 'closed';

  const updateProjectCaches = (projectUpdater: (project: ProjectDetailItem) => ProjectDetailItem) => {
    if (!resolvedProjectId || !currentProject) {
      return;
    }

    const updatedProject = projectUpdater(currentProject);

    queryClient.setQueryData<ProjectDetailItem>(projectDetailQueryKey(resolvedProjectId), updatedProject);

    queryClient.setQueriesData({ queryKey: PROJECTS_QUERY_KEY }, (current) => {
      if (!current || typeof current !== 'object' || !('results' in current)) {
        return current;
      }

      const paginated = current as { results: ProjectListItem[] };

      return {
        ...paginated,
        results: paginated.results.map((project) =>
          project.id === resolvedProjectId
            ? {
                ...project,
                batch_count: updatedProject.batch_count,
                closed_at: updatedProject.closed_at,
                created_at: updatedProject.created_at,
                created_by_email: updatedProject.created_by_email,
                delivered_at: updatedProject.delivered_at,
                description: updatedProject.description,
                name: updatedProject.name,
                sample_count: updatedProject.sample_count,
                status: updatedProject.status,
              }
            : project,
        ),
      };
    });
  };

  const attachMutation = useMutation({
    mutationFn: (values: AttachSampleFormValues) =>
      attachProjectSample(resolvedProjectId as number, {
        sample_id: values.sample_id.trim(),
        batch_id: values.batch_id?.trim() || undefined,
      }),
    onSuccess: (sample) => {
      message.success(`Sample ${sample.sample_id} attached successfully.`);
      attachForm.resetFields();
      updateProjectCaches((project) => ({
        ...project,
        sample_count: project.sample_count + 1,
        samples: [sample, ...project.samples],
      }));
    },
  });

  const detachMutation = useMutation({
    mutationFn: (sampleId: string) => detachProjectSample(resolvedProjectId as number, sampleId),
    onSuccess: (_value, sampleId) => {
      message.success(`Sample ${sampleId} removed from the project.`);
      updateProjectCaches((project) => ({
        ...project,
        sample_count: Math.max(0, project.sample_count - 1),
        samples: project.samples.filter((sample) => sample.sample_id !== sampleId),
      }));
    },
  });

  const closeMutation = useMutation({
    mutationFn: () => closeProject(resolvedProjectId as number),
    onSuccess: (response) => {
      message.success('Project closed successfully.');
      updateProjectCaches((project) => ({
        ...project,
        status: response.status,
        closed_at: response.closed_at,
      }));
    },
  });

  const handleDeliverySuccess = (delivery: ProjectDeliveryStartResponse) => {
    updateProjectCaches((project) => ({
      ...project,
      delivered_at: delivery.initiated_at,
      status: 'delivered',
      deliveries: [
        {
          ...delivery,
          completed_at: null,
          error_message: '',
          progress_percentage: 0,
          total_files: 0,
          transferred_files: 0,
          total_size_bytes: 0,
        },
        ...project.deliveries,
      ],
    }));
  };

  const filteredSamples = useMemo(() => {
    const normalizedSearch = sampleSearchValue.trim().toLowerCase();

    if (!normalizedSearch || !currentProject) {
      return currentProject?.samples ?? [];
    }

    return currentProject.samples.filter((sample) => {
      const haystack = `${sample.sample_id} ${sample.batch_id}`.toLowerCase();
      return haystack.includes(normalizedSearch);
    });
  }, [currentProject, sampleSearchValue]);

  const sampleColumns: TableColumnsType<ProjectSampleRow> = [
    {
      title: 'Sample ID',
      dataIndex: 'sample_id',
      key: 'sample_id',
      render: (value: string) => <Typography.Text strong>{value}</Typography.Text>,
    },
    {
      title: 'Batch ID',
      dataIndex: 'batch_id',
      key: 'batch_id',
      render: (value: string) => value || '—',
    },
    {
      title: 'Added',
      dataIndex: 'added_at',
      key: 'added_at',
      render: (value: string) => formatDateTime(value),
    },
    {
      title: 'Action',
      key: 'action',
      render: (_value, row) => (
        <Button
          aria-label={`Remove sample ${row.sample_id}`}
          danger
          disabled={isClosed}
          icon={<DeleteOutlined />}
          loading={detachMutation.isPending}
          onClick={() => detachMutation.mutate(row.sample_id)}
          type="text"
        >
          Remove
        </Button>
      ),
    },
  ];

  const deliveryColumns: TableColumnsType<ProjectDeliveryRow> = [
    {
      title: 'Type',
      dataIndex: 'delivery_type',
      key: 'delivery_type',
      render: (value: string) => value.replace(/_/g, ' '),
    },
    {
      title: 'Destination',
      dataIndex: 'destination',
      key: 'destination',
      render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (value: ProjectDeliveryItem['status']) => (
        <Tag className={`project-delivery-tag ${getDeliveryStatusClass(value)}`}>{value.replace(/_/g, ' ')}</Tag>
      ),
    },
    {
      title: 'Progress',
      dataIndex: 'progress_percentage',
      key: 'progress_percentage',
      render: (value: number) => `${value}%`,
    },
    {
      title: 'Started',
      dataIndex: 'initiated_at',
      key: 'initiated_at',
      render: (value: string) => formatDateTime(value),
    },
  ];

  if (resolvedProjectId === null) {
    return <Alert message="Project detail is unavailable until a project id is provided." type="warning" showIcon />;
  }

  if (projectQuery.isLoading) {
    return <Card className="project-detail-page__section-card" loading />;
  }

  if (projectQuery.isError || !currentProject) {
    return (
      <Alert
        message={getErrorMessage(projectQuery.error, 'Unable to load this project right now.')}
        showIcon
        type="error"
      />
    );
  }

  return (
    <div className="project-detail-page__drawer-shell">
      <div className="project-detail-page">
        <div className="project-detail-page__hero">
          <div className="project-detail-page__hero-copy">
            <Space size="middle" wrap>
              <Typography.Title className="project-detail-page__heading" level={2}>
                {currentProject.name}
              </Typography.Title>
              <Tag className={`project-status-tag ${getProjectStatusClass(currentProject.status)}`}>
                {projectStatusLabels[currentProject.status]}
              </Tag>
            </Space>

            <Typography.Paragraph className="project-detail-page__description">
              {currentProject.description || 'No project description has been added yet.'}
            </Typography.Paragraph>
          </div>

          <div className="project-detail-page__hero-actions">
            {isDeliveryDialogOpen ? (
              <ProjectDeliveryDialog
                onCancel={() => setIsDeliveryDialogOpen(false)}
                onSuccess={handleDeliverySuccess}
                open
                project={currentProject}
              />
            ) : null}

            <Button
              disabled={currentProject.status !== 'active'}
              icon={<SendOutlined />}
              onClick={() => setIsDeliveryDialogOpen(true)}
            >
              Deliver project
            </Button>
            <Button
              danger
              disabled={currentProject.status !== 'active'}
              icon={<CloseCircleOutlined />}
              loading={closeMutation.isPending}
              onClick={() => closeMutation.mutate()}
            >
              Close project
            </Button>
          </div>
        </div>

        <div className="project-detail-page__meta-grid">
          <Card className="project-detail-page__meta-card">
            <Typography.Text type="secondary">Samples linked</Typography.Text>
            <Typography.Title className="project-detail-page__meta-value" level={3}>
              {currentProject.sample_count}
            </Typography.Title>
          </Card>

          <Card className="project-detail-page__meta-card">
            <Typography.Text type="secondary">Batches linked</Typography.Text>
            <Typography.Title className="project-detail-page__meta-value" level={3}>
              {currentProject.batch_count}
            </Typography.Title>
          </Card>

          <Card className="project-detail-page__meta-card">
            <Typography.Text type="secondary">Created by</Typography.Text>
            <Typography.Title className="project-detail-page__meta-value" level={5}>
              {currentProject.created_by_email || '—'}
            </Typography.Title>
          </Card>

          <Card className="project-detail-page__meta-card">
            <Typography.Text type="secondary">Created</Typography.Text>
            <Typography.Title className="project-detail-page__meta-value" level={5}>
              {formatDateTime(currentProject.created_at)}
            </Typography.Title>
          </Card>
        </div>

        <Card className="project-detail-page__section-card">
          <div className="project-detail-page__section-header">
            <div>
              <Typography.Title level={4}>Sample associations</Typography.Title>
              <Typography.Paragraph className="project-detail-page__section-copy">
                Search current associations, then add or remove samples by sample ID and optional batch ID.
              </Typography.Paragraph>
            </div>
          </div>

          <Form<AttachSampleFormValues>
            className="project-detail-page__attach-form"
            form={attachForm}
            layout="vertical"
            onFinish={(values) => attachMutation.mutate(values)}
            requiredMark={false}
          >
            <Form.Item
              label="Sample ID"
              name="sample_id"
              rules={[{ required: true, message: 'Please enter a sample ID.' }]}
            >
              <Input disabled={isClosed} placeholder="S-00042" />
            </Form.Item>

            <Form.Item label="Batch ID" name="batch_id">
              <Input disabled={isClosed} placeholder="Optional batch disambiguator" />
            </Form.Item>

            <Form.Item label=" ">
              <Button disabled={isClosed} htmlType="submit" loading={attachMutation.isPending} type="primary">
                Add sample
              </Button>
            </Form.Item>
          </Form>

          {attachMutation.isError ? (
            <Alert
              message={getErrorMessage(attachMutation.error, 'Unable to attach this sample.')}
              showIcon
              type="error"
            />
          ) : null}

          {detachMutation.isError ? (
            <Alert
              message={getErrorMessage(detachMutation.error, 'Unable to remove this sample.')}
              showIcon
              type="error"
            />
          ) : null}

          <div className="project-detail-page__sample-toolbar">
            <Form form={searchForm} layout="vertical" requiredMark={false} style={{ width: '100%' }}>
              <Form.Item label="Search linked samples" name="search">
                <Input
                  allowClear
                  className="project-detail-page__samples-search"
                  placeholder="Search by sample or batch ID"
                  prefix={<SearchOutlined />}
                />
              </Form.Item>
            </Form>
          </div>

          <Table<ProjectSampleRow>
            columns={sampleColumns}
            dataSource={filteredSamples.map((sample) => ({ ...sample, key: `${sample.sample_id}-${sample.batch_id}` }))}
            locale={{
              emptyText: <Empty description="No samples linked to this project yet." image={Empty.PRESENTED_IMAGE_SIMPLE} />,
            }}
            pagination={false}
            rowKey="key"
          />
        </Card>

        <Card className="project-detail-page__section-card">
          <div className="project-detail-page__section-header">
            <div>
              <Typography.Title level={4}>Delivery activity</Typography.Title>
              <Typography.Paragraph className="project-detail-page__section-copy">
                Track each delivery request and its current transfer state.
              </Typography.Paragraph>
            </div>
          </div>

          <Table<ProjectDeliveryRow>
            columns={deliveryColumns}
            dataSource={currentProject.deliveries.map((delivery) => ({ ...delivery, key: String(delivery.id) }))}
            locale={{
              emptyText: <Empty description="No delivery activity yet." image={Empty.PRESENTED_IMAGE_SIMPLE} />,
            }}
            pagination={false}
            rowKey="key"
            scroll={{ x: true }}
          />
        </Card>
      </div>
    </div>
  );
}

export default ProjectDetailPage;

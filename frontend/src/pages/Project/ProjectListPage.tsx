import {
  CloseCircleOutlined,
  DeleteOutlined,
  EditOutlined,
  EyeOutlined,
  PlusOutlined,
  SearchOutlined,
  SendOutlined,
} from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  App,
  Alert,
  Button,
  Card,
  Drawer,
  Empty,
  Input,
  Popconfirm,
  Space,
  Table,
  Tag,
  Typography,
  type TableColumnsType,
} from 'antd';
import { AxiosError } from 'axios';
import { useMemo, useState } from 'react';
import {
  closeProject,
  deleteProject,
  PROJECTS_QUERY_KEY,
  projectDetailQueryKey,
  projectListQueryKey,
  type ProjectDeliveryStartResponse,
  type ProjectDetailItem,
  type ProjectListItem,
  type ProjectStatus,
  listProjects,
} from '../../api/project';
import ProjectCreateDialog from './ProjectCreateDialog';
import ProjectDeliveryDialog from './ProjectDeliveryDialog';
import ProjectDetailPage from './ProjectDetailPage';
import './ProjectPage.css';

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

function ProjectListPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const [currentPage, setCurrentPage] = useState(1);
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const [searchValue, setSearchValue] = useState('');
  const [submittedSearch, setSubmittedSearch] = useState('');
  const [selectedProject, setSelectedProject] = useState<ProjectListItem | null>(null);
  const [projectForEditor, setProjectForEditor] = useState<ProjectListItem | null>(null);
  const [projectForDelivery, setProjectForDelivery] = useState<ProjectListItem | null>(null);
  const [detailProjectId, setDetailProjectId] = useState<number | null>(null);

  const projectQuery = useQuery({
    queryKey: projectListQueryKey({ ordering: '-created_at', page: currentPage, search: submittedSearch }),
    queryFn: () =>
      listProjects({
        ordering: '-created_at',
        page: currentPage,
        search: submittedSearch,
      }),
  });

  const deleteMutation = useMutation({
    mutationFn: (project: ProjectListItem) => deleteProject(project.id),
    onSuccess: (_response, project) => {
      message.success(`Project ${project.name} deleted successfully.`);
      queryClient.setQueriesData({ queryKey: PROJECTS_QUERY_KEY }, (current) => {
        if (!current || typeof current !== 'object' || !('results' in current)) {
          return current;
        }

        const paginated = current as { count: number; results: ProjectListItem[] };

        return {
          ...paginated,
          count: Math.max(0, paginated.count - 1),
          results: paginated.results.filter((item) => item.id !== project.id),
        };
      });
    },
  });

  const closeMutation = useMutation({
    mutationFn: (project: ProjectListItem) => closeProject(project.id),
    onSuccess: (response, project) => {
      message.success(`Project ${project.name} closed successfully.`);

      queryClient.setQueriesData({ queryKey: PROJECTS_QUERY_KEY }, (current) => {
        if (!current || typeof current !== 'object' || !('results' in current)) {
          return current;
        }

        const paginated = current as { results: ProjectListItem[] };

        return {
          ...paginated,
          results: paginated.results.map((item) =>
            item.id === project.id
              ? {
                  ...item,
                  closed_at: response.closed_at,
                  status: response.status,
                }
              : item,
          ),
        };
      });

      queryClient.setQueryData<ProjectDetailItem>(projectDetailQueryKey(project.id), (current) =>
        current
          ? {
              ...current,
              closed_at: response.closed_at,
              status: response.status,
            }
          : current,
      );
    },
  });

  const projectMetrics = useMemo(() => {
    const results = projectQuery.data?.results ?? [];

    return {
      active: results.filter((project) => project.status === 'active').length,
      delivered: results.filter((project) => project.status === 'delivered').length,
      linkedSamples: results.reduce((total, project) => total + project.sample_count, 0),
    };
  }, [projectQuery.data?.results]);

  const handleDeliverySuccess = (delivery: ProjectDeliveryStartResponse) => {
    if (!projectForDelivery) {
      return;
    }

    queryClient.setQueriesData({ queryKey: PROJECTS_QUERY_KEY }, (current) => {
      if (!current || typeof current !== 'object' || !('results' in current)) {
        return current;
      }

      const paginated = current as { results: ProjectListItem[] };

      return {
        ...paginated,
        results: paginated.results.map((item) =>
          item.id === projectForDelivery.id
            ? {
                ...item,
                delivered_at: delivery.initiated_at,
                status: 'delivered',
              }
            : item,
        ),
      };
    });

    queryClient.setQueryData<ProjectDetailItem>(projectDetailQueryKey(projectForDelivery.id), (current) =>
      current
        ? {
            ...current,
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
              ...current.deliveries,
            ],
          }
        : current,
    );
  };

  const columns: TableColumnsType<ProjectListItem> = [
    {
      title: 'Name',
      dataIndex: 'name',
      key: 'name',
      render: (_value, project) => (
        <Button
          aria-label={`Open ${project.name} details`}
          className="project-table__link"
          onClick={() => {
            setSelectedProject(project);
            setDetailProjectId(project.id);
          }}
          type="link"
        >
          {project.name}
        </Button>
      ),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (value: ProjectStatus) => (
        <Tag className={`project-status-tag ${getProjectStatusClass(value)}`}>{projectStatusLabels[value]}</Tag>
      ),
    },
    {
      title: 'Samples',
      dataIndex: 'sample_count',
      key: 'sample_count',
    },
    {
      title: 'Created by',
      dataIndex: 'created_by_email',
      key: 'created_by_email',
      render: (value: string) => value || '—',
    },
    {
      title: 'Created',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (value: string) => formatDateTime(value),
    },
    {
      title: 'Closed',
      dataIndex: 'closed_at',
      key: 'closed_at',
      render: (value: string | null) => formatDateTime(value),
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_value, project) => (
        <Space className="project-table__actions" size="small" wrap>
          <Button
            aria-label={`Open ${project.name} details`}
            icon={<EyeOutlined />}
            onClick={() => {
              setSelectedProject(project);
              setDetailProjectId(project.id);
            }}
            type="text"
          >
            Open
          </Button>

          <Button
            aria-label={`Edit project ${project.name}`}
            disabled={project.status !== 'active'}
            icon={<EditOutlined />}
            onClick={() => setProjectForEditor(project)}
            type="text"
          >
            Edit
          </Button>

          <Button
            aria-label={`Close project ${project.name}`}
            danger
            disabled={project.status !== 'active'}
            icon={<CloseCircleOutlined />}
            loading={closeMutation.isPending}
            onClick={() => closeMutation.mutate(project)}
            type="text"
          >
            Close
          </Button>

          <Button
            aria-label={`Deliver project ${project.name}`}
            disabled={project.status !== 'active'}
            icon={<SendOutlined />}
            onClick={() => setProjectForDelivery(project)}
            type="text"
          >
            Deliver
          </Button>

          <Popconfirm
            cancelText="Cancel"
            description="This removes the project record and its project-level associations."
            okText="Delete"
            onConfirm={() => deleteMutation.mutate(project)}
            title="Delete this project?"
          >
            <Button
              aria-label={`Delete project ${project.name}`}
              danger
              disabled={project.status !== 'active'}
              icon={<DeleteOutlined />}
              loading={deleteMutation.isPending}
              type="text"
            >
              Delete
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div className="project-page">
      <div className="project-page__hero">
        <div className="project-page__hero-copy">
          <Typography.Title className="project-page__heading" level={2}>
            Project Management
          </Typography.Title>
          <Typography.Paragraph className="project-page__subtitle">
            Create delivery-ready projects, keep sample associations tidy, and move each study from
            intake to handoff with a calmer operational rhythm.
          </Typography.Paragraph>
        </div>

        <div className="project-page__hero-actions">
          <Button
            className="project-page__hero-button"
            icon={<PlusOutlined />}
            onClick={() => {
              setProjectForEditor(null);
              setIsCreateDialogOpen(true);
            }}
            type="primary"
          >
            New project
          </Button>
        </div>
      </div>

      <div className="project-page__summary-grid">
        <Card className="project-page__summary-card">
          <Typography.Text type="secondary">Visible projects</Typography.Text>
          <Typography.Title className="project-page__summary-value" level={3}>
            {projectQuery.data?.count ?? 0}
          </Typography.Title>
        </Card>

        <Card className="project-page__summary-card">
          <Typography.Text type="secondary">Active on screen</Typography.Text>
          <Typography.Title className="project-page__summary-value" level={3}>
            {projectMetrics.active}
          </Typography.Title>
        </Card>

        <Card className="project-page__summary-card">
          <Typography.Text type="secondary">Delivered on screen</Typography.Text>
          <Typography.Title className="project-page__summary-value" level={3}>
            {projectMetrics.delivered}
          </Typography.Title>
        </Card>

        <Card className="project-page__summary-card">
          <Typography.Text type="secondary">Linked samples on screen</Typography.Text>
          <Typography.Title className="project-page__summary-value" level={3}>
            {projectMetrics.linkedSamples}
          </Typography.Title>
        </Card>
      </div>

      {projectQuery.isError ? (
        <Alert
          message={getErrorMessage(projectQuery.error, 'Unable to load the project list.')}
          showIcon
          type="error"
        />
      ) : null}

      <Card className="project-page__table-card">
        <div className="project-page__toolbar">
          <div>
            <Typography.Title level={4}>Portfolio overview</Typography.Title>
            <Typography.Paragraph className="project-page__toolbar-copy">
              Search projects, inspect status tags, and open the detail workspace without waiting for
              route wiring.
            </Typography.Paragraph>
          </div>

          <Input
            allowClear
            className="project-page__search"
            onChange={(event) => setSearchValue(event.target.value)}
            onPressEnter={() => {
              setCurrentPage(1);
              setSubmittedSearch(searchValue.trim());
            }}
            placeholder="Search projects by name"
            prefix={<SearchOutlined />}
            suffix={
              <Button
                onClick={() => {
                  setCurrentPage(1);
                  setSubmittedSearch(searchValue.trim());
                }}
                size="small"
                type="text"
              >
                Search
              </Button>
            }
            value={searchValue}
          />
        </div>

        <Table<ProjectListItem>
          columns={columns}
          dataSource={projectQuery.data?.results ?? []}
          locale={{
            emptyText: (
              <Empty
                description={
                  submittedSearch ? 'No projects match this search yet.' : 'No projects have been created yet.'
                }
                image={Empty.PRESENTED_IMAGE_SIMPLE}
              />
            ),
          }}
          loading={projectQuery.isLoading}
          pagination={{
            current: currentPage,
            onChange: (page) => setCurrentPage(page),
            pageSize: 20,
            showSizeChanger: false,
            total: projectQuery.data?.count,
          }}
          rowKey="id"
          scroll={{ x: true }}
        />
      </Card>

      {isCreateDialogOpen || projectForEditor ? (
        <ProjectCreateDialog
          onCancel={() => {
            setIsCreateDialogOpen(false);
            setProjectForEditor(null);
          }}
          onSuccess={() => {
            void queryClient.invalidateQueries({ queryKey: PROJECTS_QUERY_KEY });
          }}
          open
          project={projectForEditor}
        />
      ) : null}

      {projectForDelivery ? (
        <ProjectDeliveryDialog
          onCancel={() => setProjectForDelivery(null)}
          onSuccess={handleDeliverySuccess}
          open
          project={projectForDelivery}
        />
      ) : null}

      <Drawer
        destroyOnHidden
        onClose={() => {
          setDetailProjectId(null);
          setSelectedProject(null);
        }}
        open={Boolean(detailProjectId)}
        size="large"
        title={selectedProject ? `Project detail · ${selectedProject.name}` : 'Project detail'}
      >
        {detailProjectId ? <ProjectDetailPage projectId={detailProjectId} /> : null}
      </Drawer>
    </div>
  );
}

export default ProjectListPage;

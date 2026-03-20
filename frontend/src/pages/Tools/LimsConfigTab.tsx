import { DeleteOutlined, EditOutlined, ReloadOutlined } from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  Button,
  Input,
  Popconfirm,
  Select,
  Space,
  Switch,
  Table,
  Typography,
  message,
  type AlertProps,
  type TableColumnsType,
} from 'antd';
import { useMemo, useState } from 'react';
import {
  LIMS_CONFIGS_QUERY_KEY,
  createLimsConfig,
  deleteLimsConfig,
  listLimsConfigs,
  syncAllLimsConfigs,
  syncLimsConfig,
  testLimsConfig,
  updateLimsConfig,
  type LimsConfigPayload,
  type LimsConfigRecord,
} from '../../api/lims';
import { formatDateTime, getErrorMessage } from './shared';

type LimsConfigTabProps = {
  isSuperuser: boolean;
};

type NoticeState = {
  message: string;
  type: AlertProps['type'];
};

const EMPTY_FORM: LimsConfigPayload = {
  auth_type: 'basic',
  base_url: '',
  credentials: {},
  is_active: true,
  name: '',
};

function isNotImplementedNotice(error: unknown) {
  if (error && typeof error === 'object' && 'message' in error && typeof error.message === 'string') {
    return error.message.toLowerCase().includes('not implemented');
  }

  return false;
}

function LimsConfigTab({ isSuperuser }: LimsConfigTabProps) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<LimsConfigPayload>(EMPTY_FORM);
  const [credentialsInput, setCredentialsInput] = useState('{}');
  const [editingConfigId, setEditingConfigId] = useState<number | null>(null);
  const [notice, setNotice] = useState<NoticeState | null>(null);

  const limsQuery = useQuery({
    queryKey: LIMS_CONFIGS_QUERY_KEY,
    queryFn: listLimsConfigs,
  });

  const refreshConfigs = async () => {
    await queryClient.invalidateQueries({ queryKey: LIMS_CONFIGS_QUERY_KEY });
  };

  const saveMutation = useMutation({
    mutationFn: async () => {
      let parsedCredentials: Record<string, unknown> = {};

      if (credentialsInput.trim()) {
        parsedCredentials = JSON.parse(credentialsInput) as Record<string, unknown>;
      }

      const payload = {
        ...draft,
        credentials: parsedCredentials,
      } satisfies LimsConfigPayload;

      return editingConfigId ? updateLimsConfig(editingConfigId, payload) : createLimsConfig(payload);
    },
    onSuccess: async () => {
      setNotice({
        message: editingConfigId ? 'LIMS configuration updated.' : 'LIMS configuration created.',
        type: 'success',
      });
      setDraft(EMPTY_FORM);
      setCredentialsInput('{}');
      setEditingConfigId(null);
      await refreshConfigs();
    },
    onError: (error) => {
      setNotice({ message: getErrorMessage(error, 'Unable to save the LIMS configuration.'), type: 'error' });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (configId: number) => deleteLimsConfig(configId),
    onSuccess: async () => {
      setNotice({ message: 'LIMS configuration deleted.', type: 'success' });
      await refreshConfigs();
    },
    onError: (error) => {
      setNotice({ message: getErrorMessage(error, 'Unable to delete the LIMS configuration.'), type: 'error' });
    },
  });

  const testMutation = useMutation({
    mutationFn: (configId: number) => testLimsConfig(configId),
    onSuccess: (response) => {
      setNotice({ message: response.detail, type: 'info' });
    },
    onError: (error) => {
      const nextMessage = getErrorMessage(error, 'Unable to test the selected LIMS connection.');
      setNotice({ message: nextMessage, type: isNotImplementedNotice(error) ? 'info' : 'error' });
    },
  });

  const syncMutation = useMutation({
    mutationFn: (configId: number) => syncLimsConfig(configId),
    onSuccess: (response) => {
      setNotice({ message: response.detail, type: 'info' });
    },
    onError: (error) => {
      const nextMessage = getErrorMessage(error, 'Unable to start the selected LIMS sync.');
      setNotice({ message: nextMessage, type: isNotImplementedNotice(error) ? 'info' : 'error' });
    },
  });

  const globalSyncMutation = useMutation({
    mutationFn: syncAllLimsConfigs,
    onSuccess: (response) => {
      setNotice({ message: response.detail, type: 'info' });
      message.info(response.detail);
    },
    onError: (error) => {
      const nextMessage = getErrorMessage(error, 'Unable to trigger the global LIMS sync.');
      setNotice({ message: nextMessage, type: isNotImplementedNotice(error) ? 'info' : 'error' });
    },
  });

  const columns: TableColumnsType<LimsConfigRecord> = useMemo(
    () => [
      {
        title: 'Name',
        dataIndex: 'name',
        key: 'name',
      },
      {
        title: 'Base URL',
        dataIndex: 'base_url',
        key: 'base_url',
      },
      {
        title: 'Auth type',
        dataIndex: 'auth_type',
        key: 'auth_type',
      },
      {
        title: 'Active',
        dataIndex: 'is_active',
        key: 'is_active',
        render: (isActive: boolean) => (isActive ? 'Yes' : 'No'),
      },
      {
        title: 'Created by',
        dataIndex: 'created_by_email',
        key: 'created_by_email',
      },
      {
        title: 'Created',
        dataIndex: 'created_at',
        key: 'created_at',
        render: (value: string) => formatDateTime(value),
      },
      {
        title: 'Actions',
        key: 'actions',
        render: (_value, record) => (
          <Space wrap>
            <Button
              disabled={!isSuperuser}
              icon={<EditOutlined />}
              onClick={() => {
                setDraft({
                  auth_type: record.auth_type,
                  base_url: record.base_url,
                  credentials: record.credentials,
                  is_active: record.is_active,
                  name: record.name,
                });
                setCredentialsInput(JSON.stringify(record.credentials ?? {}, null, 2));
                setEditingConfigId(record.id);
                setNotice(null);
              }}
            >
              Edit
            </Button>
            <Button loading={testMutation.isPending} onClick={() => testMutation.mutate(record.id)}>
              Test connection
            </Button>
            <Button loading={syncMutation.isPending} onClick={() => syncMutation.mutate(record.id)}>
              Sync
            </Button>
            <Popconfirm
              description="This removes the saved configuration from the LIMS registry."
              onConfirm={() => deleteMutation.mutate(record.id)}
              title="Delete this LIMS config?"
            >
              <Button danger disabled={!isSuperuser} icon={<DeleteOutlined />} loading={deleteMutation.isPending}>
                Delete
              </Button>
            </Popconfirm>
          </Space>
        ),
      },
    ],
    [deleteMutation, isSuperuser, syncMutation, testMutation],
  );

  return (
    <div className="tools-page__tab-shell">
      <div className="tools-page__tab-header">
        <div>
          <Typography.Title className="tools-page__tab-title" level={4}>
            LIMS Config
          </Typography.Title>
          <Typography.Paragraph className="tools-page__tab-copy">
            Maintain LIMS connection records, prepare credentials, and surface the current sync stub in a friendly way.
          </Typography.Paragraph>
        </div>

        <Button
          icon={<ReloadOutlined />}
          loading={globalSyncMutation.isPending}
          onClick={() => globalSyncMutation.mutate()}
        >
          Run global sync
        </Button>
      </div>

      {limsQuery.isError ? (
        <Alert title={getErrorMessage(limsQuery.error, 'Unable to load LIMS configurations.')} type="error" />
      ) : null}

      {notice ? <Alert title={notice.message} type={notice.type} /> : null}

      <div className="tools-page__panel-grid">
        <div className="tools-page__section-card">
          <Typography.Title level={5}>{editingConfigId ? 'Edit config' : 'New config'}</Typography.Title>
          {!isSuperuser ? (
            <Alert
              title="Only superusers can create, edit, or delete LIMS configurations."
              type="warning"
            />
          ) : null}

          <div className="tools-page__form-grid">
            <div>
              <Typography.Text strong>Name</Typography.Text>
              <Input
                aria-label="LIMS config name"
                onChange={(event) => setDraft((current) => ({ ...current, name: event.target.value }))}
                value={draft.name}
              />
            </div>
            <div>
              <Typography.Text strong>Base URL</Typography.Text>
              <Input
                aria-label="LIMS base URL"
                onChange={(event) => setDraft((current) => ({ ...current, base_url: event.target.value }))}
                value={draft.base_url}
              />
            </div>
            <div>
              <Typography.Text strong>Auth type</Typography.Text>
              <Select
                aria-label="LIMS auth type"
                className="tools-page__full-width"
                onChange={(value: string) => setDraft((current) => ({ ...current, auth_type: value }))}
                options={[
                  { label: 'Basic', value: 'basic' },
                  { label: 'Bearer', value: 'bearer' },
                  { label: 'API key', value: 'api_key' },
                ]}
                value={draft.auth_type}
              />
            </div>
            <div>
              <Typography.Text strong>Credentials JSON</Typography.Text>
              <Input.TextArea
                aria-label="LIMS credentials JSON"
                onChange={(event) => setCredentialsInput(event.target.value)}
                rows={4}
                value={credentialsInput}
              />
            </div>
            <div>
              <Typography.Text strong>Active</Typography.Text>
              <div className="tools-page__switch-row">
                <Switch
                  checked={draft.is_active}
                  checkedChildren="Enabled"
                  onChange={(checked) => setDraft((current) => ({ ...current, is_active: checked }))}
                  unCheckedChildren="Disabled"
                />
              </div>
            </div>
          </div>

          <Space wrap>
            <Button disabled={!isSuperuser} loading={saveMutation.isPending} onClick={() => saveMutation.mutate()} type="primary">
              {editingConfigId ? 'Save changes' : 'Create config'}
            </Button>
            <Button
              onClick={() => {
                setDraft(EMPTY_FORM);
                setCredentialsInput('{}');
                setEditingConfigId(null);
                setNotice(null);
              }}
            >
              Reset
            </Button>
          </Space>
        </div>

        <div className="tools-page__section-card">
          <Typography.Title level={5}>Saved configurations</Typography.Title>
          <Table<LimsConfigRecord>
            columns={columns}
            dataSource={limsQuery.data ?? []}
            loading={limsQuery.isLoading}
            pagination={false}
            rowKey="id"
            scroll={{ x: 960 }}
          />
        </div>
      </div>
    </div>
  );
}

export default LimsConfigTab;

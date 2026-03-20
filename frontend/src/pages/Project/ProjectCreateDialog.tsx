import { useMutation } from '@tanstack/react-query';
import { App, Alert, Form, Input, Modal } from 'antd';
import { AxiosError } from 'axios';
import { useEffect } from 'react';
import {
  createProject,
  type ProjectListItem,
  updateProject,
  type ProjectUpsertPayload,
} from '../../api/project';

type ProjectCreateDialogProps = {
  open: boolean;
  project?: ProjectListItem | null;
  onCancel: () => void;
  onSuccess: () => void;
};

type ProjectFormValues = {
  name: string;
  description: string;
};

function getErrorMessage(error: unknown, fallback: string) {
  if (error instanceof AxiosError) {
    const data = error.response?.data as Record<string, string[] | string> | undefined;

    if (typeof data?.detail === 'string') {
      return data.detail;
    }

    if (Array.isArray(data?.name) && data.name[0]) {
      return data.name[0];
    }

    if (typeof data?.name === 'string') {
      return data.name;
    }
  }

  return fallback;
}

function ProjectCreateDialog({ open, project, onCancel, onSuccess }: ProjectCreateDialogProps) {
  const { message } = App.useApp();
  const [form] = Form.useForm<ProjectFormValues>();
  const isEditMode = Boolean(project);

  const projectMutation = useMutation({
    mutationFn: (values: ProjectUpsertPayload) =>
      project ? updateProject(project.id, values) : createProject(values),
    onSuccess: () => {
      message.success(isEditMode ? 'Project updated successfully.' : 'Project created successfully.');
      form.resetFields();
      onSuccess();
      onCancel();
    },
  });

  useEffect(() => {
    if (!open) {
      form.resetFields();
      projectMutation.reset();
      return;
    }

    form.setFieldsValue({
      name: project?.name ?? '',
      description: project?.description ?? '',
    });
  }, [form, open, project, projectMutation]);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    projectMutation.mutate({
      name: values.name.trim(),
      description: values.description.trim(),
    });
  };

  return (
    <Modal
      destroyOnHidden
      open={open}
      title={isEditMode ? 'Edit project' : 'Create project'}
      okText={isEditMode ? 'Save changes' : 'Create project'}
      cancelText="Cancel"
      onCancel={onCancel}
      onOk={() => void handleSubmit()}
      okButtonProps={{ loading: projectMutation.isPending }}
      cancelButtonProps={{ disabled: projectMutation.isPending }}
    >
      <Form<ProjectFormValues> form={form} layout="vertical" preserve={false} requiredMark={false}>
        <Form.Item
          label="Project name"
          name="name"
          rules={[{ required: true, message: 'Please enter a project name.' }]}
        >
          <Input maxLength={255} placeholder="Metagenomics Q2 Cohort" />
        </Form.Item>

        <Form.Item label="Description" name="description">
          <Input.TextArea
            maxLength={2000}
            placeholder="Capture the scope, collaborators, or delivery context for this project."
            rows={5}
          />
        </Form.Item>

        {projectMutation.isError ? (
          <Alert
            showIcon
            message={getErrorMessage(
              projectMutation.error,
              isEditMode ? 'Unable to update this project.' : 'Unable to create this project.',
            )}
            type="error"
          />
        ) : null}
      </Form>
    </Modal>
  );
}

export default ProjectCreateDialog;

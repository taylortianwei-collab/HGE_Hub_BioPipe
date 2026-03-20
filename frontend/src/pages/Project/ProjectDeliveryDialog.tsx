import { useMutation } from '@tanstack/react-query';
import { App, Alert, Form, Input, Modal, Select } from 'antd';
import { AxiosError } from 'axios';
import { useEffect } from 'react';
import {
  deliverProject,
  type ProjectDeliveryPayload,
  type ProjectDeliveryStartResponse,
  type ProjectListItem,
} from '../../api/project';

type ProjectDeliveryDialogProps = {
  open: boolean;
  project: ProjectListItem | null;
  onCancel: () => void;
  onSuccess: (delivery: ProjectDeliveryStartResponse) => void;
};

type ProjectDeliveryFormValues = {
  delivery_type: 'external_storage' | 'email';
  destination: string;
  include_patterns: string;
  exclude_patterns: string;
};

function getErrorMessage(error: unknown) {
  if (error instanceof AxiosError) {
    const data = error.response?.data as Record<string, string[] | string> | undefined;

    if (typeof data?.detail === 'string') {
      return data.detail;
    }

    if (Array.isArray(data?.destination) && data.destination[0]) {
      return data.destination[0];
    }
  }

  return 'Unable to start the delivery workflow.';
}

function splitPatterns(value: string) {
  return value
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean);
}

function ProjectDeliveryDialog({ open, project, onCancel, onSuccess }: ProjectDeliveryDialogProps) {
  const { message } = App.useApp();
  const [form] = Form.useForm<ProjectDeliveryFormValues>();

  const deliveryMutation = useMutation({
    mutationFn: (values: ProjectDeliveryPayload) => {
      if (!project) {
        throw new Error('Project is required before starting delivery.');
      }

      return deliverProject(project.id, values);
    },
    onSuccess: (delivery) => {
      message.success('Delivery request submitted successfully.');
      form.resetFields();
      onSuccess(delivery);
      onCancel();
    },
  });

  useEffect(() => {
    if (!open) {
      form.resetFields();
      deliveryMutation.reset();
      return;
    }

    form.setFieldsValue({
      delivery_type: 'external_storage',
      destination: '',
      include_patterns: '',
      exclude_patterns: '',
    });
  }, [deliveryMutation, form, open, project]);

  const handleSubmit = async () => {
    const values = await form.validateFields();

    deliveryMutation.mutate({
      delivery_type: values.delivery_type,
      destination: values.destination.trim(),
      include_patterns: splitPatterns(values.include_patterns),
      exclude_patterns: splitPatterns(values.exclude_patterns),
    });
  };

  return (
    <Modal
      destroyOnHidden
      open={open}
      title="Deliver project"
      okText="Start delivery"
      cancelText="Cancel"
      onCancel={onCancel}
      onOk={() => void handleSubmit()}
      okButtonProps={{ loading: deliveryMutation.isPending }}
      cancelButtonProps={{ disabled: deliveryMutation.isPending }}
    >
      <Form<ProjectDeliveryFormValues> form={form} layout="vertical" preserve={false} requiredMark={false}>
        <Form.Item label="Delivery type" name="delivery_type" rules={[{ required: true }]}>
          <Select
            options={[
              { label: 'External storage', value: 'external_storage' },
              { label: 'Email summary', value: 'email' },
            ]}
          />
        </Form.Item>

        <Form.Item
          label="Destination"
          name="destination"
          rules={[{ required: true, message: 'Please enter a destination.' }]}
        >
          <Input placeholder="/mnt/deliveries/project-001 or user@example.com" />
        </Form.Item>

        <Form.Item label="Include patterns" name="include_patterns">
          <Input.TextArea
            placeholder="Optional. One pattern per line, for example *.html"
            rows={3}
          />
        </Form.Item>

        <Form.Item label="Exclude patterns" name="exclude_patterns">
          <Input.TextArea
            placeholder="Optional. One pattern per line, for example work/"
            rows={3}
          />
        </Form.Item>

        {deliveryMutation.isError ? <Alert showIcon message={getErrorMessage(deliveryMutation.error)} type="error" /> : null}
      </Form>
    </Modal>
  );
}

export default ProjectDeliveryDialog;

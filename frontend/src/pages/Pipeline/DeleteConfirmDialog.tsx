import { useMutation } from '@tanstack/react-query';
import { App, Alert, Modal, Typography } from 'antd';
import { AxiosError } from 'axios';
import { deletePipelineById } from '../../api/pipeline';
import type { PipelineCardItem } from '../../types/pipeline';

type DeleteConfirmDialogProps = {
  open: boolean;
  pipeline: PipelineCardItem | null;
  onCancel: () => void;
  onSuccess: () => void;
};

function getErrorMessage(error: unknown) {
  if (error instanceof AxiosError) {
    return error.response?.data?.detail ?? 'Unable to delete this pipeline.';
  }

  return 'Unable to delete this pipeline.';
}

function DeleteConfirmDialog({ open, pipeline, onCancel, onSuccess }: DeleteConfirmDialogProps) {
  const { message } = App.useApp();
  const deleteMutation = useMutation({
    mutationFn: deletePipelineById,
    onSuccess: () => {
      message.success(`Pipeline ${pipeline?.name ?? pipeline?.pipeline_id ?? ''} deleted successfully.`);
      onSuccess();
      onCancel();
    },
  });

  const handleDelete = () => {
    if (!pipeline) {
      return;
    }

    deleteMutation.mutate(pipeline.pipeline_id);
  };

  return (
    <Modal
      destroyOnHidden
      open={open}
      title="Delete pipeline"
      okText="Delete"
      cancelText="Cancel"
      onCancel={onCancel}
      onOk={handleDelete}
      okButtonProps={{ danger: true, loading: deleteMutation.isPending }}
      cancelButtonProps={{ disabled: deleteMutation.isPending }}
    >
      <div className="pipeline-dialog__body">
        <Typography.Paragraph>
          Delete <Typography.Text strong>{pipeline?.name ?? 'this pipeline'}</Typography.Text> from the
          workspace?
        </Typography.Paragraph>

        <Typography.Paragraph type="secondary" className="pipeline-dialog__compact-paragraph">
          Pipeline ID: <Typography.Text code>{pipeline?.pipeline_id ?? '—'}</Typography.Text>
        </Typography.Paragraph>

        <Typography.Paragraph type="secondary" className="pipeline-dialog__compact-paragraph">
          This action permanently removes the pipeline definition and its stored assets.
        </Typography.Paragraph>

        {deleteMutation.isError ? (
          <Alert showIcon title={getErrorMessage(deleteMutation.error)} type="error" />
        ) : null}
      </div>
    </Modal>
  );
}

export default DeleteConfirmDialog;

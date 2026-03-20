import { InboxOutlined } from '@ant-design/icons';
import { useMutation } from '@tanstack/react-query';
import { App, Alert, Modal, Typography, Upload, type UploadFile } from 'antd';
import { AxiosError } from 'axios';
import { useState } from 'react';
import { importPipelineFile } from '../../api/pipeline';

type PipelineImportDialogProps = {
  open: boolean;
  onCancel: () => void;
  onSuccess: () => void;
};

function getErrorMessage(error: unknown) {
  if (error instanceof AxiosError) {
    return error.response?.data?.detail ?? 'Unable to import the pipeline archive.';
  }

  return 'Unable to import the pipeline archive.';
}

function isValidPipelineArchive(file: File) {
  return file.name.toLowerCase().endsWith('.tar.gz');
}

function PipelineImportDialog({ open, onCancel, onSuccess }: PipelineImportDialogProps) {
  const { message } = App.useApp();
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [validationMessage, setValidationMessage] = useState<string | null>(null);

  const importMutation = useMutation({
    mutationFn: importPipelineFile,
    onSuccess: (pipeline) => {
      message.success(`Pipeline ${pipeline.name} imported successfully.`);
      onSuccess();
      onCancel();
    },
  });

  const handleCancel = () => {
    setFileList([]);
    setValidationMessage(null);
    importMutation.reset();
    onCancel();
  };

  const handleImport = () => {
    const selectedFile = fileList[0]?.originFileObj;

    if (!selectedFile) {
      setValidationMessage('Please choose a .tar.gz archive to import.');
      return;
    }

    if (!isValidPipelineArchive(selectedFile)) {
      setValidationMessage('Only .tar.gz archives are supported for pipeline import.');
      return;
    }

    setValidationMessage(null);
    importMutation.mutate(selectedFile);
  };

  return (
    <Modal
      destroyOnHidden
      open={open}
      title="Import pipeline"
      okText="Import pipeline"
      cancelText="Cancel"
      onCancel={handleCancel}
      onOk={handleImport}
      okButtonProps={{ loading: importMutation.isPending }}
      cancelButtonProps={{ disabled: importMutation.isPending }}
    >
      <div className="pipeline-dialog__body">
        <Typography.Paragraph>
          Upload a packaged pipeline archive and BioPipe LIMS will register it for future analyses.
        </Typography.Paragraph>

        <Upload.Dragger
          accept=".tar.gz"
          beforeUpload={() => false}
          fileList={fileList}
          maxCount={1}
          multiple={false}
          onChange={({ fileList: nextFileList }) => {
            setFileList(nextFileList.slice(-1));
            setValidationMessage(null);
            importMutation.reset();
          }}
          onRemove={() => {
            setValidationMessage(null);
            importMutation.reset();
            return true;
          }}
        >
          <p className="ant-upload-drag-icon">
            <InboxOutlined />
          </p>
          <Typography.Text strong>Select a pipeline package</Typography.Text>
          <Typography.Paragraph type="secondary" className="pipeline-dialog__compact-paragraph">
            Supported format: .tar.gz
          </Typography.Paragraph>
        </Upload.Dragger>

        {validationMessage ? <Alert showIcon title={validationMessage} type="warning" /> : null}

        {importMutation.isError ? (
          <Alert showIcon title={getErrorMessage(importMutation.error)} type="error" />
        ) : null}
      </div>
    </Modal>
  );
}

export default PipelineImportDialog;

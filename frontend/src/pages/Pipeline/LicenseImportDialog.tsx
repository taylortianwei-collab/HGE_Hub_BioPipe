import { InboxOutlined } from '@ant-design/icons';
import { useMutation } from '@tanstack/react-query';
import { App, Alert, Modal, Typography, Upload, type UploadFile } from 'antd';
import { AxiosError } from 'axios';
import { useState } from 'react';
import { importLicenseFile } from '../../api/pipeline';

type LicenseImportDialogProps = {
  open: boolean;
  onCancel: () => void;
  onSuccess: () => void;
};

function getErrorMessage(error: unknown) {
  if (error instanceof AxiosError) {
    return error.response?.data?.detail ?? 'Unable to import the license file.';
  }

  return 'Unable to import the license file.';
}

function isValidLicenseFile(file: File) {
  return file.name.toLowerCase().endsWith('.lic');
}

function LicenseImportDialog({ open, onCancel, onSuccess }: LicenseImportDialogProps) {
  const { message } = App.useApp();
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [validationMessage, setValidationMessage] = useState<string | null>(null);

  const importMutation = useMutation({
    mutationFn: importLicenseFile,
    onSuccess: (response) => {
      message.success(response.detail);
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
      setValidationMessage('Please choose a .lic file to import.');
      return;
    }

    if (!isValidLicenseFile(selectedFile)) {
      setValidationMessage('Only .lic files are supported for license import.');
      return;
    }

    setValidationMessage(null);
    importMutation.mutate(selectedFile);
  };

  return (
    <Modal
      destroyOnHidden
      open={open}
      title="Import license"
      okText="Import license"
      cancelText="Cancel"
      onCancel={handleCancel}
      onOk={handleImport}
      okButtonProps={{ loading: importMutation.isPending }}
      cancelButtonProps={{ disabled: importMutation.isPending }}
    >
      <div className="pipeline-dialog__body">
        <Typography.Paragraph>
          Upload a signed license file to increase the available balance for its target pipeline.
        </Typography.Paragraph>

        <Upload.Dragger
          accept=".lic"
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
          <Typography.Text strong>Select a license file</Typography.Text>
          <Typography.Paragraph type="secondary" className="pipeline-dialog__compact-paragraph">
            Supported format: .lic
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

export default LicenseImportDialog;

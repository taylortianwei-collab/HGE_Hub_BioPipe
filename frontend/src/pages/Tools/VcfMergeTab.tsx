import { DownloadOutlined } from '@ant-design/icons';
import { useMutation } from '@tanstack/react-query';
import { Alert, Button, Space, Tag, Typography, Upload, message, type UploadFile } from 'antd';
import { useState } from 'react';
import { mergeVcfFiles } from '../../api/tools';
import { buildVcfPreviewSummary, downloadBlob, getErrorMessage, getNativeFiles, type VcfPreviewSummary } from './shared';

function VcfMergeTab() {
  const [uploadFiles, setUploadFiles] = useState<UploadFile[]>([]);
  const [summary, setSummary] = useState<VcfPreviewSummary | null>(null);
  const [downloadFile, setDownloadFile] = useState<{ blob: Blob; filename: string } | null>(null);

  const mergeMutation = useMutation({
    mutationFn: async () => {
      const files = getNativeFiles(uploadFiles);

      if (!files.length) {
        throw new Error('Upload one or more VCF files before merging.');
      }

      const nextSummary = await buildVcfPreviewSummary(files);
      const result = await mergeVcfFiles(files);

      return { nextSummary, result };
    },
    onSuccess: ({ nextSummary, result }) => {
      setSummary(nextSummary);
      setDownloadFile(result);
      message.success('VCF files merged successfully.');
    },
    onError: (error) => {
      setSummary(null);
      setDownloadFile(null);
      message.error(getErrorMessage(error, 'Unable to merge the VCF files.'));
    },
  });

  return (
    <div className="tools-page__tab-shell">
      <div className="tools-page__tab-header">
        <div>
          <Typography.Title className="tools-page__tab-title" level={4}>
            VCF Merge
          </Typography.Title>
          <Typography.Paragraph className="tools-page__tab-copy">
            Merge single-sample VCF files, confirm the resulting sample set, and download the combined variant file.
          </Typography.Paragraph>
        </div>
      </div>

      <div className="tools-page__panel-grid">
        <div className="tools-page__section-card">
          <Typography.Title level={5}>Input files</Typography.Title>
          <Upload
            accept=".vcf,.gvcf,.txt"
            beforeUpload={() => false}
            data-testid="vcf-upload"
            fileList={uploadFiles}
            multiple
            name="vcf-files"
            onChange={({ fileList }) => setUploadFiles(fileList)}
          >
            <Button>Upload VCF files</Button>
          </Upload>

          <Space wrap>
            <Button loading={mergeMutation.isPending} onClick={() => mergeMutation.mutate()} type="primary">
              Merge variants
            </Button>
            <Button
              disabled={!downloadFile}
              icon={<DownloadOutlined />}
              onClick={() => {
                if (downloadFile) {
                  downloadBlob(downloadFile.blob, downloadFile.filename);
                  message.success('Merged VCF downloaded.');
                }
              }}
            >
              Download merged VCF
            </Button>
          </Space>
        </div>

        <div className="tools-page__section-card">
          <Typography.Title level={5}>Variant summary</Typography.Title>
          {summary ? (
            <>
              <div className="tools-page__summary-grid">
                <div className="tools-page__stat-pill">
                  <Typography.Text type="secondary">Files</Typography.Text>
                  <Typography.Title level={5}>{summary.fileCount}</Typography.Title>
                </div>
                <div className="tools-page__stat-pill">
                  <Typography.Text type="secondary">Samples</Typography.Text>
                  <Typography.Title level={5}>{summary.samples.length}</Typography.Title>
                </div>
                <div className="tools-page__stat-pill">
                  <Typography.Text type="secondary">Variants</Typography.Text>
                  <Typography.Title level={5}>{summary.totalVariants}</Typography.Title>
                </div>
              </div>
              <Space size={[8, 8]} wrap>
                {summary.samples.map((sample) => (
                  <Tag key={sample}>{sample}</Tag>
                ))}
              </Space>
            </>
          ) : (
            <Alert title="Merge the uploaded VCF files to calculate sample and variant totals." type="info" />
          )}
        </div>
      </div>
    </div>
  );
}

export default VcfMergeTab;

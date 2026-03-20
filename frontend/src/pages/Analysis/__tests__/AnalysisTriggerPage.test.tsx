import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AxiosError } from 'axios';
import { vi } from 'vitest';
import * as analysisApi from '../../../api/analysis';
import type { AnalysisTriggerBatch } from '../../../types/analysis';
import { renderWithProviders } from '../../../test/test-utils';
import AnalysisTriggerDialog from '../AnalysisTriggerDialog';
import AnalysisPage from '../AnalysisPage';

vi.mock('../../../api/analysis', () => ({
  getPipelineDefaults: vi.fn(),
  previewAnalysis: vi.fn(),
  triggerAnalysis: vi.fn(),
}));

const triggerBatch: AnalysisTriggerBatch = {
  batch_id: 'DOG20260319001',
  status: 'pending',
  total_samples: 2,
  output_dir: '/tmp/run-001',
  work_sh_path: '/tmp/run-001/work.sh',
  log_path: '/tmp/run-001/run.log',
  parameters: {
    profile: 'docker',
    params: {
      threads: 8,
      memory: '16G',
    },
  },
};

const mockedGetPipelineDefaults = vi.mocked(analysisApi.getPipelineDefaults);
const mockedPreviewAnalysis = vi.mocked(analysisApi.previewAnalysis);
const mockedTriggerAnalysis = vi.mocked(analysisApi.triggerAnalysis);

function createAxiosError(detail: string, status: number) {
  const error = new AxiosError(detail);
  error.response = {
    data: { detail },
    status,
    statusText: 'Error',
    headers: {},
    config: { headers: {} as never },
  };
  return error;
}

function renderSingleDialog() {
  return renderWithProviders(
    <AnalysisTriggerDialog
      mode="single"
      onCancel={() => undefined}
      open
      pipelineId="dog_meta_v1"
      pipelineName="Dog Metagenomics"
    />,
  );
}

async function uploadSampleFile() {
  const input = document.querySelector('input[type="file"]') as HTMLInputElement | null;

  expect(input).toBeTruthy();

  const user = userEvent.setup();
  await user.upload(input as HTMLInputElement, new File(['sample-data'], 'samples.tsv', { type: 'text/plain' }));
}

describe('AnalysisTriggerPage', () => {
  beforeEach(() => {
    mockedGetPipelineDefaults.mockResolvedValue({
      parameters: {
        profile: 'docker',
        params: {
          threads: 8,
          memory: '16G',
        },
      },
    });
    mockedPreviewAnalysis.mockResolvedValue({
      parameters: {
        profile: 'docker',
        params: {
          threads: 8,
          memory: '16G',
        },
      },
      samples: [
        {
          sample_id: 'S1',
          fastq_1: 'S1_L001_R1.fastq.gz',
          fastq_2: 'S1_L001_R2.fastq.gz',
        },
      ],
    });
    mockedTriggerAnalysis.mockResolvedValue(triggerBatch);
  });

  it('opens the multi-pipeline dialog from the analysis page entry point', async () => {
    const user = userEvent.setup();
    renderWithProviders(<AnalysisPage />, { initialEntries: ['/analysis'] });

    await user.click(screen.getByRole('button', { name: /Open analysis dialog$/ }));

    expect(await screen.findByRole('dialog', { name: 'Analysis Trigger' })).toBeInTheDocument();
    expect(
      screen.getByText('Multi-pipeline mode expects the uploaded sample file to include a pipeline_id column.'),
    ).toBeInTheDocument();
  });

  it('shows upload validation before preview when no sample file is selected', async () => {
    const user = userEvent.setup();
    renderSingleDialog();

    await screen.findByRole('dialog', { name: 'Analysis Trigger' });
    await user.click(screen.getByRole('button', { name: /Preview$/ }));

    expect(await screen.findByText('Please upload a sample file before continuing.')).toBeInTheDocument();
  });

  it('loads defaults, previews samples, and lets users delete a row', async () => {
    renderSingleDialog();

    await waitFor(() => expect(mockedGetPipelineDefaults).toHaveBeenCalledWith('dog_meta_v1'));
    expect(await screen.findByDisplayValue('docker')).toBeInTheDocument();

    await uploadSampleFile();

    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Output directory'), '/tmp/run-001');
    await user.type(screen.getByLabelText('SIF path'), '/tmp/images/dog.sif');
    await user.click(screen.getByRole('button', { name: /Preview$/ }));

    await waitFor(() => expect(mockedPreviewAnalysis).toHaveBeenCalledTimes(1));

    expect(mockedPreviewAnalysis.mock.calls[0][0]).toMatchObject({
      pipeline_id: 'dog_meta_v1',
      params: {
        profile: 'docker',
        params: {
          threads: 8,
          memory: '16G',
        },
      },
    });
    expect(mockedPreviewAnalysis.mock.calls[0][0].sample_file).toBeInstanceOf(File);
    expect(await screen.findByText('Sample preview')).toBeInTheDocument();
    expect(screen.getByDisplayValue('S1_L001_R1.fastq.gz')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Delete sample S1' }));

    expect(screen.queryByDisplayValue('S1_L001_R1.fastq.gz')).not.toBeInTheDocument();
  });

  it('calls the trigger API and shows the created batch id after preview', async () => {
    renderSingleDialog();

    await waitFor(() => expect(mockedGetPipelineDefaults).toHaveBeenCalledWith('dog_meta_v1'));
    await uploadSampleFile();

    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Output directory'), '/tmp/run-001');
    await user.type(screen.getByLabelText('SIF path'), '/tmp/images/dog.sif');
    await user.click(screen.getByRole('button', { name: /Preview$/ }));

    expect(await screen.findByText('Sample preview')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Proceed$/ }));

    await waitFor(() => expect(mockedTriggerAnalysis).toHaveBeenCalledTimes(1));
    expect(mockedTriggerAnalysis.mock.calls[0][0]).toMatchObject({
      pipeline_id: 'dog_meta_v1',
      output_dir: '/tmp/run-001',
      sif_path: '/tmp/images/dog.sif',
      params: {
        profile: 'docker',
        params: {
          threads: 8,
          memory: '16G',
        },
      },
    });
    expect(mockedTriggerAnalysis.mock.calls[0][0].sample_file).toBeInstanceOf(File);
    expect(await screen.findByText('Created 1 batch successfully.')).toBeInTheDocument();
    expect(screen.getByText('DOG20260319001')).toBeInTheDocument();
  });

  it('shows the insufficient license error when trigger returns 402', async () => {
    mockedTriggerAnalysis.mockRejectedValue(
      createAxiosError('Insufficient license balance. Available: 1, required: 2.', 402),
    );

    renderSingleDialog();

    await waitFor(() => expect(mockedGetPipelineDefaults).toHaveBeenCalledWith('dog_meta_v1'));
    await uploadSampleFile();

    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Output directory'), '/tmp/run-001');
    await user.type(screen.getByLabelText('SIF path'), '/tmp/images/dog.sif');
    await user.click(screen.getByRole('button', { name: /Preview$/ }));
    expect(await screen.findByText('Sample preview')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Proceed$/ }));

    expect(
      await screen.findAllByText('Insufficient license balance. Available: 1, required: 2.'),
    ).not.toHaveLength(0);

    const dialog = screen.getByRole('dialog', { name: 'Analysis Trigger' });
    expect(within(dialog).getByText('Insufficient license balance. Available: 1, required: 2.')).toBeInTheDocument();
  });
});

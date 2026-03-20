import { Routes, Route } from 'react-router-dom';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AxiosError } from 'axios';
import { vi } from 'vitest';
import * as batchApi from '../../../api/batch';
import type { BatchDetail, BatchSample } from '../../../api/batch';
import { renderWithProviders } from '../../../test/test-utils';
import BatchDetailPage from '../BatchDetailPage';

vi.mock('../../../api/batch', () => ({
  deleteBatchSamples: vi.fn(),
  getBatchDetail: vi.fn(),
  getBatchDetailQueryKey: (batchId: string) => ['batches', 'detail', batchId],
  getBatchSamplesQueryKey: (batchId: string) => ['batches', 'samples', batchId],
  listBatchSamples: vi.fn(),
  rerunBatchSamples: vi.fn(),
}));

const primaryBatchDetail: BatchDetail = {
  batch_id: 'BT20260319001',
  pipeline_id: 'rna_qc_v1',
  pipeline_abbreviation: 'RQ',
  pipeline_name: 'RNA QC',
  created_by: 'bio@example.com',
  project_id: 14,
  project_name: 'Spring Cohort',
  status: 'running',
  output_dir: '/results/BT20260319001',
  sif_path: '/images/rna-qc.sif',
  work_sh_path: '/results/BT20260319001/work.sh',
  log_path: '/results/BT20260319001/run.log',
  parameters: { profile: 'docker' },
  pid: 1234,
  celery_task_id: 'celery-1',
  completed_samples: 1,
  failed_samples: 0,
  total_samples: 2,
  progress_percentage: 50,
  created_at: '2026-03-19T10:00:00Z',
  started_at: '2026-03-19T10:05:00Z',
  completed_at: null,
  last_heartbeat: '2026-03-19T10:20:00Z',
  run_time_seconds: 900,
};

const rerunBatchDetail: BatchDetail = {
  ...primaryBatchDetail,
  batch_id: 'RR20260319002',
  status: 'pending',
  completed_samples: 0,
  total_samples: 1,
  progress_percentage: 0,
  started_at: null,
  run_time_seconds: 0,
};

const primarySamples: BatchSample[] = [
  {
    sample_id: 'S1',
    status: 'completed',
    log_path: '/results/BT20260319001/S1.log',
    result_dir: '/results/BT20260319001/S1',
    report_path: '/results/BT20260319001/S1/report.html',
    started_at: '2026-03-19T10:08:00Z',
    completed_at: '2026-03-19T10:18:00Z',
    license_deducted: true,
  },
  {
    sample_id: 'S2',
    status: 'failed',
    log_path: '/results/BT20260319001/S2.log',
    result_dir: '',
    report_path: '',
    started_at: '2026-03-19T10:12:00Z',
    completed_at: '2026-03-19T10:21:00Z',
    license_deducted: false,
  },
];

const rerunSamples: BatchSample[] = [
  {
    ...primarySamples[1],
    sample_id: 'S2',
    status: 'pending',
    log_path: '/results/RR20260319002/S2.log',
  },
];

const mockedDeleteBatchSamples = vi.mocked(batchApi.deleteBatchSamples);
const mockedGetBatchDetail = vi.mocked(batchApi.getBatchDetail);
const mockedListBatchSamples = vi.mocked(batchApi.listBatchSamples);
const mockedRerunBatchSamples = vi.mocked(batchApi.rerunBatchSamples);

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

function renderBatchDetail(initialEntries = ['/batches/BT20260319001']) {
  return renderWithProviders(
    <Routes>
      <Route path="/batches/:batchId" element={<BatchDetailPage />} />
      <Route path="/monitor" element={<div>Monitor landing</div>} />
    </Routes>,
    { initialEntries },
  );
}

describe('BatchDetailPage', () => {
  let currentPrimaryBatchDetail: BatchDetail;
  let currentPrimarySamples: BatchSample[];

  function getSampleCheckbox(sampleId: string) {
    return within(screen.getByRole('row', { name: new RegExp(`^${sampleId}\\s`) })).getByRole('checkbox');
  }

  beforeEach(() => {
    vi.clearAllMocks();

    currentPrimaryBatchDetail = { ...primaryBatchDetail };
    currentPrimarySamples = primarySamples.map((sample) => ({ ...sample }));

    mockedGetBatchDetail.mockImplementation(async (batchId) =>
      batchId === rerunBatchDetail.batch_id ? rerunBatchDetail : currentPrimaryBatchDetail,
    );
    mockedListBatchSamples.mockImplementation(async (batchId) =>
      batchId === rerunBatchDetail.batch_id ? rerunSamples : currentPrimarySamples,
    );
    mockedDeleteBatchSamples.mockImplementation(async (batchId, payload) => {
      if (batchId !== currentPrimaryBatchDetail.batch_id) {
        return { deleted: 0 };
      }

      const selectedIds = new Set(payload.sample_ids);
      const deletedSamples = currentPrimarySamples.filter((sample) => selectedIds.has(sample.sample_id));
      currentPrimarySamples = currentPrimarySamples.filter((sample) => !selectedIds.has(sample.sample_id));
      currentPrimaryBatchDetail = {
        ...currentPrimaryBatchDetail,
        completed_samples: currentPrimarySamples.filter((sample) => sample.status === 'completed').length,
        failed_samples: currentPrimarySamples.filter((sample) => sample.status === 'failed').length,
        total_samples: currentPrimarySamples.length,
      };

      return { deleted: deletedSamples.length };
    });
    mockedRerunBatchSamples.mockResolvedValue({
      batch_id: rerunBatchDetail.batch_id,
      status: rerunBatchDetail.status,
      total_samples: rerunBatchDetail.total_samples,
    });
  });

  it('renders the batch summary, sample links, and enables actions after selection', async () => {
    const user = userEvent.setup();
    renderBatchDetail();

    expect(await screen.findByRole('heading', { level: 2, name: 'Batch BT20260319001' })).toBeInTheDocument();
    expect(screen.getAllByText('RNA QC')).not.toHaveLength(0);
    expect(screen.getAllByText('Spring Cohort')).not.toHaveLength(0);
    expect(screen.getAllByRole('link', { name: 'Open log' })).not.toHaveLength(0);

    const deleteButton = screen.getByRole('button', { name: /Delete selected samples$/ });
    const rerunButton = screen.getByRole('button', { name: /Rerun selected samples$/ });

    expect(deleteButton).toBeDisabled();
    expect(rerunButton).toBeDisabled();

    await user.click(getSampleCheckbox('S1'));

    expect(deleteButton).toBeEnabled();
    expect(rerunButton).toBeEnabled();
    expect(screen.getByText('1 sample selected.')).toBeInTheDocument();
    expect(screen.getAllByText('Completed')).not.toHaveLength(0);
    expect(screen.getAllByText('Failed')).not.toHaveLength(0);
  });

  it('deletes selected samples through the backend API and refreshes the table', async () => {
    const user = userEvent.setup();
    renderBatchDetail();

    await screen.findByRole('heading', { level: 2, name: 'Batch BT20260319001' });
    await user.click(getSampleCheckbox('S1'));
    await user.click(screen.getByRole('button', { name: /Delete selected samples$/ }));

    expect(await screen.findByText('Delete 1 selected sample from this batch?')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Delete' }));

    await waitFor(() => {
      expect(mockedDeleteBatchSamples).toHaveBeenCalledWith(primaryBatchDetail.batch_id, {
        sample_ids: ['S1'],
      });
    });

    await waitFor(() => {
      expect(screen.queryByRole('row', { name: /^S1\s/ })).not.toBeInTheDocument();
    });

    expect(screen.getByRole('row', { name: /^S2\s/ })).toBeInTheDocument();
  });

  it('shows a persistent error when sample deletion fails', async () => {
    mockedDeleteBatchSamples.mockRejectedValueOnce(
      createAxiosError('Unable to delete the selected samples.', 400),
    );

    const user = userEvent.setup();
    renderBatchDetail();

    await screen.findByRole('heading', { level: 2, name: 'Batch BT20260319001' });
    await user.click(getSampleCheckbox('S1'));
    await user.click(screen.getByRole('button', { name: /Delete selected samples$/ }));
    await user.click(screen.getByRole('button', { name: 'Delete' }));

    expect(await screen.findAllByText('Unable to delete the selected samples.')).not.toHaveLength(0);
    expect(screen.getByRole('row', { name: /^S1\s/ })).toBeInTheDocument();
  });

  it('reruns selected samples and navigates to the new batch detail page', async () => {
    const user = userEvent.setup();
    renderBatchDetail();

    await screen.findByRole('heading', { level: 2, name: 'Batch BT20260319001' });
    await user.click(getSampleCheckbox('S2'));
    await user.click(screen.getByRole('button', { name: /Rerun selected samples$/ }));

    expect(await screen.findByText('Create a new batch from 1 selected sample?')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Create rerun batch' }));

    await waitFor(() => {
      expect(mockedRerunBatchSamples).toHaveBeenCalledWith(primaryBatchDetail.batch_id, { sample_ids: ['S2'] });
    });

    expect(await screen.findByRole('heading', { level: 2, name: 'Batch RR20260319002' })).toBeInTheDocument();
    expect(screen.getAllByText('Pending')).not.toHaveLength(0);
  });
});

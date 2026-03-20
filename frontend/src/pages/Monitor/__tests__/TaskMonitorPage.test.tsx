import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import * as monitorApi from '../../../api/monitor';
import type { MonitorBatchListParams, MonitorSettings } from '../../../api/monitor';
import { renderWithProviders } from '../../../test/test-utils';
import { usePolling } from '../../../hooks/usePolling';
import BatchStatusTag from '../BatchStatusTag';
import TaskMonitorPage from '../TaskMonitorPage';

vi.mock('../../../api/monitor', () => ({
  MONITOR_SETTINGS_QUERY_KEY: ['monitor', 'settings'],
  MONITOR_BATCHES_QUERY_KEY: ['monitor', 'batches'],
  createMonitorBatchesQueryKey: (params: unknown) => ['monitor', 'batches', params],
  getMonitorSettings: vi.fn(),
  listMonitorBatches: vi.fn(),
  getMonitorBatchStatus: vi.fn(),
  listMonitorBatchSamples: vi.fn(),
  pauseMonitorBatch: vi.fn(),
  rerunMonitorBatch: vi.fn(),
  deleteMonitorBatch: vi.fn(),
}));

const defaultSettings: MonitorSettings = {
  visible_columns: [
    'batch_id',
    'pipeline_abbreviation',
    'created_by',
    'project_id',
    'status',
    'progress_percentage',
    'created_at',
    'run_time_seconds',
  ],
  column_labels: {
    batch_id: 'Batch Code',
    pipeline_abbreviation: 'Abbreviation',
    created_by: 'Owner',
    project_id: 'Project',
    status: 'State',
    progress_percentage: 'Progress',
    created_at: 'Created Time',
    run_time_seconds: 'Run Time',
  },
  column_order: [
    'batch_id',
    'pipeline_abbreviation',
    'created_by',
    'project_id',
    'status',
    'progress_percentage',
    'created_at',
    'run_time_seconds',
  ],
  default_page_size: 20,
};

const runningBatch = {
  batch_id: 'GTD202603190001',
  pipeline_abbreviation: 'GTD',
  created_by: '',
  project_id: null,
  status: 'running',
  completed_samples: 3,
  failed_samples: 0,
  total_samples: 5,
  progress_percentage: 60,
  created_at: '2026-03-19T12:00:00Z',
  started_at: '2026-03-19T12:05:00Z',
  completed_at: null,
  run_time_seconds: 300,
};

const completedBatch = {
  batch_id: 'ABC202603190002',
  pipeline_abbreviation: 'ABC',
  created_by: 'owner@example.com',
  project_id: 42,
  status: 'completed',
  completed_samples: 4,
  failed_samples: 0,
  total_samples: 4,
  progress_percentage: 100,
  created_at: '2026-03-18T12:00:00Z',
  started_at: '2026-03-18T12:05:00Z',
  completed_at: '2026-03-18T12:15:00Z',
  run_time_seconds: 600,
};

const mockedGetMonitorSettings = vi.mocked(monitorApi.getMonitorSettings);
const mockedListMonitorBatches = vi.mocked(monitorApi.listMonitorBatches);
const mockedListMonitorBatchSamples = vi.mocked(monitorApi.listMonitorBatchSamples);
const mockedPauseMonitorBatch = vi.mocked(monitorApi.pauseMonitorBatch);
const mockedRerunMonitorBatch = vi.mocked(monitorApi.rerunMonitorBatch);
const mockedDeleteMonitorBatch = vi.mocked(monitorApi.deleteMonitorBatch);

let documentHidden = false;

function renderPage() {
  return renderWithProviders(<TaskMonitorPage />);
}

function PollingHarness({ enabled, onPoll }: { enabled: boolean; onPoll: () => void }) {
  usePolling({ enabled, intervalMs: 5000, onPoll });
  return <div>Polling harness</div>;
}

describe('BatchStatusTag', () => {
  it('maps every supported status to the expected palette', () => {
    renderWithProviders(
      <div>
        <BatchStatusTag status="pending" />
        <BatchStatusTag status="running" />
        <BatchStatusTag status="completed" />
        <BatchStatusTag status="failed" />
        <BatchStatusTag status="canceled" />
        <BatchStatusTag status="paused" />
      </div>,
    );

    expect(screen.getByTestId('batch-status-tag-pending')).toHaveAttribute('data-palette', 'gray');
    expect(screen.getByTestId('batch-status-tag-running')).toHaveAttribute('data-palette', 'blue');
    expect(screen.getByTestId('batch-status-tag-completed')).toHaveAttribute('data-palette', 'green');
    expect(screen.getByTestId('batch-status-tag-failed')).toHaveAttribute('data-palette', 'red');
    expect(screen.getByTestId('batch-status-tag-canceled')).toHaveAttribute('data-palette', 'orange');
    expect(screen.getByTestId('batch-status-tag-paused')).toHaveAttribute('data-palette', 'yellow');
  });
});

describe('TaskMonitorPage', () => {
  beforeEach(() => {
    documentHidden = false;
    Object.defineProperty(document, 'hidden', {
      configurable: true,
      get: () => documentHidden,
    });

    mockedGetMonitorSettings.mockResolvedValue(defaultSettings);
    mockedListMonitorBatches.mockResolvedValue({
      count: 2,
      next: null,
      previous: null,
      results: [runningBatch, completedBatch],
    });
    mockedListMonitorBatchSamples.mockResolvedValue([
      {
        sample_id: 'S1',
        status: 'failed',
        log_path: '',
        result_dir: '',
        report_path: '',
        started_at: null,
        completed_at: null,
        license_deducted: false,
      },
      {
        sample_id: 'S2',
        status: 'completed',
        log_path: '',
        result_dir: '',
        report_path: '',
        started_at: null,
        completed_at: null,
        license_deducted: false,
      },
    ]);
    mockedPauseMonitorBatch.mockResolvedValue({ batch_id: runningBatch.batch_id, status: 'paused' });
    mockedRerunMonitorBatch.mockResolvedValue({
      batch_id: 'GTD202603190099',
      status: 'pending',
      total_samples: 2,
    });
    mockedDeleteMonitorBatch.mockResolvedValue(undefined);
  });

  afterEach(() => {
    vi.clearAllMocks();
    vi.useRealTimers();
  });

  it('renders configured columns, batch links, and hyphen placeholders', async () => {
    renderPage();

    expect(await screen.findByRole('heading', { level: 2, name: 'Task Monitor' })).toBeInTheDocument();
    expect(await screen.findByRole('link', { name: runningBatch.batch_id })).toHaveAttribute(
      'href',
      `/batches/${runningBatch.batch_id}`,
    );

    const headerNames = screen
      .getAllByRole('columnheader')
      .map((header) => header.textContent?.trim() ?? '')
      .filter(Boolean);

    expect(headerNames.slice(0, 8)).toEqual([
      'Batch Code',
      'Abbreviation',
      'Owner',
      'Project',
      'State',
      'Progress',
      'Created Time',
      'Run Time',
    ]);

    expect(screen.queryByRole('columnheader', { name: 'Failed' })).not.toBeInTheDocument();
    expect(screen.getAllByText('-').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByTestId('batch-status-tag-running')).toHaveAttribute('data-palette', 'blue');
    expect(screen.getByTestId('batch-status-tag-completed')).toHaveAttribute('data-palette', 'green');
    expect(mockedListMonitorBatches).toHaveBeenCalledWith({ page: 1, pageSize: 20, search: '' });
  });

  it('filters by search keyword and allows page size changes', async () => {
    const user = userEvent.setup();

    mockedListMonitorBatches.mockImplementation(async (params: MonitorBatchListParams = {}) => ({
      count: (params.search ?? '') === 'GTD' ? 1 : 2,
      next: null,
      previous: null,
      results: (params.search ?? '') === 'GTD' ? [runningBatch] : [runningBatch, completedBatch],
    }));

    renderPage();

    const searchInput = await screen.findByPlaceholderText('Search by batch code, pipeline, or status');
    await user.type(searchInput, 'GTD');
    await user.click(screen.getByRole('button', { name: 'Search' }));

    await waitFor(() => {
      expect(mockedListMonitorBatches).toHaveBeenLastCalledWith({ page: 1, pageSize: 20, search: 'GTD' });
    });

    expect(await screen.findByRole('link', { name: runningBatch.batch_id })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: completedBatch.batch_id })).not.toBeInTheDocument();

    await user.click(screen.getByText('20 / page'));
    await user.click(await screen.findByTitle('50 / page'));

    await waitFor(() => {
      expect(mockedListMonitorBatches).toHaveBeenLastCalledWith({ page: 1, pageSize: 50, search: 'GTD' });
    });
  });

  it('runs pause, rerun, and delete actions against selected batches', async () => {
    const user = userEvent.setup();
    renderPage();

    const row = await screen.findByRole('link', { name: runningBatch.batch_id });
    const tableRow = row.closest('tr');

    expect(tableRow).toBeTruthy();

    const checkbox = within(tableRow as HTMLTableRowElement).getByRole('checkbox');
    await user.click(checkbox);

    await user.click(screen.getByRole('button', { name: /Pause$/ }));
    await waitFor(() => expect(mockedPauseMonitorBatch).toHaveBeenCalledWith(runningBatch.batch_id));

    await user.click(within(tableRow as HTMLTableRowElement).getByRole('checkbox'));

    await user.click(screen.getByRole('button', { name: /Rerun$/ }));
    await waitFor(() => expect(mockedListMonitorBatchSamples).toHaveBeenCalledWith(runningBatch.batch_id));
    expect(mockedRerunMonitorBatch).toHaveBeenCalledWith(runningBatch.batch_id, { sample_ids: ['S1', 'S2'] });

    await user.click(within(tableRow as HTMLTableRowElement).getByRole('checkbox'));

    await user.click(screen.getByRole('button', { name: /Delete$/ }));
    await waitFor(() => expect(mockedDeleteMonitorBatch).toHaveBeenCalledWith(runningBatch.batch_id));
  });

  it('pauses polling when the tab is hidden and stays idle when disabled', async () => {
    vi.useFakeTimers();

    const onPoll = vi.fn();
    const { rerender } = render(<PollingHarness enabled={false} onPoll={onPoll} />);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000);
    });

    expect(onPoll).toHaveBeenCalledTimes(0);

    rerender(<PollingHarness enabled onPoll={onPoll} />);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000);
    });

    expect(onPoll).toHaveBeenCalledTimes(1);

    documentHidden = true;
    fireEvent(document, new Event('visibilitychange'));

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000);
    });

    expect(onPoll).toHaveBeenCalledTimes(1);

    documentHidden = false;
    fireEvent(document, new Event('visibilitychange'));

    await act(async () => {
      await Promise.resolve();
    });

    expect(onPoll).toHaveBeenCalledTimes(2);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000);
    });

    expect(onPoll).toHaveBeenCalledTimes(3);
  }, 10000);
});

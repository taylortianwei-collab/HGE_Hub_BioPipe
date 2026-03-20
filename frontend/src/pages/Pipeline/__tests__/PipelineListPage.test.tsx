import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import * as analysisApi from '../../../api/analysis';
import * as pipelineApi from '../../../api/pipeline';
import type { PipelineCardItem } from '../../../types/pipeline';
import { renderWithProviders } from '../../../test/test-utils';
import PipelineListPage from '../PipelineListPage';

vi.mock('../../../api/analysis', () => ({
  getPipelineDefaults: vi.fn(),
  previewAnalysis: vi.fn(),
  triggerAnalysis: vi.fn(),
}));

vi.mock('../../../api/pipeline', () => ({
  PIPELINE_QUERY_KEY: ['pipelines', 'cards'],
  listPipelineCards: vi.fn(),
  importPipelineFile: vi.fn(),
  importLicenseFile: vi.fn(),
  deletePipelineById: vi.fn(),
  requestPipelineTopUp: vi.fn(),
}));

const pipelines: PipelineCardItem[] = [
  {
    pipeline_id: 'dog_meta_v1',
    name: 'Dog Metagenomics',
    abbreviation: 'DOG',
    version: '1.0.0',
    category: 'Metagenomics',
    is_active: true,
    license_balance: 12,
    created_at: '2026-03-19T00:00:00Z',
    icon_url: '/api/v1/pipelines/dog_meta_v1/icon/',
    license: {
      pipeline_id: 'dog_meta_v1',
      balance: 12,
      total_granted: 20,
      total_consumed: 8,
    },
  },
  {
    pipeline_id: 'human_wgs_v2',
    name: 'Human WGS',
    abbreviation: 'HWG',
    version: '2.3.1',
    category: 'Whole Genome',
    is_active: true,
    license_balance: 4,
    created_at: '2026-03-19T00:00:00Z',
    icon_url: '/api/v1/pipelines/human_wgs_v2/icon/',
    license: {
      pipeline_id: 'human_wgs_v2',
      balance: 4,
      total_granted: 10,
      total_consumed: 6,
    },
  },
];

const mockedGetPipelineDefaults = vi.mocked(analysisApi.getPipelineDefaults);
const mockedListPipelineCards = vi.mocked(pipelineApi.listPipelineCards);
const mockedImportPipelineFile = vi.mocked(pipelineApi.importPipelineFile);
const mockedImportLicenseFile = vi.mocked(pipelineApi.importLicenseFile);
const mockedDeletePipelineById = vi.mocked(pipelineApi.deletePipelineById);
const mockedRequestPipelineTopUp = vi.mocked(pipelineApi.requestPipelineTopUp);

function renderPage() {
  return renderWithProviders(<PipelineListPage />);
}

describe('PipelineListPage', () => {
  beforeEach(() => {
    mockedListPipelineCards.mockResolvedValue(pipelines);
    mockedImportPipelineFile.mockResolvedValue({
      pipeline_id: 'dog_meta_v1',
      name: 'Dog Metagenomics',
      abbreviation: 'DOG',
      version: '1.0.0',
    });
    mockedImportLicenseFile.mockResolvedValue({
      detail: 'License imported successfully.',
      pipeline_id: 'dog_meta_v1',
      lic_id: 'lic-001',
      amount: 5,
      balance: 17,
    });
    mockedDeletePipelineById.mockResolvedValue(undefined);
    mockedRequestPipelineTopUp.mockResolvedValue({ detail: 'Top-up request sent successfully.' });
    mockedGetPipelineDefaults.mockResolvedValue({
      parameters: {
        profile: 'docker',
        params: {
          threads: 8,
        },
      },
    });
  });

  it('renders pipeline cards from the mocked API', async () => {
    renderPage();

    expect(await screen.findByRole('heading', { level: 4, name: 'Dog Metagenomics' })).toBeInTheDocument();
    expect(screen.getByText('dog_meta_v1')).toBeInTheDocument();
    expect(screen.getByText('12/20')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 4, name: 'Human WGS' })).toBeInTheDocument();
    expect(mockedListPipelineCards).toHaveBeenCalledTimes(1);
  });

  it('opens the pipeline import dialog and submits the selected archive', async () => {
    const user = userEvent.setup();
    renderPage();

    await screen.findByText('dog_meta_v1');
    await user.click(screen.getByRole('button', { name: /Import Pipeline$/ }));

    const dialog = screen.getByRole('dialog', { name: 'Import pipeline' });
    const input = dialog.querySelector('input[type="file"]') as HTMLInputElement;

    expect(dialog).toBeInTheDocument();
    expect(input).toBeTruthy();

    await user.upload(input, new File(['archive'], 'dog_meta_v1.tar.gz', { type: 'application/gzip' }));
    await user.click(within(dialog).getByRole('button', { name: 'Import pipeline' }));

    await waitFor(() => expect(mockedImportPipelineFile).toHaveBeenCalledTimes(1));
    expect(mockedImportPipelineFile.mock.calls[0][0]).toBeInstanceOf(File);
    expect(mockedImportPipelineFile.mock.calls[0][0].name).toBe('dog_meta_v1.tar.gz');
  });

  it('opens the license import dialog and submits the selected license file', async () => {
    const user = userEvent.setup();
    renderPage();

    await screen.findByText('dog_meta_v1');
    await user.click(screen.getByRole('button', { name: /Import License$/ }));

    const dialog = screen.getByRole('dialog', { name: 'Import license' });
    const input = dialog.querySelector('input[type="file"]') as HTMLInputElement;

    expect(dialog).toBeInTheDocument();
    expect(input).toBeTruthy();

    await user.upload(input, new File(['license'], 'dog_meta_v1.lic', { type: 'text/plain' }));
    await user.click(within(dialog).getByRole('button', { name: 'Import license' }));

    await waitFor(() => expect(mockedImportLicenseFile).toHaveBeenCalledTimes(1));
    expect(mockedImportLicenseFile.mock.calls[0][0]).toBeInstanceOf(File);
    expect(mockedImportLicenseFile.mock.calls[0][0].name).toBe('dog_meta_v1.lic');
  });

  it('opens the delete dialog and fires delete plus top-up actions', async () => {
    const user = userEvent.setup();
    renderPage();

    const card = await screen.findByTestId('pipeline-card-dog_meta_v1');

    await user.click(within(card).getByRole('button', { name: 'Top Up' }));

    await waitFor(() => {
      expect(mockedRequestPipelineTopUp).toHaveBeenCalledWith('dog_meta_v1', { message: '' });
    });

    await user.click(within(card).getByRole('button', { name: 'Delete' }));

    const dialog = screen.getByRole('dialog', { name: 'Delete pipeline' });

    expect(dialog).toBeInTheDocument();
    expect(within(dialog).getByText('Pipeline ID:')).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Delete' }));

    await waitFor(() => expect(mockedDeletePipelineById).toHaveBeenCalledTimes(1));
    expect(mockedDeletePipelineById.mock.calls[0][0]).toBe('dog_meta_v1');
  });

  it('opens the analysis dialog from a pipeline card', async () => {
    const user = userEvent.setup();
    renderPage();

    const card = await screen.findByTestId('pipeline-card-dog_meta_v1');
    await user.click(within(card).getByRole('button', { name: /Analysis$/ }));

    expect(await screen.findByRole('dialog', { name: 'Analysis Trigger' })).toBeInTheDocument();
    expect(await screen.findByText('Pipeline locked to Dog Metagenomics')).toBeInTheDocument();

    await waitFor(() => expect(mockedGetPipelineDefaults).toHaveBeenCalledWith('dog_meta_v1'));
  });
});

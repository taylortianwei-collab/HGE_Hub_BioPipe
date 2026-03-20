import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import * as auditApi from '../../../api/audit';
import * as limsApi from '../../../api/lims';
import * as monitorApi from '../../../api/monitor';
import * as pipelineApi from '../../../api/pipeline';
import * as toolsApi from '../../../api/tools';
import * as usersApi from '../../../api/users';
import { AUTH_USER_STORAGE_KEY } from '../../../stores/auth';
import { renderWithProviders } from '../../../test/test-utils';
import ToolsPage from '../ToolsPage';

vi.mock('../../../api/users', () => ({
  USERS_QUERY_KEY: ['users'],
  createUsersQueryKey: (params: unknown) => ['users', params],
  listUsers: vi.fn(),
  toggleUserActive: vi.fn(),
}));

vi.mock('../../../api/audit', () => ({
  AUDIT_LOGS_QUERY_KEY: ['audit-logs'],
  createAuditLogsQueryKey: (params: unknown) => ['audit-logs', params],
  listAuditLogs: vi.fn(),
}));

vi.mock('../../../api/monitor', () => ({
  MONITOR_SETTINGS_QUERY_KEY: ['monitor', 'settings'],
  getMonitorSettings: vi.fn(),
  updateMonitorSettings: vi.fn(),
}));

vi.mock('../../../api/pipeline', () => ({
  listPipelines: vi.fn(),
}));

vi.mock('../../../api/tools', () => ({
  downloadTsvTemplate: vi.fn(),
  generateBarcodeTsv: vi.fn(),
  getToolPipelineDefinition: vi.fn(),
  mergeExpressionFiles: vi.fn(),
  mergeVcfFiles: vi.fn(),
}));

vi.mock('../../../api/lims', () => ({
  LIMS_CONFIGS_QUERY_KEY: ['lims', 'configs'],
  createLimsConfig: vi.fn(),
  deleteLimsConfig: vi.fn(),
  listLimsConfigs: vi.fn(),
  syncAllLimsConfigs: vi.fn(),
  syncLimsConfig: vi.fn(),
  testLimsConfig: vi.fn(),
  updateLimsConfig: vi.fn(),
}));

const mockedListUsers = vi.mocked(usersApi.listUsers);
const mockedToggleUserActive = vi.mocked(usersApi.toggleUserActive);
const mockedListAuditLogs = vi.mocked(auditApi.listAuditLogs);
const mockedGetMonitorSettings = vi.mocked(monitorApi.getMonitorSettings);
const mockedUpdateMonitorSettings = vi.mocked(monitorApi.updateMonitorSettings);
const mockedListPipelines = vi.mocked(pipelineApi.listPipelines);
const mockedDownloadTsvTemplate = vi.mocked(toolsApi.downloadTsvTemplate);
const mockedGenerateBarcodeTsv = vi.mocked(toolsApi.generateBarcodeTsv);
const mockedGetToolPipelineDefinition = vi.mocked(toolsApi.getToolPipelineDefinition);
const mockedMergeExpressionFiles = vi.mocked(toolsApi.mergeExpressionFiles);
const mockedMergeVcfFiles = vi.mocked(toolsApi.mergeVcfFiles);
const mockedCreateLimsConfig = vi.mocked(limsApi.createLimsConfig);
const mockedListLimsConfigs = vi.mocked(limsApi.listLimsConfigs);
const mockedSyncAllLimsConfigs = vi.mocked(limsApi.syncAllLimsConfigs);

function setCurrentUser(isSuperuser: boolean) {
  window.localStorage.setItem(
    AUTH_USER_STORAGE_KEY,
    JSON.stringify({
      date_joined: '2026-03-01T00:00:00Z',
      email: isSuperuser ? 'admin@example.com' : 'user@example.com',
      id: 1,
      is_active: true,
      is_superuser: isSuperuser,
    }),
  );
}

function getUploadInput(inputName: string) {
  const input = document.querySelector(`input[name="${inputName}"]`);

  if (!(input instanceof HTMLInputElement)) {
    throw new Error(`No file input found for ${inputName}.`);
  }

  return input;
}

describe('ToolsPage', () => {
  beforeAll(() => {
    Object.defineProperty(window.URL, 'createObjectURL', {
      configurable: true,
      value: vi.fn(() => 'blob:mock'),
      writable: true,
    });
    Object.defineProperty(window.URL, 'revokeObjectURL', {
      configurable: true,
      value: vi.fn(),
      writable: true,
    });
  });

  beforeEach(() => {
    vi.clearAllMocks();

    mockedListUsers.mockResolvedValue({
      count: 2,
      next: null,
      previous: null,
      results: [
        {
          date_joined: '2026-03-01T00:00:00Z',
          email: 'admin@example.com',
          first_name: 'Admin',
          id: 1,
          is_active: true,
          is_staff: true,
          is_superuser: true,
          last_login: '2026-03-19T08:00:00Z',
          last_name: 'User',
        },
        {
          date_joined: '2026-03-10T00:00:00Z',
          email: 'lab@example.com',
          first_name: 'Lab',
          id: 2,
          is_active: true,
          is_staff: false,
          is_superuser: false,
          last_login: null,
          last_name: 'Member',
        },
      ],
    });
    mockedToggleUserActive.mockResolvedValue({ email: 'lab@example.com', id: 2, is_active: false });
    mockedListAuditLogs.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          action: 'batch_create',
          created_at: '2026-03-19T09:00:00Z',
          details: { batch_id: 'BT-1001' },
          id: 1,
          ip_address: '127.0.0.1',
          target_id: 'BT-1001',
          target_type: 'Batch',
          user: 2,
          user_email: 'lab@example.com',
        },
      ],
    });
    mockedGetMonitorSettings.mockResolvedValue({
      column_labels: {
        batch_id: 'Batch ID',
        created_by: 'Created By',
        pipeline_abbreviation: 'Pipeline',
        progress_percentage: 'Progress',
        status: 'Status',
        total_samples: 'Total',
      },
      column_order: ['batch_id', 'pipeline_abbreviation', 'status', 'created_by', 'total_samples', 'progress_percentage'],
      default_page_size: 20,
      visible_columns: ['batch_id', 'pipeline_abbreviation', 'status', 'created_by', 'total_samples', 'progress_percentage'],
    });
    mockedUpdateMonitorSettings.mockImplementation(async (payload) => ({
      column_labels: {
        batch_id: 'Batch code',
        created_by: 'Created By',
        pipeline_abbreviation: 'Pipeline',
        progress_percentage: 'Progress',
        status: 'Status',
        total_samples: 'Total',
        ...(payload.column_labels ?? {}),
      },
      column_order: payload.column_order ?? ['batch_id', 'pipeline_abbreviation', 'status', 'created_by', 'total_samples', 'progress_percentage'],
      default_page_size: payload.default_page_size ?? 20,
      visible_columns: payload.visible_columns ?? ['batch_id', 'pipeline_abbreviation', 'status', 'created_by', 'total_samples', 'progress_percentage'],
    }));
    mockedListPipelines.mockResolvedValue([
      {
        abbreviation: 'RNA',
        category: 'Sequencing',
        created_at: '2026-03-01T00:00:00Z',
        is_active: true,
        license_balance: 8,
        name: 'RNA Pipeline',
        pipeline_id: 'rna',
        version: '1.0.0',
      },
    ]);
    mockedDownloadTsvTemplate.mockResolvedValue({
      blob: new Blob(['sample_id\tfastq_1\tfastq_2\n']),
      filename: 'rna_template.tsv',
    });
    mockedGetToolPipelineDefinition.mockResolvedValue({
      abbreviation: 'RNA',
      name: 'RNA Pipeline',
      pipeline_id: 'rna',
      tsv_columns: ['sample_id', 'fastq_1', 'fastq_2'],
    });
    mockedGenerateBarcodeTsv.mockResolvedValue({
      blob: new Blob(['sample_id\tfastq_1\tfastq_2\nS1\t/path/R1\t/path/R2\n']),
      filename: 'barcode_sample.tsv',
      preview: [
        {
          barcode: 'BC001',
          fastq_1: '/data/FC001_L001_BC001_R1.fastq.gz',
          fastq_2: '/data/FC001_L001_BC001_R2.fastq.gz',
          lane_id: 'L001',
          sample_id: 'S1',
        },
      ],
    });
    mockedMergeExpressionFiles.mockResolvedValue({
      blob: new Blob(['xlsx-bytes']),
      filename: 'merged_expression.xlsx',
    });
    mockedMergeVcfFiles.mockResolvedValue({
      blob: new Blob(['##fileformat=VCFv4.2']),
      filename: 'merged_variants.vcf',
    });
    mockedListLimsConfigs.mockResolvedValue([
      {
        auth_type: 'basic',
        base_url: 'https://lims.example.com',
        created_at: '2026-03-19T10:00:00Z',
        created_by_email: 'admin@example.com',
        credentials: { username: 'lims' },
        id: 10,
        is_active: true,
        name: 'Core LIMS',
      },
    ]);
    mockedCreateLimsConfig.mockImplementation(async (payload) => ({
      ...payload,
      created_at: '2026-03-19T11:00:00Z',
      created_by_email: 'admin@example.com',
      id: 11,
    }));
    mockedSyncAllLimsConfigs.mockRejectedValue(new Error('LIMS synchronization is not implemented yet.'));
  });

  it('renders all superuser tabs and supports user activation toggles', async () => {
    setCurrentUser(true);
    const user = userEvent.setup();

    renderWithProviders(<ToolsPage />, { initialEntries: ['/tools'] });

    expect(await screen.findByRole('tab', { name: 'Users' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Audit Log' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Monitor Settings' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'TSV Barcode Helper' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Expression Merge' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'VCF Merge' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'LIMS Config' })).toBeInTheDocument();

    const switches = await screen.findAllByRole('switch');
    await user.click(switches[1]);

    await waitFor(() => expect(mockedToggleUserActive).toHaveBeenCalledWith(2));
  });

  it('hides the users tab for non-superusers', async () => {
    setCurrentUser(false);

    renderWithProviders(<ToolsPage />, { initialEntries: ['/tools'] });

    expect(await screen.findByRole('tab', { name: 'Audit Log' })).toBeInTheDocument();
    expect(screen.queryByRole('tab', { name: 'Users' })).not.toBeInTheDocument();
  });

  it('applies audit log filters from the audit tab', async () => {
    setCurrentUser(true);
    const user = userEvent.setup();

    renderWithProviders(<ToolsPage />, { initialEntries: ['/tools'] });

    await user.click(await screen.findByRole('tab', { name: 'Audit Log' }));

    const actionFilter = screen.getByLabelText('Audit action filter');
    fireEvent.mouseDown(actionFilter.parentElement?.querySelector('.ant-select-selector') ?? actionFilter);
    await user.click(await screen.findByRole('option', { name: 'batch_create' }));
    await user.click(screen.getByRole('button', { name: 'batch_create' }));

    await waitFor(() =>
      expect(mockedListAuditLogs).toHaveBeenCalledWith(
        expect.objectContaining({
          action: 'batch_create',
          page: 1,
          pageSize: 20,
        }),
      ),
    );
  });

  it('saves edited monitor labels from the monitor settings tab', async () => {
    setCurrentUser(true);
    const user = userEvent.setup();

    renderWithProviders(<ToolsPage />, { initialEntries: ['/tools'] });

    await user.click(await screen.findByRole('tab', { name: 'Monitor Settings' }));
    const labelInput = await screen.findByLabelText('Label for batch_id');
    await user.clear(labelInput);
    await user.type(labelInput, 'Batch code');
    await user.click(screen.getByRole('button', { name: /save settings/i }));

    await waitFor(() =>
      expect(mockedUpdateMonitorSettings).toHaveBeenCalledWith(
        expect.objectContaining({
          column_labels: expect.objectContaining({ batch_id: 'Batch code' }),
        }),
      ),
    );
  });

  it('generates barcode previews from the TSV barcode helper tab', async () => {
    setCurrentUser(true);
    const user = userEvent.setup();

    renderWithProviders(<ToolsPage />, { initialEntries: ['/tools'] });

    await user.click(await screen.findByRole('tab', { name: 'TSV Barcode Helper' }));
    await user.click(screen.getByText('Barcode mapping mode'));

    const mappingFile = new File(['sample_id,barcode\nS1,BC001\n'], 'mapping.csv', { type: 'text/csv' });
    await user.upload(getUploadInput('barcode-mapping-file'), mappingFile);

    await waitFor(() => expect(screen.getByLabelText('Barcode sample ID column')).toBeInTheDocument());
    await user.click(screen.getByRole('button', { name: /generate preview/i }));

    await waitFor(() => expect(mockedGenerateBarcodeTsv).toHaveBeenCalled());
    expect(await screen.findByText('/data/FC001_L001_BC001_R1.fastq.gz')).toBeInTheDocument();
  });

  it('merges expression files and shows a representative preview', async () => {
    setCurrentUser(true);
    const user = userEvent.setup();

    renderWithProviders(<ToolsPage />, { initialEntries: ['/tools'] });

    await user.click(await screen.findByRole('tab', { name: 'Expression Merge' }));
    const firstFile = new File(['gene,value\nGeneA,1.0\nGeneB,2.0\n'], 'expr-a.tsv', {
      type: 'text/tab-separated-values',
    });
    const secondFile = new File(['gene,value\nGeneA,3.0\nGeneC,4.0\n'], 'expr-b.tsv', {
      type: 'text/tab-separated-values',
    });
    await user.upload(getUploadInput('expression-files'), [firstFile, secondFile]);

    await waitFor(() => expect(screen.getByLabelText('Expression ID column')).toBeInTheDocument());
    await user.click(screen.getByRole('button', { name: /merge files/i }));

    await waitFor(() => expect(mockedMergeExpressionFiles).toHaveBeenCalled());
    expect((await screen.findAllByText('expr-a')).length).toBeGreaterThan(0);
    expect(screen.getAllByText('expr-b').length).toBeGreaterThan(0);
  });

  it('merges VCF files and shows the merged summary', async () => {
    setCurrentUser(true);
    const user = userEvent.setup();

    renderWithProviders(<ToolsPage />, { initialEntries: ['/tools'] });

    await user.click(await screen.findByRole('tab', { name: 'VCF Merge' }));
    const firstFile = new File(
      ['##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSample1\nchr1\t100\t.\tA\tT\t.\t.\t.\tGT\t0/1\n'],
      'sample1.vcf',
      { type: 'text/plain' },
    );
    const secondFile = new File(
      ['##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSample2\nchr1\t200\t.\tG\tC\t.\t.\t.\tGT\t1/1\n'],
      'sample2.vcf',
      { type: 'text/plain' },
    );
    await user.upload(getUploadInput('vcf-files'), [firstFile, secondFile]);
    await user.click(screen.getByRole('button', { name: /merge variants/i }));

    await waitFor(() => expect(mockedMergeVcfFiles).toHaveBeenCalled());
    expect(await screen.findByText('Sample1')).toBeInTheDocument();
    expect(screen.getByText('Sample2')).toBeInTheDocument();
  });

  it('creates LIMS configs and surfaces sync stub notices gracefully', async () => {
    setCurrentUser(true);
    const user = userEvent.setup();

    renderWithProviders(<ToolsPage />, { initialEntries: ['/tools'] });

    await user.click(await screen.findByRole('tab', { name: 'LIMS Config' }));
    await user.type(screen.getByLabelText('LIMS config name'), 'New LIMS');
    await user.type(screen.getByLabelText('LIMS base URL'), 'https://new-lims.example.com');
    await user.click(screen.getByRole('button', { name: /create config/i }));

    await waitFor(() =>
      expect(mockedCreateLimsConfig).toHaveBeenCalledWith({
        auth_type: 'basic',
        base_url: 'https://new-lims.example.com',
        credentials: {},
        is_active: true,
        name: 'New LIMS',
      }),
    );

    await user.click(screen.getByRole('button', { name: /run global sync/i }));

    await waitFor(() => expect(mockedSyncAllLimsConfigs).toHaveBeenCalled());
    expect(await screen.findByText('LIMS synchronization is not implemented yet.')).toBeInTheDocument();
  });
});

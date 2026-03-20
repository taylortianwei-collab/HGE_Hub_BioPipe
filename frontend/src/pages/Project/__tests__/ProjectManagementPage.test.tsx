import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import * as projectApi from '../../../api/project';
import { renderWithProviders } from '../../../test/test-utils';
import ProjectDetailPage from '../ProjectDetailPage';
import ProjectListPage from '../ProjectListPage';

vi.mock('../../../api/project', () => ({
  PROJECTS_QUERY_KEY: ['projects', 'list'],
  projectDetailQueryKey: (projectId: number) => ['projects', 'detail', projectId],
  projectListQueryKey: (params: unknown) => ['projects', 'list', params],
  attachProjectSample: vi.fn(),
  closeProject: vi.fn(),
  createProject: vi.fn(),
  deleteProject: vi.fn(),
  deliverProject: vi.fn(),
  detachProjectSample: vi.fn(),
  getProject: vi.fn(),
  listProjects: vi.fn(),
  updateProject: vi.fn(),
}));

const mockedAttachProjectSample = vi.mocked(projectApi.attachProjectSample);
const mockedCloseProject = vi.mocked(projectApi.closeProject);
const mockedCreateProject = vi.mocked(projectApi.createProject);
const mockedDeliverProject = vi.mocked(projectApi.deliverProject);
const mockedDetachProjectSample = vi.mocked(projectApi.detachProjectSample);
const mockedGetProject = vi.mocked(projectApi.getProject);
const mockedListProjects = vi.mocked(projectApi.listProjects);

const baseProjects = [
  {
    batch_count: 2,
    closed_at: null,
    created_at: '2026-03-18T12:00:00Z',
    created_by_email: 'owner@example.com',
    delivered_at: null,
    description: 'Metagenomics cohort',
    id: 1,
    name: 'Atlas Study',
    sample_count: 4,
    status: 'active' as const,
  },
  {
    batch_count: 1,
    closed_at: '2026-03-10T09:00:00Z',
    created_at: '2026-03-09T09:00:00Z',
    created_by_email: 'owner@example.com',
    delivered_at: null,
    description: 'Archived work',
    id: 2,
    name: 'Legacy Study',
    sample_count: 2,
    status: 'closed' as const,
  },
  {
    batch_count: 3,
    closed_at: null,
    created_at: '2026-03-05T08:00:00Z',
    created_by_email: 'owner@example.com',
    delivered_at: '2026-03-15T14:00:00Z',
    description: 'Finished delivery',
    id: 3,
    name: 'Delivery Study',
    sample_count: 7,
    status: 'delivered' as const,
  },
];

describe('Project management page', () => {
  beforeEach(() => {
    mockedListProjects.mockResolvedValue({
      count: baseProjects.length,
      next: null,
      previous: null,
      results: baseProjects,
    });
    mockedCreateProject.mockResolvedValue({
      batch_count: 0,
      closed_at: null,
      created_at: '2026-03-19T12:00:00Z',
      created_by_email: 'owner@example.com',
      delivered_at: null,
      description: 'Created from dialog',
      id: 4,
      name: 'Fresh Project',
      sample_count: 0,
      status: 'active',
    });
    mockedCloseProject.mockResolvedValue({
      closed_at: '2026-03-19T12:05:00Z',
      id: 1,
      status: 'closed',
    });
    mockedDeliverProject.mockResolvedValue({
      destination: '/tmp/deliveries/atlas-study',
      id: 9,
      initiated_at: '2026-03-19T12:10:00Z',
      delivery_type: 'external_storage',
      status: 'in_progress',
    });
    mockedGetProject.mockResolvedValue({
      ...baseProjects[0],
      deliveries: [
        {
          completed_at: null,
          destination: '/tmp/deliveries/atlas-study',
          id: 11,
          initiated_at: '2026-03-19T12:10:00Z',
          progress_percentage: 50,
          status: 'in_progress',
          delivery_type: 'external_storage',
        },
      ],
      samples: [
        { added_at: '2026-03-18T12:30:00Z', batch_id: 'AT000001', sample_id: 'S-001' },
        { added_at: '2026-03-18T12:45:00Z', batch_id: 'AT000002', sample_id: 'ALPHA-42' },
      ],
    });
    mockedAttachProjectSample.mockResolvedValue({
      added_at: '2026-03-19T13:00:00Z',
      batch_id: 'AT000003',
      sample_id: 'S-777',
    });
    mockedDetachProjectSample.mockResolvedValue(undefined);
  });

  it('renders status tags and creates a project from the dialog', async () => {
    mockedListProjects
      .mockResolvedValueOnce({
        count: baseProjects.length,
        next: null,
        previous: null,
        results: baseProjects,
      })
      .mockResolvedValueOnce({
        count: baseProjects.length + 1,
        next: null,
        previous: null,
        results: [
          {
            batch_count: 0,
            closed_at: null,
            created_at: '2026-03-19T12:00:00Z',
            created_by_email: 'owner@example.com',
            delivered_at: null,
            description: 'Created from dialog',
            id: 4,
            name: 'Fresh Project',
            sample_count: 0,
            status: 'active',
          },
          ...baseProjects,
        ],
      });

    const user = userEvent.setup();
    renderWithProviders(<ProjectListPage />, { initialEntries: ['/projects'] });

    expect(await screen.findByText('Atlas Study')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
    expect(screen.getAllByText('Closed').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Delivered').length).toBeGreaterThan(0);

    await user.click(screen.getByRole('button', { name: /new project/i }));
    await user.type(screen.getByLabelText('Project name'), 'Fresh Project');
    await user.type(screen.getByLabelText('Description'), 'Created from dialog');
    await user.click(screen.getByRole('button', { name: /create project/i }));

    await waitFor(() =>
      expect(mockedCreateProject).toHaveBeenCalledWith({
        description: 'Created from dialog',
        name: 'Fresh Project',
      }),
    );

    expect(await screen.findByText('Fresh Project')).toBeInTheDocument();
  });

  it('closes a project from the table actions', async () => {
    mockedListProjects.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [baseProjects[0]],
    });

    const user = userEvent.setup();
    renderWithProviders(<ProjectListPage />, { initialEntries: ['/projects'] });

    expect(await screen.findByText('Atlas Study')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /close project atlas study/i }));

    await waitFor(() => expect(mockedCloseProject).toHaveBeenCalledWith(1));

    await waitFor(() => {
      const atlasRow = screen.getByText('Atlas Study').closest('tr');

      expect(atlasRow).toBeTruthy();
      expect(within(atlasRow as HTMLTableRowElement).getAllByText('Closed').length).toBeGreaterThan(0);
    });
  });

  it('delivers a project from the table actions', async () => {
    mockedListProjects.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [baseProjects[0]],
    });

    const user = userEvent.setup();
    renderWithProviders(<ProjectListPage />, { initialEntries: ['/projects'] });

    expect(await screen.findByText('Atlas Study')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /deliver project atlas study/i }));
    await user.type(screen.getByLabelText('Destination'), '/tmp/deliveries/atlas-study');
    await user.click(screen.getByRole('button', { name: /start delivery/i }));

    await waitFor(() =>
      expect(mockedDeliverProject).toHaveBeenCalledWith(1, {
        delivery_type: 'external_storage',
        destination: '/tmp/deliveries/atlas-study',
        exclude_patterns: [],
        include_patterns: [],
      }),
    );

    expect(await screen.findByText('Delivered')).toBeInTheDocument();
  });

  it('supports searching, adding, and removing associated samples in the detail page', async () => {
    const user = userEvent.setup();
    renderWithProviders(<ProjectDetailPage projectId={1} />, { initialEntries: ['/projects/1'] });

    expect(await screen.findByText('Atlas Study')).toBeInTheDocument();
    expect(screen.getByText('S-001')).toBeInTheDocument();
    expect(screen.getByText('ALPHA-42')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Search linked samples'), 'alpha');
    await waitFor(() => expect(screen.queryByText('S-001')).not.toBeInTheDocument());
    expect(screen.getByText('ALPHA-42')).toBeInTheDocument();

    await user.clear(screen.getByLabelText('Search linked samples'));
    await user.type(screen.getByLabelText('Sample ID'), 'S-777');
    await user.type(screen.getByLabelText('Batch ID'), 'AT000003');
    await user.click(screen.getByRole('button', { name: /add sample/i }));

    await waitFor(() =>
      expect(mockedAttachProjectSample).toHaveBeenCalledWith(1, {
        batch_id: 'AT000003',
        sample_id: 'S-777',
      }),
    );
    expect(await screen.findByText('S-777')).toBeInTheDocument();

    const sampleTable = screen.getAllByRole('table')[0];
    await user.click(within(sampleTable).getByRole('button', { name: /remove sample s-001/i }));

    await waitFor(() => expect(mockedDetachProjectSample).toHaveBeenCalledWith(1, 'S-001'));
    await waitFor(() => expect(screen.queryByText('S-001')).not.toBeInTheDocument());
  });
});

import apiClient from './axios';

export const PROJECTS_QUERY_KEY = ['projects', 'list'] as const;

export const projectListQueryKey = (params: ProjectListParams = {}) =>
  [...PROJECTS_QUERY_KEY, params] as const;

export const projectDetailQueryKey = (projectId: number) => ['projects', 'detail', projectId] as const;

export type ProjectStatus = 'active' | 'closed' | 'delivered';

export type ProjectDeliveryType = 'cloud' | 'server' | 'external_storage' | 'email';

export type ProjectDeliveryStatus = 'pending' | 'in_progress' | 'completed' | 'failed';

export type ProjectListItem = {
  id: number;
  name: string;
  description: string;
  status: ProjectStatus;
  created_by_email: string;
  created_at: string;
  closed_at: string | null;
  delivered_at: string | null;
  batch_count: number;
  sample_count: number;
};

export type ProjectSampleAssociation = {
  sample_id: string;
  batch_id: string;
  added_at: string;
};

export type ProjectDeliveryItem = {
  id: number;
  delivery_type: ProjectDeliveryType;
  destination: string;
  status: ProjectDeliveryStatus;
  progress_percentage: number;
  initiated_at: string;
  completed_at: string | null;
  error_message?: string;
  total_files?: number;
  transferred_files?: number;
  total_size_bytes?: number;
  initiated_by_email?: string;
  config?: Record<string, unknown>;
  include_patterns?: string[];
  exclude_patterns?: string[];
};

export type ProjectDetailItem = ProjectListItem & {
  samples: ProjectSampleAssociation[];
  deliveries: ProjectDeliveryItem[];
};

export type ProjectListParams = {
  page?: number;
  pageSize?: number;
  search?: string;
  ordering?: string;
};

export type PaginatedProjectListResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: ProjectListItem[];
};

export type ProjectUpsertPayload = {
  name: string;
  description?: string;
};

export type ProjectCloseResponse = {
  id: number;
  status: ProjectStatus;
  closed_at: string;
};

export type ProjectDeliveryPayload = {
  delivery_type: Extract<ProjectDeliveryType, 'external_storage' | 'email' | 'cloud' | 'server'>;
  destination: string;
  config?: Record<string, unknown>;
  include_patterns?: string[];
  exclude_patterns?: string[];
};

export type ProjectDeliveryStartResponse = {
  id: number;
  delivery_type: ProjectDeliveryType;
  status: ProjectDeliveryStatus;
  destination: string;
  initiated_at: string;
};

export type ProjectSampleAttachPayload = {
  sample_id: string;
  batch_id?: string;
};

type PaginatedResponse<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

type ProjectDetailResponse = Omit<ProjectListItem, 'sample_count'> & {
  samples: ProjectSampleAssociation[];
  deliveries: ProjectDeliveryItem[];
};

export async function listProjects(params: ProjectListParams = {}): Promise<PaginatedProjectListResponse> {
  const response = await apiClient.get<PaginatedResponse<ProjectListItem>>('/v1/projects/', {
    params: {
      ordering: params.ordering ?? '-created_at',
      page: params.page,
      page_size: params.pageSize,
      search: params.search?.trim() || undefined,
    },
  });

  return response.data;
}

export async function createProject(payload: ProjectUpsertPayload): Promise<ProjectListItem> {
  const response = await apiClient.post<Omit<ProjectListItem, 'batch_count' | 'sample_count' | 'closed_at' | 'delivered_at'>>(
    '/v1/projects/',
    payload,
  );

  return {
    ...response.data,
    batch_count: 0,
    sample_count: 0,
    closed_at: null,
    delivered_at: null,
  };
}

export async function updateProject(projectId: number, payload: ProjectUpsertPayload) {
  const response = await apiClient.put<Pick<ProjectListItem, 'id' | 'name' | 'description' | 'status'>>(
    `/v1/projects/${projectId}/`,
    payload,
  );

  return response.data;
}

export async function deleteProject(projectId: number) {
  await apiClient.delete(`/v1/projects/${projectId}/`);
}

export async function getProject(projectId: number): Promise<ProjectDetailItem> {
  const response = await apiClient.get<ProjectDetailResponse>(`/v1/projects/${projectId}/`);
  const data = response.data;

  return {
    ...data,
    sample_count: data.samples.length,
  };
}

export async function closeProject(projectId: number) {
  const response = await apiClient.post<ProjectCloseResponse>(`/v1/projects/${projectId}/close/`);
  return response.data;
}

export async function deliverProject(projectId: number, payload: ProjectDeliveryPayload) {
  const response = await apiClient.post<ProjectDeliveryStartResponse>(
    `/v1/projects/${projectId}/deliver/`,
    payload,
  );

  return response.data;
}

export async function attachProjectSample(projectId: number, payload: ProjectSampleAttachPayload) {
  const response = await apiClient.post<ProjectSampleAssociation>(`/v1/projects/${projectId}/samples/`, payload);
  return response.data;
}

export async function detachProjectSample(projectId: number, sampleId: string) {
  await apiClient.delete(`/v1/projects/${projectId}/samples/${encodeURIComponent(sampleId)}/`);
}

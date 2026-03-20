import apiClient from './axios';

export const MONITOR_SETTINGS_QUERY_KEY = ['monitor', 'settings'] as const;
export const MONITOR_BATCHES_QUERY_KEY = ['monitor', 'batches'] as const;

export type MonitorBatchStatus =
  | 'pending'
  | 'running'
  | 'completed'
  | 'failed'
  | 'canceled'
  | 'paused'
  | string;

export type MonitorBatchColumnKey =
  | 'batch_id'
  | 'pipeline_abbreviation'
  | 'created_by'
  | 'project_id'
  | 'status'
  | 'completed_samples'
  | 'failed_samples'
  | 'total_samples'
  | 'progress_percentage'
  | 'created_at'
  | 'started_at'
  | 'completed_at'
  | 'run_time_seconds';

export type MonitorBatch = {
  batch_id: string;
  pipeline_abbreviation: string;
  created_by: string;
  project_id: number | null;
  status: MonitorBatchStatus;
  completed_samples: number;
  failed_samples: number;
  total_samples: number;
  progress_percentage: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  run_time_seconds: number;
};

export type MonitorBatchStatusPayload = {
  batch_id: string;
  status: MonitorBatchStatus;
  completed_samples: number;
  failed_samples: number;
  total_samples: number;
  progress_percentage: number;
  started_at: string | null;
  completed_at: string | null;
  last_heartbeat: string | null;
};

export type MonitorBatchSample = {
  sample_id: string;
  status: string;
  log_path: string;
  result_dir: string;
  report_path: string;
  started_at: string | null;
  completed_at: string | null;
  license_deducted: boolean;
};

export type MonitorSettings = {
  visible_columns: MonitorBatchColumnKey[];
  column_labels: Partial<Record<MonitorBatchColumnKey, string>>;
  column_order: MonitorBatchColumnKey[];
  default_page_size: number;
};

export type MonitorSettingsUpdatePayload = Partial<MonitorSettings>;

export type MonitorBatchListResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: MonitorBatch[];
};

export type MonitorBatchListParams = {
  page?: number;
  pageSize?: number;
  search?: string;
};

export type MonitorBatchRerunPayload = {
  sample_ids: string[];
};

export type MonitorBatchRerunResponse = {
  batch_id: string;
  status: MonitorBatchStatus;
  total_samples: number;
};

export function createMonitorBatchesQueryKey(params: MonitorBatchListParams = {}) {
  return [...MONITOR_BATCHES_QUERY_KEY, params] as const;
}

export async function getMonitorSettings() {
  const response = await apiClient.get<MonitorSettings>('/v1/monitor/settings/');
  return response.data;
}

export async function updateMonitorSettings(payload: MonitorSettingsUpdatePayload) {
  const response = await apiClient.put<MonitorSettings>('/v1/monitor/settings/', payload);
  return response.data;
}

export async function listMonitorBatches(params: MonitorBatchListParams = {}) {
  const searchParams = new URLSearchParams();

  if (params.page) {
    searchParams.set('page', String(params.page));
  }

  if (params.pageSize) {
    searchParams.set('page_size', String(params.pageSize));
  }

  const normalizedSearch = params.search?.trim();
  if (normalizedSearch) {
    searchParams.set('search', normalizedSearch);
  }

  const queryString = searchParams.toString();
  const response = await apiClient.get<MonitorBatchListResponse>(
    `/v1/batches/${queryString ? `?${queryString}` : ''}`,
  );

  return response.data;
}

export async function getMonitorBatchStatus(batchId: string) {
  const response = await apiClient.get<MonitorBatchStatusPayload>(
    `/v1/batches/${encodeURIComponent(batchId)}/status/`,
  );

  return response.data;
}

export async function listMonitorBatchSamples(batchId: string) {
  const response = await apiClient.get<MonitorBatchSample[]>(
    `/v1/batches/${encodeURIComponent(batchId)}/samples/`,
  );

  return response.data;
}

export async function pauseMonitorBatch(batchId: string) {
  const response = await apiClient.post<{ batch_id: string; status: MonitorBatchStatus }>(
    `/v1/batches/${encodeURIComponent(batchId)}/pause/`,
  );

  return response.data;
}

export async function rerunMonitorBatch(batchId: string, payload: MonitorBatchRerunPayload) {
  const response = await apiClient.post<MonitorBatchRerunResponse>(
    `/v1/batches/${encodeURIComponent(batchId)}/rerun/`,
    payload,
  );

  return response.data;
}

export async function deleteMonitorBatch(batchId: string) {
  await apiClient.delete(`/v1/batches/${encodeURIComponent(batchId)}/`);
}

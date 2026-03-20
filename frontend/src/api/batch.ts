import apiClient from './axios';

export type BatchDetail = {
  batch_id: string;
  pipeline_id: string;
  pipeline_abbreviation: string;
  pipeline_name: string;
  created_by: string;
  project_id: number | null;
  project_name: string | null;
  status: string;
  output_dir: string;
  sif_path: string;
  work_sh_path: string;
  log_path: string;
  parameters: Record<string, unknown>;
  pid: number | null;
  celery_task_id: string | null;
  completed_samples: number;
  failed_samples: number;
  total_samples: number;
  progress_percentage: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  last_heartbeat: string | null;
  run_time_seconds: number;
};

export type BatchSample = {
  sample_id: string;
  status: string;
  log_path: string;
  result_dir: string;
  report_path: string;
  started_at: string | null;
  completed_at: string | null;
  license_deducted: boolean;
};

export type BatchRerunPayload = {
  sample_ids: string[];
};

export type BatchDeleteSamplesPayload = {
  sample_ids: string[];
};

export type BatchRerunResponse = {
  batch_id: string;
  status: string;
  total_samples: number;
};

export type BatchDeleteSamplesResponse = {
  deleted: number;
};

export function getBatchDetailQueryKey(batchId: string) {
  return ['batches', 'detail', batchId] as const;
}

export function getBatchSamplesQueryKey(batchId: string) {
  return ['batches', 'samples', batchId] as const;
}

export async function getBatchDetail(batchId: string) {
  const response = await apiClient.get<BatchDetail>(`/v1/batches/${encodeURIComponent(batchId)}/`);
  return response.data;
}

export async function listBatchSamples(batchId: string) {
  const response = await apiClient.get<BatchSample[]>(`/v1/batches/${encodeURIComponent(batchId)}/samples/`);
  return response.data;
}

export async function rerunBatchSamples(batchId: string, payload: BatchRerunPayload) {
  const response = await apiClient.post<BatchRerunResponse>(
    `/v1/batches/${encodeURIComponent(batchId)}/rerun/`,
    payload,
  );

  return response.data;
}

export async function deleteBatchSamples(batchId: string, payload: BatchDeleteSamplesPayload) {
  const response = await apiClient.delete<BatchDeleteSamplesResponse>(
    `/v1/batches/${encodeURIComponent(batchId)}/samples/`,
    {
      data: payload,
    },
  );

  return response.data;
}

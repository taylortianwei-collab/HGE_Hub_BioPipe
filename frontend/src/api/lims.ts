import apiClient from './axios';

export const LIMS_CONFIGS_QUERY_KEY = ['lims', 'configs'] as const;

export type LimsConfigRecord = {
  id: number;
  name: string;
  base_url: string;
  auth_type: string;
  credentials: Record<string, unknown>;
  is_active: boolean;
  created_by_email: string;
  created_at: string;
};

export type LimsConfigPayload = {
  name: string;
  base_url: string;
  auth_type: string;
  credentials: Record<string, unknown>;
  is_active: boolean;
};

export async function listLimsConfigs() {
  const response = await apiClient.get<LimsConfigRecord[]>('/v1/lims/configs/');
  return response.data;
}

export async function createLimsConfig(payload: LimsConfigPayload) {
  const response = await apiClient.post<LimsConfigRecord>('/v1/lims/configs/', payload);
  return response.data;
}

export async function updateLimsConfig(configId: number, payload: Partial<LimsConfigPayload>) {
  const response = await apiClient.put<LimsConfigRecord>(`/v1/lims/configs/${configId}/`, payload);
  return response.data;
}

export async function deleteLimsConfig(configId: number) {
  await apiClient.delete(`/v1/lims/configs/${configId}/`);
}

export async function testLimsConfig(configId: number) {
  const response = await apiClient.post<{ detail: string }>(`/v1/lims/configs/${configId}/test/`);
  return response.data;
}

export async function syncLimsConfig(configId: number) {
  const response = await apiClient.post<{ detail: string }>(`/v1/lims/configs/${configId}/sync/`);
  return response.data;
}

export async function syncAllLimsConfigs() {
  const response = await apiClient.post<{ detail: string }>('/v1/lims/sync/');
  return response.data;
}

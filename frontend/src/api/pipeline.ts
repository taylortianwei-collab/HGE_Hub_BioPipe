import apiClient from './axios';
import type {
  LicenseImportResponse,
  PipelineCardItem,
  PipelineImportResponse,
  PipelineLicenseBalance,
  PipelineListItem,
  PipelineTopUpPayload,
  PipelineTopUpResponse,
} from '../types/pipeline';

export const PIPELINE_QUERY_KEY = ['pipelines', 'cards'] as const;

export async function listPipelines() {
  const response = await apiClient.get<PipelineListItem[]>('/v1/pipelines/');
  return response.data;
}

export async function getPipelineLicenseBalance(pipelineId: string) {
  const response = await apiClient.get<PipelineLicenseBalance>(
    `/v1/pipelines/${encodeURIComponent(pipelineId)}/license/`,
  );
  return response.data;
}

export function getPipelineIconUrl(pipelineId: string) {
  return `/api/v1/pipelines/${encodeURIComponent(pipelineId)}/icon/`;
}

export async function listPipelineCards(): Promise<PipelineCardItem[]> {
  const pipelines = await listPipelines();
  const balances = await Promise.all(
    pipelines.map((pipeline) => getPipelineLicenseBalance(pipeline.pipeline_id)),
  );

  return pipelines.map((pipeline, index) => ({
    ...pipeline,
    icon_url: getPipelineIconUrl(pipeline.pipeline_id),
    license: balances[index],
  }));
}

export async function importPipelineFile(file: File) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await apiClient.post<PipelineImportResponse>('/v1/pipelines/import/', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });

  return response.data;
}

export async function importLicenseFile(file: File) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await apiClient.post<LicenseImportResponse>('/v1/licenses/import/', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });

  return response.data;
}

export async function deletePipelineById(pipelineId: string) {
  await apiClient.delete(`/v1/pipelines/${encodeURIComponent(pipelineId)}/`);
}

export async function requestPipelineTopUp(pipelineId: string, payload: PipelineTopUpPayload = {}) {
  const response = await apiClient.post<PipelineTopUpResponse>(
    `/v1/pipelines/${encodeURIComponent(pipelineId)}/license/topup-request/`,
    payload,
  );

  return response.data;
}

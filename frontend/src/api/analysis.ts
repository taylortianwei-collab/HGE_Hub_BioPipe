import apiClient from './axios';
import type {
  AnalysisPreviewPayload,
  AnalysisPreviewResponse,
  AnalysisTriggerPayload,
  AnalysisTriggerResponse,
  PipelineDefaultsResponse,
} from '../types/analysis';

function createMultipartConfig() {
  return {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  };
}

function appendJsonField(formData: FormData, key: string, value: unknown) {
  formData.append(key, JSON.stringify(value ?? {}));
}

export async function getPipelineDefaults(pipelineId: string) {
  const response = await apiClient.get<PipelineDefaultsResponse>(
    `/v1/analysis/pipelines/${encodeURIComponent(pipelineId)}/defaults/`,
  );

  return response.data;
}

export async function previewAnalysis(payload: AnalysisPreviewPayload) {
  const formData = new FormData();
  formData.append('pipeline_id', payload.pipeline_id);
  formData.append('sample_file', payload.sample_file);
  appendJsonField(formData, 'params', payload.params ?? {});

  const response = await apiClient.post<AnalysisPreviewResponse>(
    '/v1/analysis/preview/',
    formData,
    createMultipartConfig(),
  );

  return response.data;
}

export async function triggerAnalysis(payload: AnalysisTriggerPayload) {
  const formData = new FormData();

  if (payload.pipeline_id) {
    formData.append('pipeline_id', payload.pipeline_id);
  }

  formData.append('sample_file', payload.sample_file);
  formData.append('output_dir', payload.output_dir);
  formData.append('sif_path', payload.sif_path);
  appendJsonField(formData, 'params', payload.params ?? {});

  if (payload.params_per_pipeline) {
    appendJsonField(formData, 'params_per_pipeline', payload.params_per_pipeline);
  }

  const response = await apiClient.post<AnalysisTriggerResponse>(
    '/v1/analysis/trigger/',
    formData,
    createMultipartConfig(),
  );

  return response.data;
}

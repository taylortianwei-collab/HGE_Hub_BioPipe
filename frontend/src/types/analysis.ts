export type AnalysisParameterValue =
  | string
  | number
  | boolean
  | null
  | AnalysisParameterObject
  | AnalysisParameterValue[];

export type AnalysisParameterObject = {
  [key: string]: AnalysisParameterValue;
};

export type AnalysisParameters = AnalysisParameterObject & {
  profile?: string;
  params?: AnalysisParameterObject;
};

export type PipelineDefaultsResponse = {
  parameters: AnalysisParameters;
};

export type AnalysisSamplePreviewRow = {
  sample_id: string;
  fastq_1: string;
  fastq_2: string;
  [key: string]: string;
};

export type AnalysisPreviewPayload = {
  pipeline_id: string;
  sample_file: File;
  params?: AnalysisParameters;
};

export type AnalysisPreviewResponse = {
  samples: AnalysisSamplePreviewRow[];
  parameters: AnalysisParameters;
};

export type AnalysisTriggerPayload = {
  pipeline_id?: string;
  sample_file: File;
  output_dir: string;
  sif_path: string;
  params?: AnalysisParameters;
  params_per_pipeline?: Record<string, AnalysisParameters>;
};

export type AnalysisTriggerBatch = {
  batch_id: string;
  status: string;
  total_samples: number;
  output_dir: string;
  work_sh_path: string;
  log_path: string;
  parameters: AnalysisParameters;
};

export type AnalysisTriggerMultiResponse = {
  batches: AnalysisTriggerBatch[];
};

export type AnalysisTriggerResponse = AnalysisTriggerBatch | AnalysisTriggerMultiResponse;

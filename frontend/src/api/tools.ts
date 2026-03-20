import { AxiosError } from 'axios';
import apiClient from './axios';

export type ApiDownloadResult = {
  blob: Blob;
  filename: string;
};

export type ToolPipelineDefinition = {
  pipeline_id: string;
  abbreviation: string;
  name: string;
  tsv_columns: string[];
};

export type BarcodeTsvPayload = {
  mappingFile: File;
  sampleIdColumn: string;
  barcodeColumn: string;
  fastqPattern: string;
  flowcellId: string;
  laneIds: string[];
  readSuffixes?: string[];
};

export type BarcodePreviewRow = {
  sample_id: string;
  barcode: string;
  lane_id: string;
  fastq_1: string;
  fastq_2: string;
};

export type BarcodeTsvResult = ApiDownloadResult & {
  preview: BarcodePreviewRow[];
};

type DownloadResponseHeaders = Record<string, string | string[] | undefined>;

function extractFilename(headers: DownloadResponseHeaders, fallback: string) {
  const contentDisposition = headers['content-disposition'];
  const rawValue = Array.isArray(contentDisposition) ? contentDisposition[0] : contentDisposition;

  if (!rawValue) {
    return fallback;
  }

  const match = rawValue.match(/filename="?([^";]+)"?/i);
  if (!match?.[1]) {
    return fallback;
  }

  try {
    return decodeURIComponent(match[1]);
  } catch {
    return match[1];
  }
}

function parsePreviewHeader(headers: DownloadResponseHeaders) {
  const previewHeader = headers['x-preview'];
  const rawPreview = Array.isArray(previewHeader) ? previewHeader[0] : previewHeader;

  if (!rawPreview) {
    return [] as BarcodePreviewRow[];
  }

  try {
    return JSON.parse(
      rawPreview
        .replace(/None/g, 'null')
        .replace(/True/g, 'true')
        .replace(/False/g, 'false')
        .replace(/'/g, '"'),
    ) as BarcodePreviewRow[];
  } catch {
    return [] as BarcodePreviewRow[];
  }
}

async function toBlobError(error: unknown, fallback: string) {
  if (error instanceof AxiosError) {
    const responseData = error.response?.data;

    if (responseData instanceof Blob) {
      try {
        const text = await responseData.text();
        const parsed = JSON.parse(text) as { detail?: string };

        return new Error(parsed.detail || fallback);
      } catch {
        return new Error(fallback);
      }
    }
  }

  return error instanceof Error ? error : new Error(fallback);
}

export async function getToolPipelineDefinition(pipelineId: string) {
  const response = await apiClient.get<ToolPipelineDefinition>(
    `/v1/pipelines/${encodeURIComponent(pipelineId)}/`,
  );
  return response.data;
}

export async function downloadTsvTemplate(pipelineId: string): Promise<ApiDownloadResult> {
  try {
    const response = await apiClient.get<Blob>(`/v1/tools/tsv-template/${encodeURIComponent(pipelineId)}/`, {
      responseType: 'blob',
    });

    return {
      blob: response.data,
      filename: extractFilename(response.headers as DownloadResponseHeaders, 'pipeline_template.tsv'),
    } satisfies ApiDownloadResult;
  } catch (error) {
    throw await toBlobError(error, 'Unable to download the TSV template.');
  }
}

export async function generateBarcodeTsv(payload: BarcodeTsvPayload): Promise<BarcodeTsvResult> {
  const formData = new FormData();
  formData.append('mapping_file', payload.mappingFile);
  formData.append('sample_id_column', payload.sampleIdColumn);
  formData.append('barcode_column', payload.barcodeColumn);
  formData.append('fastq_pattern', payload.fastqPattern);
  formData.append('flowcell_id', payload.flowcellId);
  payload.laneIds.forEach((laneId) => formData.append('lane_ids', laneId));
  payload.readSuffixes?.forEach((suffix) => formData.append('read_suffixes', suffix));

  try {
    const response = await apiClient.post<Blob>('/v1/tools/barcode-tsv-generate/', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      responseType: 'blob',
    });

    return {
      blob: response.data,
      filename: extractFilename(response.headers as DownloadResponseHeaders, 'barcode_sample.tsv'),
      preview: parsePreviewHeader(response.headers as DownloadResponseHeaders),
    } satisfies BarcodeTsvResult;
  } catch (error) {
    throw await toBlobError(error, 'Unable to generate the barcode TSV file.');
  }
}

export async function mergeExpressionFiles(
  files: File[],
  idColumn: string,
  valueColumn: string,
): Promise<ApiDownloadResult> {
  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));
  formData.append('id_column', idColumn);
  formData.append('value_column', valueColumn);

  try {
    const response = await apiClient.post<Blob>('/v1/tools/merge-expression/', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      responseType: 'blob',
    });

    return {
      blob: response.data,
      filename: extractFilename(response.headers as DownloadResponseHeaders, 'merged_expression.xlsx'),
    } satisfies ApiDownloadResult;
  } catch (error) {
    throw await toBlobError(error, 'Unable to merge the expression files.');
  }
}

export async function mergeVcfFiles(files: File[]): Promise<ApiDownloadResult> {
  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));

  try {
    const response = await apiClient.post<Blob>('/v1/tools/merge-vcf/', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      responseType: 'blob',
    });

    return {
      blob: response.data,
      filename: extractFilename(response.headers as DownloadResponseHeaders, 'merged_variants.vcf'),
    } satisfies ApiDownloadResult;
  } catch (error) {
    throw await toBlobError(error, 'Unable to merge the VCF files.');
  }
}

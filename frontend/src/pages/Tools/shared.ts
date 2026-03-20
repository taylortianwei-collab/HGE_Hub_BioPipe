import { AxiosError } from 'axios';
import type { UploadFile } from 'antd';
import type { MonitorBatchColumnKey } from '../../api/monitor';

export const MONITOR_PAGE_SIZE_OPTIONS = [20, 50, 100] as const;

export const DEFAULT_MONITOR_COLUMN_LABELS: Record<MonitorBatchColumnKey, string> = {
  batch_id: 'Batch ID',
  pipeline_abbreviation: 'Pipeline',
  created_by: 'Created By',
  project_id: 'Project',
  status: 'Status',
  completed_samples: 'Completed',
  failed_samples: 'Failed',
  total_samples: 'Total',
  progress_percentage: 'Progress',
  created_at: 'Created',
  started_at: 'Started',
  completed_at: 'Completed',
  run_time_seconds: 'Run Time',
};

export const MONITOR_COLUMN_OPTIONS: Array<{
  key: MonitorBatchColumnKey;
  helper: string;
}> = [
  { key: 'batch_id', helper: 'Primary batch identifier.' },
  { key: 'pipeline_abbreviation', helper: 'Short pipeline code shown on the monitor.' },
  { key: 'created_by', helper: 'Operator email who created the batch.' },
  { key: 'project_id', helper: 'Linked project reference when present.' },
  { key: 'status', helper: 'Current batch state.' },
  { key: 'completed_samples', helper: 'Completed sample count.' },
  { key: 'failed_samples', helper: 'Failed sample count.' },
  { key: 'total_samples', helper: 'Total sample count.' },
  { key: 'progress_percentage', helper: 'Computed progress percentage.' },
  { key: 'created_at', helper: 'Batch creation timestamp.' },
  { key: 'started_at', helper: 'Execution start timestamp.' },
  { key: 'completed_at', helper: 'Execution completion timestamp.' },
  { key: 'run_time_seconds', helper: 'Total run time in seconds.' },
];

export type ExpressionPreviewResult = {
  columns: string[];
  rows: Array<{
    key: string;
    id: string;
    values: Record<string, string>;
  }>;
  unsupportedFiles: string[];
};

export type VcfPreviewSummary = {
  fileCount: number;
  samples: string[];
  totalVariants: number;
};

const dateTimeFormatter = new Intl.DateTimeFormat('en-US', {
  dateStyle: 'medium',
  timeStyle: 'short',
});

function readFileAsText(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();

    reader.onerror = () => {
      reject(new Error(`Unable to read ${file.name}.`));
    };

    reader.onload = () => {
      resolve(typeof reader.result === 'string' ? reader.result : '');
    };

    reader.readAsText(file);
  });
}

function detectDelimiter(content: string, filename: string) {
  const lowerName = filename.toLowerCase();

  if (lowerName.endsWith('.tsv') || lowerName.endsWith('.txt')) {
    return '\t';
  }

  const firstLine = content.split(/\r?\n/, 1)[0] ?? '';
  if (firstLine.includes('\t')) {
    return '\t';
  }

  return ',';
}

function splitDelimitedLine(line: string, delimiter: string) {
  const cells: string[] = [];
  let current = '';
  let isQuoted = false;

  for (let index = 0; index < line.length; index += 1) {
    const character = line[index];

    if (character === '"') {
      if (isQuoted && line[index + 1] === '"') {
        current += '"';
        index += 1;
      } else {
        isQuoted = !isQuoted;
      }
      continue;
    }

    if (character === delimiter && !isQuoted) {
      cells.push(current.trim());
      current = '';
      continue;
    }

    current += character;
  }

  cells.push(current.trim());
  return cells;
}

function getFileBasename(filename: string) {
  const lastDotIndex = filename.lastIndexOf('.');
  return lastDotIndex > 0 ? filename.slice(0, lastDotIndex) : filename;
}

function applyPatternValue(pattern: string, token: string, value: string) {
  return pattern.split(token).join(value);
}

function isDelimitedFile(filename: string) {
  const lowerName = filename.toLowerCase();
  return lowerName.endsWith('.csv') || lowerName.endsWith('.tsv') || lowerName.endsWith('.txt');
}

function resolvePreviewColumnIndex(column: string, headers: string[]) {
  const trimmed = column.trim();
  const numericIndex = Number(trimmed);

  if (Number.isInteger(numericIndex) && numericIndex > 0) {
    const zeroBasedIndex = numericIndex - 1;
    return zeroBasedIndex < headers.length ? zeroBasedIndex : -1;
  }

  return headers.findIndex((header) => header === trimmed);
}

export function formatDateTime(value: string | null | undefined) {
  if (!value) {
    return '-';
  }

  const parsedDate = new Date(value);
  if (Number.isNaN(parsedDate.getTime())) {
    return '-';
  }

  return dateTimeFormatter.format(parsedDate);
}

export function formatDisplayValue(value: unknown) {
  if (value === null || value === undefined || value === '') {
    return '-';
  }

  return String(value);
}

export function getErrorMessage(error: unknown, fallback: string) {
  if (error instanceof AxiosError) {
    const responseData = error.response?.data;

    if (typeof responseData === 'string') {
      return responseData;
    }

    if (
      responseData &&
      typeof responseData === 'object' &&
      'detail' in responseData &&
      typeof responseData.detail === 'string'
    ) {
      return responseData.detail;
    }
  }

  if (error instanceof Error && error.message) {
    return error.message;
  }

  return fallback;
}

export function downloadBlob(blob: Blob, filename: string) {
  const downloadUrl = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = downloadUrl;
  anchor.download = filename;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();

  window.setTimeout(() => {
    URL.revokeObjectURL(downloadUrl);
  }, 0);
}

export function getNativeFiles(fileList: UploadFile[]): File[] {
  const files: File[] = [];

  fileList.forEach((file) => {
    if (file.originFileObj) {
      files.push(file.originFileObj as File);
    }
  });

  return files;
}

export function parseDelimitedText(content: string, filename: string) {
  const normalizedContent = content.replace(/^\uFEFF/, '');
  const delimiter = detectDelimiter(normalizedContent, filename);
  const lines = normalizedContent
    .split(/\r?\n/)
    .map((line) => line.trimEnd())
    .filter((line) => line.trim().length > 0);

  if (lines.length === 0) {
    return {
      headers: [] as string[],
      rows: [] as string[][],
    };
  }

  const [headerLine, ...dataLines] = lines;
  const headers = splitDelimitedLine(headerLine, delimiter);
  const rows = dataLines.map((line) => splitDelimitedLine(line, delimiter));

  return {
    headers,
    rows,
  };
}

export async function readTableHeaders(file: File) {
  if (!isDelimitedFile(file.name)) {
    return [] as string[];
  }

  const content = await readFileAsText(file);
  return parseDelimitedText(content, file.name).headers;
}

export function buildTsvContent(columns: string[], rows: Array<Record<string, string>>) {
  const lines = [columns.join('\t')];

  rows.forEach((row) => {
    lines.push(columns.map((column) => row[column] ?? '').join('\t'));
  });

  return `${lines.join('\n')}\n`;
}

export async function buildBarcodePreviewFromDelimitedFile(
  file: File,
  sampleIdColumn: string,
  barcodeColumn: string,
  fastqPattern: string,
  flowcellId: string,
  laneIds: string[],
  readSuffixes: string[],
) {
  if (!isDelimitedFile(file.name)) {
    return [] as Array<Record<string, string>>;
  }

  const content = await readFileAsText(file);
  const parsedTable = parseDelimitedText(content, file.name);
  const sampleIndex = resolvePreviewColumnIndex(sampleIdColumn, parsedTable.headers);
  const barcodeIndex = resolvePreviewColumnIndex(barcodeColumn, parsedTable.headers);

  if (sampleIndex < 0 || barcodeIndex < 0) {
    throw new Error('Unable to build a barcode preview because the selected columns were not found.');
  }

  return parsedTable.rows.flatMap((row) => {
    const sampleId = row[sampleIndex] ?? '';
    const barcode = row[barcodeIndex] ?? '';

    if (!sampleId || !barcode) {
      return [];
    }

    return laneIds.map((laneId) => ({
      sample_id: sampleId,
      barcode,
      lane_id: laneId,
      fastq_1: applyPatternValue(
        applyPatternValue(
          applyPatternValue(applyPatternValue(fastqPattern, '{flowcell_id}', flowcellId), '{lane_id}', laneId),
          '{barcode_id}',
          barcode,
        ),
        '{read}',
        readSuffixes[0] ?? '1',
      ),
      fastq_2: applyPatternValue(
        applyPatternValue(
          applyPatternValue(applyPatternValue(fastqPattern, '{flowcell_id}', flowcellId), '{lane_id}', laneId),
          '{barcode_id}',
          barcode,
        ),
        '{read}',
        readSuffixes[1] ?? '2',
      ),
    }));
  });
}

export async function buildExpressionPreview(files: File[], idColumn: string, valueColumn: string) {
  const fileColumns: string[] = [];
  const fileValues: Array<Record<string, string>> = [];
  const allIds = new Set<string>();
  const unsupportedFiles: string[] = [];

  for (const file of files) {
    if (!isDelimitedFile(file.name)) {
      unsupportedFiles.push(file.name);
      continue;
    }

    const content = await readFileAsText(file);
    const parsedTable = parseDelimitedText(content, file.name);
    const idIndex = resolvePreviewColumnIndex(idColumn, parsedTable.headers);
    const valueIndex = resolvePreviewColumnIndex(valueColumn, parsedTable.headers);

    if (idIndex < 0 || valueIndex < 0) {
      throw new Error(`Unable to preview ${file.name} because one or more selected columns were not found.`);
    }

    const values: Record<string, string> = {};
    parsedTable.rows.forEach((row) => {
      const id = row[idIndex] ?? '';
      const value = row[valueIndex] ?? '';

      if (id) {
        values[id] = value || '-';
        allIds.add(id);
      }
    });

    fileColumns.push(getFileBasename(file.name));
    fileValues.push(values);
  }

  const rows = Array.from(allIds)
    .sort((left, right) => left.localeCompare(right))
    .map((id) => ({
      key: id,
      id,
      values: fileColumns.reduce<Record<string, string>>((accumulator, columnName, index) => {
        accumulator[columnName] = fileValues[index][id] ?? '-';
        return accumulator;
      }, {}),
    }));

  return {
    columns: fileColumns,
    rows,
    unsupportedFiles,
  } satisfies ExpressionPreviewResult;
}

export async function buildVcfPreviewSummary(files: File[]) {
  const samples = new Set<string>();
  const variants = new Set<string>();

  for (const file of files) {
    const content = await readFileAsText(file);
    const lines = content.split(/\r?\n/);

    let fileSamples: string[] = [];

    lines.forEach((line) => {
      if (!line) {
        return;
      }

      if (line.startsWith('#CHROM')) {
        const cells = line.split('\t');
        fileSamples = cells.slice(9);
        return;
      }

      if (line.startsWith('#')) {
        return;
      }

      const cells = line.split('\t');
      if (cells.length >= 5) {
        variants.add([cells[0], cells[1], cells[3], cells[4]].join(':'));
      }
    });

    if (fileSamples.length === 0) {
      fileSamples = [getFileBasename(file.name)];
    }

    fileSamples.forEach((sample) => samples.add(sample));
  }

  return {
    fileCount: files.length,
    samples: Array.from(samples).sort((left, right) => left.localeCompare(right)),
    totalVariants: variants.size,
  } satisfies VcfPreviewSummary;
}

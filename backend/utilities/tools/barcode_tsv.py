# pyright: reportMissingImports=false
from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import load_workbook


def parse_mapping_file(
    file_content: bytes,
    filename: str,
    sample_id_column: str | int,
    barcode_column: str | int,
) -> list[dict[str, str]]:
    """
    Parse mapping file and extract sample_id and barcode columns.
    
    Args:
        file_content: Raw file bytes
        filename: Original filename (for format detection)
        sample_id_column: Column name or 1-based index
        barcode_column: Column name or 1-based index
        
    Returns:
        List of dicts with 'sample_id' and 'barcode' keys
    """
    ext = filename.lower().split('.')[-1] if '.' in filename else ''
    
    if ext == 'xlsx':
        return _parse_xlsx(file_content, sample_id_column, barcode_column)
    else:
        return _parse_delimited(file_content, ext, sample_id_column, barcode_column)


def _parse_xlsx(
    file_content: bytes,
    sample_id_column: str | int,
    barcode_column: str | int,
) -> list[dict[str, str]]:
    wb = load_workbook(io.BytesIO(file_content), read_only=True)
    ws = wb.active
    
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    
    header = [str(cell) if cell else '' for cell in rows[0]]
    data_rows = rows[1:] if len(rows) > 1 else []
    
    sample_col_idx = _resolve_column_index(sample_id_column, header)
    barcode_col_idx = _resolve_column_index(barcode_column, header)
    
    if sample_col_idx is None:
        raise ValueError(f"Sample ID column '{sample_id_column}' not found")
    if barcode_col_idx is None:
        raise ValueError(f"Barcode column '{barcode_column}' not found")
    
    results = []
    for row in data_rows:
        if len(row) > max(sample_col_idx, barcode_col_idx):
            sample_id = str(row[sample_col_idx]) if row[sample_col_idx] else ''
            barcode = str(row[barcode_col_idx]) if row[barcode_col_idx] else ''
            if sample_id and barcode:
                results.append({'sample_id': sample_id, 'barcode': barcode})
    
    return results


def _parse_delimited(
    file_content: bytes,
    ext: str,
    sample_id_column: str | int,
    barcode_column: str | int,
) -> list[dict[str, str]]:
    text = file_content.decode('utf-8')
    delimiter = '\t' if ext == 'tsv' else ','
    
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = list(reader)
    if not rows:
        return []
    
    header = rows[0]
    data_rows = rows[1:] if len(rows) > 1 else []
    
    sample_col_idx = _resolve_column_index(sample_id_column, header)
    barcode_col_idx = _resolve_column_index(barcode_column, header)
    
    if sample_col_idx is None:
        raise ValueError(f"Sample ID column '{sample_id_column}' not found")
    if barcode_col_idx is None:
        raise ValueError(f"Barcode column '{barcode_column}' not found")
    
    results = []
    for row in data_rows:
        if len(row) > max(sample_col_idx, barcode_col_idx):
            sample_id = row[sample_col_idx].strip() if row[sample_col_idx] else ''
            barcode = row[barcode_col_idx].strip() if row[barcode_col_idx] else ''
            if sample_id and barcode:
                results.append({'sample_id': sample_id, 'barcode': barcode})
    
    return results


def _resolve_column_index(column: str | int, header: list[str]) -> int | None:
    if isinstance(column, int):
        idx = column - 1
        if 0 <= idx < len(header):
            return idx
        return None
    
    if isinstance(column, str):
        try:
            numeric_idx = int(column)
            idx = numeric_idx - 1
            if 0 <= idx < len(header):
                return idx
        except ValueError:
            pass
    
    for i, h in enumerate(header):
        if h.strip().lower() == column.strip().lower():
            return i
    return None


def generate_barcode_tsv(
    file_content: bytes,
    filename: str,
    sample_id_column: str | int,
    barcode_column: str | int,
    fastq_pattern: str,
    flowcell_id: str,
    lane_ids: list[str],
    read_suffixes: list[str] | None = None,
) -> dict[str, Any]:
    """
    Generate a TSV file from uploaded mapping file with lane expansion.
    
    Args:
        file_content: Raw uploaded file bytes
        filename: Original filename
        sample_id_column: Column name or 1-based index for sample IDs
        barcode_column: Column name or 1-based index for barcodes
        fastq_pattern: Pattern with {flowcell_id}, {lane_id}, {barcode_id}, {read}
        flowcell_id: Flowcell identifier string
        lane_ids: List of lane IDs (e.g., ["L001", "L002"])
        read_suffixes: List of read suffixes (default ["1", "2"])
        
    Returns:
        Dictionary with 'content' (TSV string), 'preview' (list), 'total_rows'
    """
    if read_suffixes is None:
        read_suffixes = ["1", "2"]
    
    mappings = parse_mapping_file(file_content, filename, sample_id_column, barcode_column)
    
    lines = ["sample_id\tfastq_1\tfastq_2"]
    preview = []
    
    for mapping in mappings:
        sample_id = mapping['sample_id']
        barcode = mapping['barcode']
        
        for lane_id in lane_ids:
            fastq_paths = []
            for read_suffix in read_suffixes:
                path = fastq_pattern.replace('{flowcell_id}', flowcell_id)
                path = path.replace('{lane_id}', lane_id)
                path = path.replace('{barcode_id}', barcode)
                path = path.replace('{read}', read_suffix)
                fastq_paths.append(path)
            
            fastq_1 = fastq_paths[0] if len(fastq_paths) > 0 else ''
            fastq_2 = fastq_paths[1] if len(fastq_paths) > 1 else ''
            
            lines.append(f"{sample_id}\t{fastq_1}\t{fastq_2}")
            preview.append({
                "sample_id": sample_id,
                "barcode": barcode,
                "lane_id": lane_id,
                "fastq_1": fastq_1,
                "fastq_2": fastq_2,
            })
    
    content = "\n".join(lines) + "\n"
    
    return {
        "content": content,
        "preview": preview,
        "total_rows": len(preview),
    }

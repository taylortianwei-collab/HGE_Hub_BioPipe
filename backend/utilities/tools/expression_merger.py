# pyright: reportMissingImports=false
from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import Workbook, load_workbook


def parse_expression_file(
    file_content: bytes,
    filename: str,
    id_column: str | int,
    value_column: str | int,
) -> dict[str, Any]:
    """
    Parse a single expression file and extract ID-value pairs.
    
    Returns dict with 'id_values' (dict of id -> value) and 'filename'.
    """
    ext = filename.lower().split('.')[-1] if '.' in filename else ''
    
    if ext == 'xlsx':
        return _parse_xlsx_expression(file_content, filename, id_column, value_column)
    else:
        return _parse_delimited_expression(file_content, ext, filename, id_column, value_column)


def _parse_xlsx_expression(
    file_content: bytes,
    filename: str,
    id_column: str | int,
    value_column: str | int,
) -> dict[str, Any]:
    wb = load_workbook(io.BytesIO(file_content), read_only=True)
    ws = wb.active
    
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {'id_values': {}, 'filename': filename}
    
    header = [str(cell) if cell else '' for cell in rows[0]]
    data_rows = rows[1:] if len(rows) > 1 else []
    
    id_col_idx = _resolve_column_index(id_column, header)
    value_col_idx = _resolve_column_index(value_column, header)
    
    if id_col_idx is None:
        raise ValueError(f"ID column '{id_column}' not found in {filename}")
    if value_col_idx is None:
        raise ValueError(f"Value column '{value_column}' not found in {filename}")
    
    id_values = {}
    for row in data_rows:
        if len(row) > max(id_col_idx, value_col_idx):
            row_id = str(row[id_col_idx]).strip() if row[id_col_idx] else ''
            row_value = str(row[value_col_idx]).strip() if row[value_col_idx] else ''
            if row_id:
                id_values[row_id] = row_value
    
    return {'id_values': id_values, 'filename': filename}


def _parse_delimited_expression(
    file_content: bytes,
    ext: str,
    filename: str,
    id_column: str | int,
    value_column: str | int,
) -> dict[str, Any]:
    text = file_content.decode('utf-8')
    delimiter = '\t' if ext == 'tsv' else ','
    
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = list(reader)
    if not rows:
        return {'id_values': {}, 'filename': filename}
    
    header = rows[0]
    data_rows = rows[1:] if len(rows) > 1 else []
    
    id_col_idx = _resolve_column_index(id_column, header)
    value_col_idx = _resolve_column_index(value_column, header)
    
    if id_col_idx is None:
        raise ValueError(f"ID column '{id_column}' not found in {filename}")
    if value_col_idx is None:
        raise ValueError(f"Value column '{value_column}' not found in {filename}")
    
    id_values = {}
    for row in data_rows:
        if len(row) > max(id_col_idx, value_col_idx):
            row_id = row[id_col_idx].strip() if row[id_col_idx] else ''
            row_value = row[value_col_idx].strip() if row[value_col_idx] else ''
            if row_id:
                id_values[row_id] = row_value
    
    return {'id_values': id_values, 'filename': filename}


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


def _get_file_basename(filename: str) -> str:
    name = filename
    for ext in ['.xlsx', '.tsv', '.csv']:
        if name.lower().endswith(ext):
            name = name[:-len(ext)]
            break
    return name


def merge_expression_files(
    files_data: list[tuple[bytes, str]],
    id_column: str | int,
    value_column: str | int,
    output_name: str = "merged_expression",
) -> dict[str, Any]:
    """
    Merge multiple expression files into a single Excel workbook.
    
    Rows = union of all IDs across files.
    Columns = file basenames.
    Missing values filled with "-".
    
    Args:
        files_data: List of (file_content, filename) tuples
        id_column: Column name or 1-based index for IDs
        value_column: Column name or 1-based index for values
        output_name: Base name for output file
        
    Returns:
        Dictionary with 'content' (bytes) and 'filename'
    """
    all_ids = set()
    file_data = []
    
    for file_content, filename in files_data:
        parsed = parse_expression_file(file_content, filename, id_column, value_column)
        all_ids.update(parsed['id_values'].keys())
        file_data.append({
            'id_values': parsed['id_values'],
            'column_name': _get_file_basename(filename),
        })
    
    sorted_ids = sorted(all_ids)
    column_names = [fd['column_name'] for fd in file_data]
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Merged"
    
    header = ['ID'] + column_names
    for col_idx, header_val in enumerate(header, start=1):
        ws.cell(row=1, column=col_idx, value=header_val)
    
    for row_idx, row_id in enumerate(sorted_ids, start=2):
        ws.cell(row=row_idx, column=1, value=row_id)
        for col_idx, fd in enumerate(file_data, start=2):
            value = fd['id_values'].get(row_id, '-')
            ws.cell(row=row_idx, column=col_idx, value=value)
    
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    return {
        "content": buffer.getvalue(),
        "filename": f"{output_name}.xlsx",
        "total_ids": len(sorted_ids),
        "total_files": len(files_data),
    }

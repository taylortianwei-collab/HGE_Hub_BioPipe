# pyright: reportMissingImports=false
from __future__ import annotations

from typing import Any


def parse_vcf_file(file_content: bytes, filename: str) -> dict[str, Any]:
    """
    Parse a VCF file and extract header, samples, and variants.
    
    Args:
        file_content: Raw file bytes
        filename: Original filename
        
    Returns:
        Dictionary with 'meta_lines', 'header_line', 'samples', 'variants'
    """
    text = file_content.decode('utf-8')
    lines = text.strip().split('\n')
    
    meta_lines = []
    header_line = None
    samples = []
    variants = []
    
    for line in lines:
        if line.startswith('##'):
            meta_lines.append(line)
        elif line.startswith('#CHROM'):
            header_line = line
            parts = line.split('\t')
            if len(parts) > 9:
                samples = parts[9:]
        else:
            variants.append(line)
    
    return {
        'meta_lines': meta_lines,
        'header_line': header_line,
        'samples': samples,
        'variants': variants,
        'filename': filename,
    }


def _get_variant_key(variant_line: str) -> str:
    """
    Extract a unique key for a variant (CHROM:POS:REF:ALT).
    """
    parts = variant_line.split('\t')
    if len(parts) >= 5:
        chrom = parts[0]
        pos = parts[1]
        ref = parts[3]
        alt = parts[4]
        return f"{chrom}:{pos}:{ref}:{alt}"
    return variant_line


def _get_genotype(variant_line: str) -> str:
    """
    Extract genotype (sample column) from a variant line.
    """
    parts = variant_line.split('\t')
    if len(parts) > 9:
        return parts[9]
    return './.'


def _get_fixed_columns(variant_line: str) -> list[str]:
    """
    Extract fixed columns (CHROM through FORMAT) from a variant line.
    """
    parts = variant_line.split('\t')
    return parts[:9]


def merge_vcf_files(
    files_data: list[tuple[bytes, str]],
    output_name: str = "merged_variants",
) -> dict[str, Any]:
    """
    Merge multiple VCF files into a single multi-sample VCF.
    
    - Takes meta lines from first file
    - Combines all sample columns
    - Creates union of all variants (keyed by CHROM:POS:REF:ALT)
    - Missing genotypes filled with "./."
    
    Args:
        files_data: List of (file_content, filename) tuples
        output_name: Base name for output file
        
    Returns:
        Dictionary with 'content' (string), 'filename', 'samples', 'total_variants'
    """
    if not files_data:
        return {
            "content": "",
            "filename": f"{output_name}.vcf",
            "samples": [],
            "total_variants": 0,
        }
    
    all_meta_lines = []
    all_samples = []
    variant_data = {}  # key -> {sample_name: genotype, fixed: [...]}
    first_file = True
    
    for file_content, filename in files_data:
        parsed = parse_vcf_file(file_content, filename)
        
        # Collect meta lines from first file
        if first_file:
            all_meta_lines = parsed['meta_lines']
            first_file = False
        
        # Collect sample names
        file_samples = parsed['samples']
        if not file_samples:
            # Use filename (without extension) as sample name if no samples in header
            sample_name = filename.rsplit('.', 1)[0] if '.' in filename else filename
            file_samples = [sample_name]
        
        all_samples.extend(file_samples)
        
        # Process variants
        for variant_line in parsed['variants']:
            if not variant_line.strip():
                continue
            
            key = _get_variant_key(variant_line)
            fixed = _get_fixed_columns(variant_line)
            genotype = _get_genotype(variant_line)
            
            if key not in variant_data:
                variant_data[key] = {
                    'fixed': fixed,
                    'genotypes': {},
                }
            
            # Store genotypes for each sample in this file
            for sample in file_samples:
                variant_data[key]['genotypes'][sample] = genotype
    
    # Build merged VCF content
    output_lines = []
    
    # Add meta lines
    for meta_line in all_meta_lines:
        output_lines.append(meta_line)
    
    # Add header line with all samples
    if not all_samples:
        all_samples = ["SAMPLE"]
    
    header_fixed = ["#CHROM", "POS", "ID", "REF", "ALT", "QUAL", "FILTER", "INFO", "FORMAT"]
    header_line = "\t".join(header_fixed + all_samples)
    output_lines.append(header_line)
    
    # Add variants (sorted by key for deterministic output)
    sorted_keys = sorted(variant_data.keys())
    
    for key in sorted_keys:
        data = variant_data[key]
        fixed = data['fixed']
        genotypes = []
        
        for sample in all_samples:
            genotypes.append(data['genotypes'].get(sample, './.'))
        
        output_lines.append("\t".join(fixed + genotypes))
    
    content = "\n".join(output_lines) + "\n"
    
    return {
        "content": content,
        "filename": f"{output_name}.vcf",
        "samples": all_samples,
        "total_variants": len(variant_data),
    }

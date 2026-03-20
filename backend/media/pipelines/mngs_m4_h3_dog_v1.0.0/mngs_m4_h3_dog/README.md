mNGS Nextflow Pipeline
📌 Overview

This repository provides a Nextflow DSL2-based metagenomic NGS (mNGS) analysis pipeline, designed for clinical and research use.
The pipeline supports single-end and paired-end sequencing data, performs two-stage QC, host read removal, taxonomic and functional profiling, de novo assembly, gene prediction, antimicrobial resistance (AMR) and virulence factor (VF) identification, and RPKM-based quantification.

The workflow is modularized and scalable, suitable for local execution or HPC environments.

🧬 Workflow Summary
Main Analysis Steps

Read merging (for multi-lane inputs)

Read QC and filtering (fastp)

QC1 check (read quality, Q30, yield)

Host read removal

QC2 check (host contamination rate)

Taxonomic profiling (MetaPhlAn)

Functional profiling (HUMAnN)

Pathway analysis

De novo assembly (MEGAHIT)

Gene prediction

AMR gene identification

Virulence factor identification

Gene-level RPKM calculation

RPKM annotation for AMR and VF results

Samples failing QC1 or QC2 are automatically filtered out and reported.

🗺️ Workflow Diagram (Logical Order)
RAW READS
   │
   ├─ MERGE_READS
   │
   ├─ FASTP
   │    └─ QC_FASTP (QC1)
   │          ├─ PASS ──► REMOVE_HOST
   │          │             └─ QC_RMHOST (QC2)
   │          │                   ├─ PASS ──► downstream analysis
   │          │                   └─ FAIL (log only)
   │          └─ FAIL (log only)
   │
   ├─ HUMANN + MetaPhlAn
   ├─ PATHWAY
   ├─ ASSEMBLY
   ├─ GENE PREDICTION
   ├─ AMR / VF IDENTIFICATION
   └─ RPKM CALCULATION & ANNOTATION

📂 Input Requirements
Sample Sheet (--samplesheet)

A TSV file with the following format:

sample_id    r1.fastq.gz                r2.fastq.gz
S01          data/S01_R1.fastq.gz       data/S01_R2.fastq.gz
S02          data/S02_R1.fastq.gz       .


Supports paired-end and single-end data

Multiple rows with the same sample_id are allowed (e.g. multi-lane)

Use . or NA in column 3 to indicate single-end data

🚀 Running the Pipeline
Basic Execution
nextflow run main.nf \
    -profile local \
    --samplesheet test.tsv \
    --outdir results

Example Wrapper Script

The repository provides a reference run script:

/share/Data01/tianwei/00_Bin/nextflow run main.nf \
    -profile local \
    -resume \
    -with-report \
    -with-trace \
    -bg \
    --outdir test_out_20251114 \
    -work-dir tmp \
    --samplesheet test.tsv > test.log

⚙️ Configuration

Pipeline behavior is controlled via:

nextflow.config

profile selection (-profile local / slurm / docker, etc.)

Typical configurable parameters include:

Reference databases

QC thresholds

Host genome index

Thread / memory settings per module

⚠️ Ensure reference databases are correctly configured before running.

🧪 QC Strategy
QC1 – Read Quality Control

Performed after fastp, checks include:

Read quality

Q30 rate

Clean read yield

Failing samples are excluded from downstream analysis.

QC2 – Host Contamination Control

Performed after host read removal, checks include:

Host read percentage

Failing samples are excluded from downstream analysis.

All QC failures are logged with explicit failure reasons.

📤 Outputs

The pipeline generates:

Cleaned FASTQ files

Host-removed reads

Taxonomic profiles

Functional profiles

Pathway abundance tables

Assembled contigs

Predicted genes

AMR and VF annotation tables

Gene-level RPKM tables

AMR/VF tables with RPKM annotation

Nextflow execution reports (report.html, trace.txt)

All outputs are organized under --outdir.

🧱 Pipeline Structure
flow-package/
├── main.nf
├── nextflow.config
├── work.sh
├── modules/
│   ├── merge_reads.nf
│   ├── fastp.nf
│   ├── remove_host.nf
│   ├── qc_fastp.nf
│   ├── qc_rmhost.nf
│   ├── assembly.nf
│   ├── predict_genes.nf
│   ├── amrfinder.nf
│   ├── vffinder.nf
│   ├── metaphlan_humann.nf
│   ├── pathway.nf
│   ├── rpkm_calc.nf
│   └── add_rpkm_to_features.nf

🛠️ Dependencies

Nextflow (DSL2)

fastp

MetaPhlAn

HUMAnN

MEGAHIT

Gene prediction tools

AMR & VF databases

Standard Unix tools (awk, sed, grep, samtools, etc.)

Recommended installation via conda or containerized profiles.

📎 Notes

Designed for clinical mNGS pipelines

Supports mixed single-end / paired-end samples

Modular structure for easy extension

Suitable for audit and reproducibility requirements

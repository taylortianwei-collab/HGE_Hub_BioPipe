process FASTP {

    tag "${meta.id}"

    publishDir "${params.outdir}/${meta.id}/02.fastp", mode: 'copy'

    scratch true

    input:
    tuple val(meta), path(r1), path(r2)

    output:
        tuple val(meta), path("${meta.id}.clean.R1.fq.gz"), path("${meta.id}.clean.R2.fq.gz"), path("${meta.id}.fastp.json"), emit: cleaned_reads
        tuple val(meta), path("${meta.id}.fastp.html"), emit: html_report  // 添加 metadata

	// 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 设置下采样阈值
    def reads_limit = meta.single_end ? 20000000 : 12000000

    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.out"
    def err_log = "${meta.id}.fastp.err"

    if (meta.single_end) {
        // 单端数据：reads 是文件路径列表 [r1_file1, r1_file2, ...], []
        """
        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Processing single-end reads for sample: ${meta.id}" > ${out_log}

        /opt/mNGS/bin/fastp \
            --in1 ${r1} \
            --out1 ${meta.id}.clean.R1.fq.gz \
            --reads_to_process ${reads_limit} \
            --compression 6 \
            --max_len1 100 \
            --cut_front --cut_front_window_size 4 \
            --cut_front_mean_quality 20 \
            --cut_right \
            --cut_right_window_size 4 \
            --cut_right_mean_quality 20 \
            --n_base_limit 5 \
            --length_required 30 \
            --adapter_sequence=AAGTCGGAGGCCAAGCGGTCTTAGGAAGACAA \
            --json ${meta.id}.fastp.json \
            --html ${meta.id}.fastp.html \
            --thread ${task.cpus} \
            --report_title '${meta.id} fastp report' \
            > ${err_log} 2>> ${out_log}

        # Create empty R2 placeholder to keep tuple structure stable
        echo "Placeholder for single-end R2 file" | gzip > ${meta.id}.clean.R2.fq.gz

        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Single-end merge completed" >> ${out_log}
        """
    } else {
        // 双端数据：reads 是成对列表 [[r1_1, r2_1, r3_1 ...], [r2_1, r2_2, r3_2 ...]]
        """
        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Processing paired-end reads for sample: ${meta.id}" > ${out_log}

        /opt/mNGS/bin/fastp \
            --in1 ${r1} \
            --in2 ${r2} \
            --out1 ${meta.id}.clean.R1.fq.gz \
            --out2 ${meta.id}.clean.R2.fq.gz \
            --reads_to_process ${reads_limit} \
            --compression 6 \
            --max_len1 100 \
            --cut_front --cut_front_window_size 4 \
            --cut_front_mean_quality 20 \
            --cut_right \
            --cut_right_window_size 4 \
            --cut_right_mean_quality 20 \
            --n_base_limit 5 \
            --length_required 30 \
            --adapter_sequence=AAGTCGGAGGCCAAGCGGTCTTAGGAAGACAA \
            --adapter_sequence_r2=AAGTCGGATCGTAGCCATGTCGTTCTGTGAGCCAAGGAGTTG \
            --json ${meta.id}.fastp.json \
            --html ${meta.id}.fastp.html \
            --thread ${task.cpus} \
            --report_title '${meta.id} fastp report' \
            > ${err_log} 2>> ${out_log}

        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Paired-end merge completed" >> ${out_log}
        """
    }
}


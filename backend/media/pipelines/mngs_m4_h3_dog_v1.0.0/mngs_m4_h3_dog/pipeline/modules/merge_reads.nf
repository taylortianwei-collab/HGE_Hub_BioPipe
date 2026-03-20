process MERGE_READS {
    tag "${meta.id}"
    publishDir "${params.outdir}/${meta.id}/01.merged.fq", mode: 'copy'
    scratch true

    input:
    tuple val(meta), path(r1), path(r2)

    output:
    // 修复：tuple 内部多个 path 之间不加逗号，使用空格或换行
    tuple val(meta), 
          path("${meta.id}.merged_R1.fastq.gz"), 
          path("${meta.id}.merged_R2.fastq.gz"), emit: merged
    
    // 显式捕获日志文件
    path "${meta.id}.merge.out", emit: custom_stdout
    path "${meta.id}.merge.err", emit: custom_stderr

    script:
    // 处理多文件合并的列表
    def r1_files = r1 instanceof List ? r1.join(' ') : r1
    def r2_files = r2 instanceof List ? r2.join(' ') : r2
    
    // 定义日志文件名变量
    def out_log = "${meta.id}.merge.out"
    def err_log = "${meta.id}.merge.err"

    if (meta.single_end) {
        """
        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Processing single-end reads for sample: ${meta.id}" > ${out_log}

        zcat ${r1.join(' ')} | gzip -c > ${meta.id}.merged_R1.fastq.gz 2> ${err_log}

        echo "Placeholder for single-end R2 file" | gzip > ${meta.id}.merged_R2.fastq.gz 2>> ${err_log}

        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Single-end merge completed" >> ${out_log}
        """
    } else {
        """
        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Processing paired-end reads for sample: ${meta.id}" > ${out_log}

        zcat ${r1.join(' ')} | gzip -c > ${meta.id}.merged_R1.fastq.gz 2> ${err_log}

        zcat ${r2.join(' ')} | gzip -c > ${meta.id}.merged_R2.fastq.gz 2>> ${err_log}

        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Paired-end merge completed" >> ${out_log}
        """
    }
}

process REMOVE_HOST {

    tag "${meta.id}"

    publishDir "${params.outdir}/${meta.id}/03.rm.host", mode: 'copy'

    scratch true

    input:
    tuple val(meta),
          path(r1),
          path(r2)

    output:
    tuple val(meta),
          path("${meta.id}.rm.host.1.fq.gz"),
          path("${meta.id}.rm.host.2.fq.gz"),
          path("${meta.id}.rm.host.log"),
	  emit: rmhost

    // 显式捕获日志文件
    	path "${meta.id}.rmhost.out", emit: custom_stdout
    	path "${meta.id}.rmhost.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.rmhost.out"
    def err_log = "${meta.id}.rmhost.err"

    if (meta.single_end) {
        """
        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Processing single-end reads for sample: ${meta.id}" > ${out_log}
        # -----------------------------
        # Single-end
        # -----------------------------
        /opt/mNGS/bin/bowtie2 \
            -x ${params.host_index} \
            -U ${r1} \
            --threads ${task.cpus} \
            --very-sensitive \
        2> ${meta.id}.rm.host.log | \
        /opt/mNGS/bin/samtools view --threads 32 -bS > ${meta.id}.rm.host.bam 2> ${err_log}
        cat ${meta.id}.rm.host.log >> ${out_log}

        /opt/mNGS/bin/samtools fastq --threads 32 -N -f 4 \
            ${meta.id}.rm.host.bam | bgzip > ${meta.id}.rm.host.1.fq.gz 2>> ${err_log}

        # Create empty R2 placeholder to keep tuple structure stable
        echo "Placeholder for single-end R2 file" | gzip > ${meta.id}.rm.host.2.fq.gz 2>> ${err_log}

        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Single-end merge completed" >> ${out_log}
        """
    } else {
        """
        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Processing paired-end reads for sample: ${meta.id}" > ${out_log}

        # -----------------------------
        # Paired-end
        # -----------------------------
        /opt/mNGS/bin/bowtie2 \
            -x ${params.host_index} \
            -1 ${r1} -2 ${r2} \
            --threads ${task.cpus} \
            --very-sensitive \
        2> ${meta.id}.rm.host.log | \
        /opt/mNGS/bin/samtools view --threads 32 -bS > ${meta.id}.rm.host.bam 2> ${err_log}
        cat ${meta.id}.rm.host.log >> ${out_log}
        
        /opt/mNGS/bin/samtools fastq --threads 32 -N -f 12 \
            ${meta.id}.rm.host.bam \
            -1 ${meta.id}.rm.host.1.fq.gz \
            -2 ${meta.id}.rm.host.2.fq.gz >> ${out_log} 2>> ${err_log}

        echo "[\$(date +'%Y-%m-%d %H:%M:%S')] Paired-end merge completed" >> ${out_log}
        """
    }
}

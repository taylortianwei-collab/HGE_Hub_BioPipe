process ASSEMBLY {

    tag "${meta.id}"

    publishDir "${params.outdir}/${meta.id}/05.assembly", mode: 'copy'

    scratch true

    input:
    tuple val(meta),
          path(r1),
          path(r2)

    output:
      tuple val(meta),
            path("${meta.id}.contigs.fa"),
	    emit: contigs

    // 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

    if (meta.single_end) {
        """
        echo "Processing single-end reads for sample: ${meta.id}" > ${out_log}

 
        # Create empty R2 placeholder to keep tuple structure stable
        echo "Placeholder for single-end R2 file" | gzip > ${meta.id}.clean.R2.fq.gz

        # -----------------------------
        # Single-end assembly
        # -----------------------------
	rm -rf megahit_out
        /opt/mNGS/bin/megahit \
            -r ${r1} \
            -o megahit_out \
            --min-contig-len 200 \
            --num-cpu-threads ${task.cpus} >> ${out_log} 2>> ${err_log}
	mv megahit_out/final.contigs.fa ${meta.id}.contigs.fa

        echo "Single-end merge completed" >> ${out_log}
        """
    } else {
        """
        echo "Processing paired-end reads for sample: ${meta.id}" > ${out_log}

        # -----------------------------
        # Single-end assembly
        # -----------------------------
	rm -rf megahit_out
        /opt/mNGS/bin/megahit \
            -1 $r1 -2 $r2 \
            -o megahit_out \
            --min-contig-len 200 \
            --num-cpu-threads ${task.cpus} >> ${out_log} 2>> ${err_log}

        mv megahit_out/final.contigs.fa ${meta.id}.contigs.fa

	echo "Paired-end merge completed" >> ${out_log}
        """
    }
}

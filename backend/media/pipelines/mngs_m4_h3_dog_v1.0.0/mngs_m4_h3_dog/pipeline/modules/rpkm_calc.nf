nextflow.enable.dsl = 2

process RPKM_CALC {

    tag "${meta.id}"

    publishDir "${params.outdir}/${meta.id}/06.predicted.genes", mode: 'copy'

    scratch true

    input:
      tuple val(meta),
            path(assembly),
            path(protein),
            path(gene),
            path(gff),
            path(r1),
            path(r2)

    output:
      tuple val(meta),
            path("${meta.id}.abundance_rpkm.tsv"),
	    emit: rpkm

    // 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

	if (meta.single_end) {
        """
        # Build index
        /opt/mNGS/bin/bowtie2-build $assembly $assembly

        # Single-end mapping
        bowtie2 -x $assembly \
            -U $r1 \
            -p ${task.cpus} | \
        /opt/mNGS/bin/samtools view -bS - | \
        /opt/mNGS/bin/samtools sort -o ${meta.id}.aln.bam >> ${out_log} 2>> ${err_log}

        /opt/mNGS/bin/samtools index ${meta.id}.aln.bam >> ${out_log} 2>> ${err_log}

        # Gene counts (single-end)
        /opt/mNGS/bin/featureCounts \
            -a $gff \
            -o ${meta.id}.counts.txt \
            -t CDS -g ID \
            -T ${task.cpus} \
            ${meta.id}.aln.bam >> ${out_log} 2>> ${err_log}

        # RPKM calculation
        /usr/bin/python /opt/mNGS/bin/counts_to_rpkm.py \
            ${meta.id}.counts.txt \
            ${meta.id}.abundance_rpkm.tsv >> ${out_log} 2>> ${err_log}
        """
    } else {
        """
        # Build index
        /opt/mNGS/bin/bowtie2-build $assembly $assembly

        # Paired-end mapping
        bowtie2 -x $assembly \
            -1 $r1 \
            -2 $r2 \
            -p ${task.cpus} | \
        /opt/mNGS/bin/samtools view -bS - | \
        /opt/mNGS/bin/samtools sort -o ${meta.id}.aln.bam >> ${out_log} 2>> ${err_log}

        /opt/mNGS/bin/samtools index ${meta.id}.aln.bam >> ${out_log} 2>> ${err_log}

        # Gene counts (paired-end)
        /opt/mNGS/bin/featureCounts \
            -a $gff \
            -o ${meta.id}.counts.txt \
            -t CDS -g ID \
            -p -T ${task.cpus} \
            ${meta.id}.aln.bam >> ${out_log} 2>> ${err_log}

        # RPKM calculation
        /usr/bin/python /opt/mNGS/bin/counts_to_rpkm.py \
            ${meta.id}.counts.txt \
            ${meta.id}.abundance_rpkm.tsv >> ${out_log} 2>> ${err_log}
        """
    }
}


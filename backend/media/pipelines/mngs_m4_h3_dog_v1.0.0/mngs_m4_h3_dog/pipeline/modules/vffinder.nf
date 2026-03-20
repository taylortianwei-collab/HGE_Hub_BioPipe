process VFFINDER {
    tag "$meta.id"

    publishDir "${params.outdir}/${meta.id}/07.vf", mode: 'copy'

    scratch true

    input:
      tuple val(meta), path(protein), path(genes), path(gff)

    output:
      tuple val(meta),
            path("${meta.id}.vf_hits.tsv"),
	    emit: vf

    // 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

    """
    diamond blastp \
        -q $protein \
        -d ${params.vf_db} \
        -o ${meta.id}.vf_hits.tsv \
        --evalue 1e-5 \
        --id 80 \
        --query-cover 70 \
        --subject-cover 70 \
	      --header \
        --outfmt 6 qseqid sseqid pident length qcovhsp scovhsp evalue bitscore >> ${out_log} 2>> ${err_log}
    """
}

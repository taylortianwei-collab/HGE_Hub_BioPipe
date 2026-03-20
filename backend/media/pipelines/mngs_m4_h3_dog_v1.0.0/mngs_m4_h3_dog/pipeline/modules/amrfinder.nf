process AMRFINDER {
    tag "$meta.id"

    publishDir "${params.outdir}/${meta.id}/08.amr", mode: 'copy'

    scratch true

    input:
      tuple val(meta), path(protein), path(genes), path(gff)

    output:
      tuple val(meta),
            path("${meta.id}.amrfinder.tsv"),
      emit: amr

    // 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

    """
    /opt/mNGS/bin/amrfinder \
	-p $protein \
        -d ${params.amr_db} \
        -o ${meta.id}.amrfinder.tsv >> ${out_log} 2>> ${err_log}
    """
}

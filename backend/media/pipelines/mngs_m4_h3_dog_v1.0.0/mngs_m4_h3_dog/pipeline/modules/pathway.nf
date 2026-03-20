process PATHWAY {
    tag "$meta.id"

    publishDir "${params.outdir}/${meta.id}/04.metaphlan.humann", mode: 'copy'

    scratch true

    input:
      tuple val(meta), path(abundance), path(pathway)

    output:
      tuple val(meta),
            path("${meta.id}.rmhost_pathabundance.relab_unstratified.tsv")

    // 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

    """
    /opt/mNGS/bin/humann_renorm_table -i $pathway \
        -u relab \
        -o ${meta.id}.rmhost_pathabundance.relab.tsv
    /opt/mNGS/bin/humann_split_stratified_table -i ${meta.id}.rmhost_pathabundance.relab.tsv \
        -o humann_out >> ${out_log} 2>> ${err_log}

    cp humann_out/${meta.id}.rmhost_pathabundance.relab_unstratified.tsv .
    """
}

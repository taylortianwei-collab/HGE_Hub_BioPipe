process HUMANN_METAPHLAN {

    tag "${meta.id}"

    publishDir "${params.outdir}/${meta.id}/04.metaphlan.humann", mode: 'copy'

    scratch true

    input:
      tuple val(meta),
            path(r1),
            path(r2)

    output:
      tuple val(meta),
            path("${meta.id}.rmhost_metaphlan_bugs_list.tsv"),
            path("${meta.id}.rmhost_pathabundance.tsv"),
            emit: profile

      tuple val(meta),
            path("${meta.id}.rmhost.fq.gz"),
            emit: fastq

    // 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

    def single_end = meta.single_end
    def sample_id = meta.id  // 定义变量，避免重复写meta.id
"""
    # 准备输入文件
    if [ ${single_end} == true ]; then
        cat $r1 > ${sample_id}.rmhost.fq.gz 2> ${err_log}
    else
        cat $r1 $r2 > ${sample_id}.rmhost.fq.gz 2> ${err_log}
    fi

    ## step1 run humann3 and metaphlan4
    /opt/mNGS/bin/humann -i ${sample_id}.rmhost.fq.gz -o humann_out \
        --nucleotide-database ${params.humann_db_nt} \
        --protein-database ${params.humann_db_pt} \
        --threads ${task.cpus} \
        --metaphlan /opt/mNGS/bin/metaphlan \
        --metaphlan-options "--bowtie2db ${params.metaphlan_db}" >> ${out_log} 2>> ${err_log}
    /opt/mNGS/bin/metaphlan \
        humann_out/${sample_id}.rmhost_humann_temp/${sample_id}.rmhost_metaphlan_bowtie2.txt \
        --input_type bowtie2out \
        -o humann_out/${sample_id}.rmhost_marker_ab.tsv \
        -t marker_ab_table \
        --nproc ${task.cpus} \
        --bowtie2db ${params.metaphlan_db} >> ${out_log} 2>> ${err_log}
    mv humann_out/${sample_id}.rmhost_humann_temp/${sample_id}.rmhost.log ${sample_id}.rmhost.humann3.1.log
    mv humann_out/${sample_id}.rmhost_humann_temp/${sample_id}.rmhost_metaphlan_bowtie2.txt .
    mv humann_out/${sample_id}.rmhost_humann_temp/${sample_id}.rmhost_metaphlan_bugs_list.tsv .
    mv humann_out/${sample_id}.rmhost_pathabundance.tsv .
"""
}

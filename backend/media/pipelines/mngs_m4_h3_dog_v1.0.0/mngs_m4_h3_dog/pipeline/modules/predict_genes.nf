// modules/predict_genes.nf
process PREDICT_GENES {
    tag "${meta.id}"

    publishDir "${params.outdir}/${meta.id}/06.predicted.genes", mode: 'copy'

    scratch true

    input:
    tuple val(meta), path(contigs)
    
    output:
    tuple val(meta), path("${meta.id}.proteins.faa"), path("${meta.id}.genes.fna"), path("${meta.id}.genes.gff"), emit: genes
    
    // 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

    """
    # 运行 Prodigal
    /opt/mNGS/bin/prodigal \\
        -i ${contigs} \\
        -a ${meta.id}.proteins.faa \\
        -d ${meta.id}.genes.fna \\
        -p meta \\
        -f gff \\
        -c -g 11 -q \\
        -o ${meta.id}.genes.raw.gff >> ${out_log} 2>> ${err_log}
    
    # 修正 GFF 文件中的 ID
    awk 'BEGIN {OFS="\\t"} 
    /^#/ {print \$0; next} 
    {
        # 提取 contig 名
        contig = \$1
        
        # 提取并修正 ID
        split(\$9, attrs, ";")
        for (i in attrs) {
            if (attrs[i] ~ /^ID=/) {
                split(attrs[i], id_parts, "=")
                old_id = id_parts[2]
                split(old_id, num_parts, "_")
                gene_num = num_parts[2]
                
                # 构建新 ID: contig_geneNum
                new_id = "ID=" contig "_" gene_num
                gsub(/ID=[^;]+/, new_id, \$9)
                break
            }
        }
        print \$0
    }' ${meta.id}.genes.raw.gff > ${meta.id}.genes.gff 2>> ${err_log}
    
    # 清理临时文件
    rm ${meta.id}.genes.raw.gff
    """
}

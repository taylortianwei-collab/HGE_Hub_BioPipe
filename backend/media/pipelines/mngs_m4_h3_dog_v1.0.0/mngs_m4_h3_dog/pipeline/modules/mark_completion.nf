process MARK_COMPLETION {
    tag "${meta.id}"
    publishDir "${params.outdir}/${meta.id}", mode: 'copy'

    input:
    tuple val(meta),
        path(clean_r1),
        path(clean_r2),
        path(qc_status),
        path(qc_reason),
        val(status)

    output:
    path("COMPLETION.MARKER"), emit: done

    script:
    """
    # 使用绝对路径和详细输出
    CURRENT_DIR=\$(pwd)
    echo "Working in: \$CURRENT_DIR"
    
    # 强制创建文件
    echo "=== COMPLETION MARKER ===" > COMPLETION.MARKER
    echo "Sample: ${meta.id}" >> COMPLETION.MARKER
    echo "Status: ${status}" >> COMPLETION.MARKER
    echo "Time: \$(date '+%Y-%m-%d %H:%M:%S')" >> COMPLETION.MARKER
    echo "Work dir: \$CURRENT_DIR" >> COMPLETION.MARKER
    
    # 验证并显示内容
    echo "File created with content:" >&2
    cat COMPLETION.MARKER >&2
    echo "File exists: \$(ls -la COMPLETION.MARKER 2>/dev/null | wc -l)" >&2
    """
}

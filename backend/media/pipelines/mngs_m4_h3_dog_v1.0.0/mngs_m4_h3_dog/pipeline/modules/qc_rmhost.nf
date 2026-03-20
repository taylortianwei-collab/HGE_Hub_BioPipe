process QC_RMHOST {

    tag "${meta.id}"

    publishDir "${params.outdir}/${meta.id}/03.rm.host.qc", mode: 'copy'

    input:
    tuple val(meta),
        path(r1),
        path(r2),
        path(rmhost_log)

    output:
    // 统一输出：meta, r1, r2, status_file, reason_file, 状态变量
        tuple val(meta), 
	path(r1), 
	path(r2), 
	path("qc_status.tsv"), 
	path("qc_reason.txt"), 
	env(STATUS), 
	emit: results

    // 显式捕获日志文件
    	path "${meta.id}.fastp.out", emit: custom_stdout
    	path "${meta.id}.fastp.err", emit: custom_stderr

    script:
    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

    """
    python3 - << 'EOF'
    import re

    sample = "${meta.id}"

    MIN_READS = ${params.qc.rmhost.min_reads}

    reads = 0
    with open("${rmhost_log}") as f:
        for line in f:
            m = re.search(r"(\\d+) reads;", line)
            if m:
                reads = int(m.group(1))
                break

    if reads < MIN_READS:
        status = "FAIL"
        reason = f"reads after host removal < {MIN_READS} ({reads})"
    else:
        status = "PASS"
        reason = "passed"

    with open("qc_status.tsv", "w") as f:
        f.write(
            f"{sample}\\tQC2_RMHOST\\t{status}\\t"
            f"reads_after_rmhost={reads}\\n"
        )

    with open("qc_reason.txt", "w") as f:
        if status == "FAIL":
            f.write("RMHOST QC FAILED: " + reason + "\\n")
        else:
            f.write("RMHOST QC PASSED\\n")
    # 将状态写入临时文件以便 Shell 读取
    with open("status.env", "w") as f:
        f.write(status)
    EOF
    # 获取 Python 变量并转为 Nextflow 环境变量
    STATUS=\$(cat status.env)

    cp qc_reason.txt ${out_log}
    cp qc_reason.txt ${err_log}

    """
}


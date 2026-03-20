process QC_FASTP {

    tag "${meta.id}"

    publishDir "${params.outdir}/${meta.id}/02.fastp.qc", mode: 'copy'

    input:
    tuple val(meta),
        path(clean_r1),
        path(clean_r2),
        path(fastp_json)

    output:
        // 输出一个统一的元组，增加一个 status 变量用于后续分流
        tuple val(meta),
        path(clean_r1),
        path(clean_r2),
        path("qc_status.tsv"),
        path("qc_reason.txt"),
        env(STATUS),
        emit: results

        // 显式捕获日志文件
        path "${meta.id}.fastp.qc.out", emit: custom_stdout
        path "${meta.id}.fastp.qc.err", emit: custom_stderr

    script:

    // 定义日志文件名变量
    def out_log = "${meta.id}.fastp.qc.out"
    def err_log = "${meta.id}.fastp.qc.err"

    """
    python3 - << 'EOF'
    import json

    sample = "${meta.id}"

    MIN_TOTAL_READS = ${params.qc.fastp.min_total_reads}
    MIN_CLEAN_READS = ${params.qc.fastp.min_clean_reads}
    MIN_Q30         = ${params.qc.fastp.min_q30}

    with open("${fastp_json}") as f:
        j = json.load(f)

    total_reads = j["summary"]["before_filtering"]["total_reads"]
    clean_reads = j["summary"]["after_filtering"]["total_reads"]
    q30 = j["summary"]["after_filtering"]["q30_rate"] * 100

    reasons = []

    if total_reads < MIN_TOTAL_READS:
        reasons.append(f"total reads < {MIN_TOTAL_READS} ({total_reads})")

    if clean_reads < MIN_CLEAN_READS:
        reasons.append(f"clean reads < {MIN_CLEAN_READS} ({clean_reads})")

    if q30 < MIN_Q30:
        reasons.append(f"Q30 < {MIN_Q30}% ({q30:.2f}%)")

    status = "PASS" if not reasons else "FAIL"

    # 将 status 写入环境变量，供 Nextflow 读取
    with open("status_env.txt", "w") as f:
        f.write(status)

    with open("qc_status.tsv", "w") as f:
        f.write("meta.id\\tqc_step\\tstatus\\tdetail\\n")
        f.write(
            f"{sample}\\tQC1_FASTP\\t{status}\\t"
            f"total_reads={total_reads};"
            f"clean_reads={clean_reads};"
            f"q30={q30:.2f}\\n"
        )

    with open("qc_reason.txt", "w") as f:
        if status == "FAIL":
            f.write("FASTP QC FAILED: " + "; ".join(reasons) + "\\n")
        else:
            f.write("FASTP QC PASSED\\n")
    EOF

    cp qc_reason.txt ${out_log}
    cp qc_reason.txt ${err_log}

    # 获取 Python 变量并转为 Nextflow 环境变量
    STATUS=\$(cat status_env.txt)
    """
}

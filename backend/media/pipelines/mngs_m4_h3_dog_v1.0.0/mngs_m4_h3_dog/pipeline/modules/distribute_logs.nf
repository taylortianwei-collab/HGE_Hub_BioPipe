// modules/distribute_logs.nf

process DISTRIBUTE_LOGS {
    tag "log_distributor"
    
    // 不使用cron或pollInterval，通过Nextflow重试机制模拟定期运行
    maxRetries 1000  // 设置大量重试
    errorStrategy 'retry'  // 总是重试
    
    input:
    tuple val(run_log_path), path(samplesheet), val(output_dir), val(interval_seconds)
    
    output:
    path("distribution_done.txt"), emit: done
    stdout emit: status_message
    
    script:
    def interval = interval_seconds ?: 30
    
    """
    #!/bin/bash
    
    RUN_LOG="$run_log_path"
    SAMPLESHEET="$samplesheet"
    OUTDIR="$output_dir"
    INTERVAL="$interval"
    
    echo "=== Running log distribution ==="
    echo "Time: \$(date '+%Y-%m-%d %H:%M:%S')"
    echo "Interval: \$INTERVAL seconds until next run"
    
    # 检查输入文件
    if [ ! -f "\$RUN_LOG" ]; then
        echo "⚠️  Run log not found: \$RUN_LOG"
        echo "Creating empty file for now..."
        touch "\$RUN_LOG"
    fi
    
    # 提取样本ID
    SAMPLES=()
    while IFS=\$'\\t' read -r sample_id fastq_1 fastq_2; do
        [[ "\$sample_id" == "sample_id" ]] && continue
        [[ -z "\$sample_id" ]] && continue
        SAMPLES+=("\$sample_id")
    done < "\$SAMPLESHEET"
    
    echo "Processing \${#SAMPLES[@]} samples"
    
    # 分发日志
    TOTAL_NEW=0
    for SAMPLE_ID in "\${SAMPLES[@]}"; do
        LOG_DIR="\${OUTDIR}/\${SAMPLE_ID}/logs"
        mkdir -p "\$LOG_DIR"
        
        LOG_FILE="\${LOG_DIR}/pipeline_run.log"
        TMP_FILE="\${LOG_DIR}/new_logs_\$(date +%s).tmp"
        
        # 收集该样本的日志
        > "\$TMP_FILE"
        
        # 多种匹配模式
        grep_patterns=(
            "\\[.*\${SAMPLE_ID}.*\\]"
            "❌ Sample \${SAMPLE_ID}"
            "process > .*(\${SAMPLE_ID})"
            "executor > .*(\${SAMPLE_ID})"
        )
        
        for pattern in "\${grep_patterns[@]}"; do
            grep -a "\$pattern" "\$RUN_LOG" 2>/dev/null >> "\$TMP_FILE" || true
        done
        
        # 去重
        if [ -s "\$TMP_FILE" ]; then
            if [ -f "\$LOG_FILE" ]; then
                # 使用awk去重（比comm更可靠）
                awk '!seen[\$0]++' "\$LOG_FILE" "\$TMP_FILE" > "\${TMP_FILE}_combined"
                
                # 计算新行数
                OLD_LINES=\$(wc -l < "\$LOG_FILE")
                NEW_LINES=\$(wc -l < "\${TMP_FILE}_combined")
                ADDED=\$((NEW_LINES - OLD_LINES))
                
                if [ "\$ADDED" -gt 0 ]; then
                    mv "\${TMP_FILE}_combined" "\$LOG_FILE"
                    TOTAL_NEW=\$((TOTAL_NEW + ADDED))
                    echo "  \${SAMPLE_ID}: +\${ADDED} lines"
                else
                    rm -f "\${TMP_FILE}_combined"
                fi
            else
                mv "\$TMP_FILE" "\$LOG_FILE"
                ADDED=\$(wc -l < "\$LOG_FILE")
                TOTAL_NEW=\$((TOTAL_NEW + ADDED))
                echo "  \${SAMPLE_ID}: +\${ADDED} lines (first)"
            fi
        fi
        
        rm -f "\$TMP_FILE"
    done
    
    # 创建状态文件
    STATUS_FILE="\${OUTDIR}/log_distribution_status.txt"
    echo "Last run: \$(date '+%Y-%m-%d %H:%M:%S')" > "\$STATUS_FILE"
    echo "New lines distributed: \$TOTAL_NEW" >> "\$STATUS_FILE"
    echo "Total samples: \${#SAMPLES[@]}" >> "\$STATUS_FILE"
    echo "Next run in: \$INTERVAL seconds" >> "\$STATUS_FILE"
    
    # 输出结果
    if [ "\$TOTAL_NEW" -gt 0 ]; then
        echo "✅ Success: Distributed \$TOTAL_NEW new lines"
    else
        echo "ℹ️  No new logs found"
    fi
    
    # 创建完成标记
    echo "Distribution completed at \$(date)" > distribution_done.txt
    echo "New lines: \$TOTAL_NEW" >> distribution_done.txt
    echo "Next run in: \$INTERVAL seconds" >> distribution_done.txt
    
    # 输出状态供Nextflow显示
    echo "LOG_DIST: \$TOTAL_NEW new lines to \${#SAMPLES[@]} samples"
    
    # 关键：进程"成功完成"，但通过退出码告诉Nextflow需要重试
    # 这将触发maxRetries机制
    echo "Waiting \$INTERVAL seconds for next run..."
    
    # 计算"执行时间"，模拟定期运行
    # 这里我们让进程"成功"退出，Nextflow会基于errorStrategy='retry'和maxRetries重新调度
    # 但实际上我们需要一个不同的策略...
    """
    
    // 使用shell脚本控制间隔
    """
    # 实际的shell脚本应该处理间隔，然后正常退出
    # Nextflow会在进程完成后根据配置决定是否重新调度
    """
    
    // 更简单的方法：让进程快速运行，依赖Nextflow外部调度
}

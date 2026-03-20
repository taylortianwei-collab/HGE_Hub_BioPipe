nextflow.enable.dsl = 2

// 日志相关参数
params.enable_level_logs = false  // 是否按级别分类日志文件

// -----------------------------------------------------
// Modules
// -----------------------------------------------------
include { MERGE_READS }      from './modules/merge_reads.nf'
include { FASTP }            from './modules/fastp.nf'
include { REMOVE_HOST }      from './modules/remove_host.nf'
include { ASSEMBLY }         from './modules/assembly.nf'
include { PREDICT_GENES }    from './modules/predict_genes.nf'
include { AMRFINDER }        from './modules/amrfinder.nf'
include { VFFINDER }         from './modules/vffinder.nf'
include { HUMANN_METAPHLAN } from './modules/metaphlan_humann.nf'
include { PATHWAY }          from './modules/pathway.nf'
include { RPKM_CALC }        from './modules/rpkm_calc.nf'
include { REPORTING }        from './modules/reporting.nf'
include { ADD_RPKM_TO_FEATURES as ADD_RPKM_TO_AMR } from './modules/add_rpkm_to_features.nf'
include { ADD_RPKM_TO_FEATURES as ADD_RPKM_TO_VF } from './modules/add_rpkm_to_features.nf'
include { QC_FASTP }         from './modules/qc_fastp.nf'
include { QC_RMHOST }        from './modules/qc_rmhost.nf'
include { MARK_COMPLETION }  from './modules/mark_completion.nf'

// -----------------------------------------------------
// Load sample sheet (TSV)
// sample_id   r1   r2
// -----------------------------------------------------
// Helper function: Check file integrity (supports regular files and tar.gz)
def isFileReady(fileTarget) {
    def f = new File(fileTarget.toString())
    if (!f.exists()) return false

    // 1. Basic check: Wait 2 seconds to see if size changes (prevent reading during writes)
    long size1 = f.length()
    Thread.sleep(2000)
    long size2 = f.length()
    if (size1 <= 0 || size1 != size2) return false

    // 2. Deep check: If it's .tar.gz or .tgz, try testing with tar command
    if (fileTarget.toString().endsWith('.tar.gz') || fileTarget.toString().endsWith('.tgz')) {
        try {
            // tar -tzf only reads directory listing, does not extract, very fast
            def proc = "tar -tzf ${fileTarget}".execute()
            proc.waitFor()
            return proc.exitValue() == 0
        } catch (Exception e) {
            return false
        }
    }

    return true // Regular files (e.g., .fastq) pass with size check
}

// ============================================
// 日志分发系统 - 每个样本的日志写入各自目录
// ============================================

def logWithSample(sample_id, message, level = "INFO") {
    def timestamp = new Date().format("yyyy-MM-dd HH:mm:ss")
    // 格式: [样本ID] [时间戳] [状态标签] 消息内容
    def formattedMessage = "[${sample_id}] [${timestamp}] [${level}] ${message}"
    
    // 1. 输出到Nextflow控制台
    switch(level.toUpperCase()) {
        case "ERROR":
            log.error(formattedMessage)
            break
        case "WARN":
            log.warn(formattedMessage)
            break
        default:
            log.info(formattedMessage)
    }
    
    // 2. 分发到样本目录
    distributeLogToSample(sample_id, formattedMessage, level)
    
    return formattedMessage
}

// 快捷函数
def warnWithSample(sample_id, message) {
    return logWithSample(sample_id, message, "FASTQ_CHECKING")
}

def errorWithSample(sample_id, message) {
    return logWithSample(sample_id, message, "FASTQ_CHECKING")
}

def successWithSample(sample_id, message) {
    return logWithSample(sample_id, message, "FASTQ_CHECKING")
}

def progressWithSample(sample_id, current, total, message = "") {
    def percent = total > 0 ? Math.round(current * 100.0 / total) : 0
    def progressMsg = "[${current}/${total} ${percent}%] ${message}"
    return logWithSample(sample_id, progressMsg, "FASTQ_CHECKING")
}

def validationWithSample(sample_id, message, status = "CHECKING") {
    return logWithSample(sample_id, message, "FASTQ_CHECKING")
}

// 核心：日志分发函数
def distributeLogToSample(sample_id, message, level) {
    try {
        // 确定样本的输出目录
        def sampleOutDir = new File("${params.outdir}/${sample_id}")
        
        // 确保目录存在
        if (!sampleOutDir.exists()) {
            sampleOutDir.mkdirs()
        }
        
        // 分发到不同位置的日志文件
        
        // 1. 主日志文件（所有日志都在这里）
        def mainLogFile = new File(sampleOutDir, "${sample_id}.log")
        mainLogFile << message << "\n"
        
        // 2. 按级别分类的日志文件（可选）
        if (params.enable_level_logs) {
            def levelLogFile = new File(sampleOutDir, "logs/${level.toLowerCase()}.log")
            levelLogFile.parentFile.mkdirs()
            levelLogFile << message << "\n"
        }
        
        // 4. 如果是错误，额外记录到错误日志
        if (level.toUpperCase() == "ERROR") {
            def errorLogFile = new File(sampleOutDir, "logs/errors.log")
            errorLogFile.parentFile.mkdirs()
            errorLogFile << message << "\n"
        }
        
    } catch (Exception e) {
        // 如果文件写入失败，只输出警告到控制台
        log.warn("Failed to distribute log for ${sample_id}: ${e.message}")
    }
}

// ============================================
// 样本表解析和文件验证（使用分发式日志）
// ============================================

// Step 1: Read header to get column indices
def headerLine = new File(params.samplesheet).readLines()
    .find { it && !it.startsWith('#') && it.trim() }

if (!headerLine) {
    throw new Exception("Samplesheet is empty or has no valid header")
}

def headerCols = headerLine.replaceAll(/\s+/, '\t').split('\t')
def colIndices = [:]
headerCols.eachWithIndex { colName, idx ->
    colIndices[colName.trim()] = idx
}

// Check required columns
def requiredCols = ['sample_id', 'fastq_1', 'fastq_2']
def missingCols = requiredCols.findAll { !colIndices.containsKey(it) }
if (missingCols) {
    throw new Exception("Missing required columns in samplesheet: ${missingCols.join(', ')}")
}

def sample_id_idx = colIndices['sample_id']
def fastq_1_idx = colIndices['fastq_1']
def fastq_2_idx = colIndices['fastq_2']

// Step 2: Process data using obtained column indices
Channel
    .fromPath(params.samplesheet)
    .splitText()
    .filter { it && !it.startsWith('#') && it.trim() }  // Filter comments and empty lines
    // Skip header row: check if it's a header row
    .filter {
        def firstCol = it.replaceAll(/\s+/, '\t').split('\t')[0]?.trim()
        firstCol != 'sample_id' && !colIndices.containsKey(firstCol)
    }
    .map { line ->
        def cols = line.replaceAll(/\s+/, '\t').split('\t')
        def id = cols[sample_id_idx].trim()
        def r1 = file(cols[fastq_1_idx].trim())

        def r2 = null
        if (cols.size() > fastq_2_idx) {
            def r2_val = cols[fastq_2_idx].trim()
            if (r2_val && r2_val != '.' && r2_val != 'NA' && r2_val != 'null') {
                r2 = file(r2_val)
            }
        }

        tuple(id, r1, r2)
    }
    .groupTuple(by: 0)
    .map { sample_id, r1_list, r2_list ->
        def clean_r2 = (r2_list && r2_list.any { it != null }) ? r2_list.findAll { it != null } : []
        def is_singleEnd = clean_r2.empty

        // --- File validation logic ---
        validationWithSample(sample_id, "Starting integrity checking of FastQ files", "START")
        
        // 记录文件清单
        logWithSample(sample_id, 
            "File list: R1=${r1_list.size()}, R2=${clean_r2.size()}, Single end=${is_singleEnd}", 
            "FASTQ_CHECKING")
        
        def allFilesReady = false
        def retryCount = 0
        def maxRetries = 72  // 72 attempts * 10 seconds = 12 minutes
        
        def startTime = System.currentTimeMillis()

        while (!allFilesReady && retryCount < maxRetries) {
            // Check R1 files
            def r1_ok = r1_list.every { isFileReady(it) }
            // Check R2 files
            def r2_ok = is_singleEnd ? true : clean_r2.every { isFileReady(it) }

            if (r1_ok && r2_ok) {
                allFilesReady = true
                def elapsedTime = (System.currentTimeMillis() - startTime) / 1000
                
                // 记录成功
                successWithSample(sample_id, 
                    "File is complete - Attempts: ${retryCount}, Time: ${elapsedTime}s")
                
            } else {
                retryCount++
                
                // 记录检查状态
                validationWithSample(sample_id, 
                    "Attempt ${retryCount}/${maxRetries}: R1=${r1_ok}, R2=${r2_ok}", 
                    "CHECK")
                
                // 每3次记录一次详细文件状态（避免日志过大）
                if (retryCount % 3 == 0) {
                    r1_list.eachWithIndex { file, idx ->
                        def f = new File(file.toString())
                        logWithSample(sample_id, 
                            "R1_${idx}: ${f.exists() ? '✓' : '✗'} ${file.name} (${f.length()}B)", 
                            "FASTQ_CHECKING")
                    }
                    if (!is_singleEnd) {
                        clean_r2.eachWithIndex { file, idx ->
                            def f = new File(file.toString())
                            logWithSample(sample_id, 
                                "R2_${idx}: ${f.exists() ? '✓' : '✗'} ${file.name} (${f.length()}B)", 
                                "FASTQ_CHECKING")
                        }
                    }
                }
                
                // 显示进度
                progressWithSample(sample_id, retryCount, maxRetries, 
                    "Files: R1=${r1_ok ? 'READY' : 'WAITING'}, R2=${r2_ok ? 'READY' : 'WAITING'}")
                
                Thread.sleep(10000) // Wait 10 seconds
            }
        }

        // Check if timeout occurred
        if (!allFilesReady) {
            def elapsedTime = (System.currentTimeMillis() - startTime) / 1000
            
            errorWithSample(sample_id, 
                "Integrity checking timeout after ${maxRetries} attempts (${elapsedTime}s)")
            
            def meta = [id: sample_id, single_end: is_singleEnd, validation_failed: true]
            return tuple(meta, [], [])
        }
        // --- End of validation ---

        def meta = [id: sample_id, single_end: is_singleEnd, validation_failed: false]
        if (is_singleEnd) {
            return tuple(meta, r1_list, [])
        } else {
            return tuple(meta, r1_list, clean_r2)
        }
    }
    .set { RAW_READS }

// -----------------------------------------------------
// Workflow definition
// -----------------------------------------------------
workflow {
    // debug - display formatted output
    //RAW_READS.view { meta, reads ->
    //    if (meta.single_end) {
    //        "Single-end: ${meta.id} -> Reads: ${reads}"
    //    } else {
    //        "Paired-end: ${meta.id} -> R1: ${reads*.get(0)}, R2: ${reads*.get(1)}"
    //    }
    //}

    // STEP1 merge reads
    MERGE_READS(RAW_READS)

    // STEP2 fastp
    FASTP(MERGE_READS.out.merged)

    // STEP3 check first QC: raw fastq, clean fastq, Q30
    qc1 = QC_FASTP(FASTP.out.cleaned_reads)

    // Fix point: explicitly specify .results channel before branch
    QC_FASTP.out.results
        .branch {
            // it is the output tuple: [meta, r1, r2, tsv, txt, status]
            // status is the last element, index -1
            passed: it[-1] == 'PASS'
            failed: it[-1] == 'FAIL'
        }
        .set { qc_results }

    // 在workflow中的QC失败处理部分
    qc_results.failed
    .map { meta, r1, r2, tsv, txt, status ->
        
    def reason = txt.text.trim()
	def timestamp = new Date().format("yyyy-MM-dd HH:mm:ss")
    def sampleOutDir = new File("${params.outdir}/${meta.id}")

        // 2. 记录到样本的日志文件
        try {
            // 同时写入主日志文件
            def mainLogFile = new File(sampleOutDir, "${meta.id}.log")
            mainLogFile << "[${meta.id}] [${timestamp}] [ERROR] ${reason}\n"
        } catch (Exception e) {
            log.warn("Failed to write QC failure log for ${meta.id}: ${e.message}")
        }
        
        // 返回原始数据供后续处理
        return tuple(meta, r1, r2, tsv, txt, status)
    }
    .set { QC_FAILED_SAMPLES }

     // QC成功样本处理 - 新增部分
    qc_results.passed
    .map { meta, r1, r2, tsv, txt, status ->
        def timestamp = new Date().format("yyyy-MM-dd HH:mm:ss")
        def sampleOutDir = new File("${params.outdir}/${meta.id}")
        
        try {
            // 读取TSV文件获取详细QC指标
            def qcDetails = ""
            def tsvContent = new File(tsv.toString()).readLines()
            if (tsvContent.size() > 1) {
                def columns = tsvContent[1].split("\t")
                if (columns.size() >= 4) {
                    def details = columns[3]  // detail列
                    // 解析详细指标
                    def metrics = details.split(";")
                    qcDetails = metrics.collect { it.trim() }.join(", ")
                }
            }
            
            // 确保目录存在
            sampleOutDir.mkdirs()
            
            // 写入主日志文件
            def mainLogFile = new File(sampleOutDir, "${meta.id}.log")
            
            // 可选：写入详细指标
            if (qcDetails) {
                mainLogFile << "[${meta.id}] [${timestamp}] [QC_PASSED] ${qcDetails}\n"
            }
            
        } catch (Exception e) {
            log.warn("Failed to write QC pass log for ${meta.id}: ${e.message}")
        }
        
        return tuple(meta, r1, r2)
    }
    .set { QC_PASSED_SAMPLES }

    // STEP4 remove host
    REMOVE_HOST(QC_PASSED_SAMPLES)

    // // STEP5 second QC, host reads rate
    // qc2 = QC_RMHOST(REMOVE_HOST.out.rmhost)

    // // Use branch for splitting
    // qc2_check = qc2.branch {
    //     passed: it[-1] == "PASS"
    //         return [it[0], it[1], it[2]] // Output meta, r1, r2 for further analysis
    //     failed: it[-1] == "FAIL"
    //         return [it[0], it[3], it[4]] // Output meta, tsv, txt for error display
    // }

    // // QC2 failure log
    // qc2_check.failed.view { meta, tsv, txt ->
    //     def msg = txt.text.trim().replaceAll(/.*FAILED:\s*/, '')
    //     "❌ Sample ${meta.id} QC2 Status: ${msg}"
    // }

    // // STEP6 humann3 and metaphlan4
    // HUMANN_METAPHLAN(qc2_check.passed)

    // // STEP7 pathway analysis
    // PATHWAY(HUMANN_METAPHLAN.out.profile)

    // // STEP8 assembly by megahit
    // ASSEMBLY(qc2_check.passed)

    // // STEP9 gene prediction
    // PREDICT_GENES(ASSEMBLY.out.contigs)

    // // STEP10 amr identification
    // AMRFINDER(PREDICT_GENES.out.genes)

    // // STEP11 vf identification
    // VFFINDER(PREDICT_GENES.out.genes)

    // // STEP12 join genes prediction and input fastq output channels
    // tmp1 = ASSEMBLY.out.contigs.join(PREDICT_GENES.out.genes)
    // genes_for_rpkm = tmp1.join(qc2_check.passed)

    // // STEP13 rpkm for genes
    // RPKM_CALC(genes_for_rpkm)

    // // STEP14 amr rpkm
    // amr_rpkm = ADD_RPKM_TO_AMR(AMRFINDER.out.amr.join(RPKM_CALC.out.rpkm), "amr", 1, 1, 8)
    // // STEP14 vf rpkm
    // vc_rpkm = ADD_RPKM_TO_VF(VFFINDER.out.vf.join(RPKM_CALC.out.rpkm), "vf", 1, 1, 8)

    // completed all steps
    MARK_COMPLETION(qc_results.passed)
}

// 在文件末尾添加简化的onComplete块
workflow.onComplete {
    def completionTime = new Date().format('yyyy-MM-dd HH:mm:ss')
    
    println "\n" + "=" * 50
    if (workflow.success) {
        println "✅ PIPELINE COMPLETED SUCCESSFULLY"
    } else {
        println "❌ PIPELINE COMPLETED WITH ERRORS"
    }
    println "=" * 50
    println "Completion time: ${completionTime}"
    println "Duration: ${workflow.duration}"
    println "Output directory: ${params.outdir}"
    println "=" * 50
    
    // 创建简单的完成标记
    try {
        def status = workflow.success ? "COMPLETED" : "FAILED"
        def markerFile = new File("${params.outdir}/PIPELINE_${status}")
        markerFile << "Pipeline ${status} at ${completionTime}\n"
    } catch (Exception e) {
        // 忽略
    }
}

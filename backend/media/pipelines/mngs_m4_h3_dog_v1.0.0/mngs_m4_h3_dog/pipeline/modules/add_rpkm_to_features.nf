// modules/add_rpkm_to_features.nf
process ADD_RPKM_TO_FEATURES {
    tag "${meta.id} (${feature_type})"

    publishDir "${params.outdir}/${meta.id}/08.${feature_type}_with_fpkm",
        mode: 'copy',
        pattern: "*.with_fpkm.tsv"

    scratch true

    input:
    tuple val(meta), path(feature_file), path(fpkm_file)
    val(feature_type)
    val(feature_key_col)
    val(fpkm_key_col)
    val(fpkm_value_col)

    output:
    tuple val(meta), path("${meta.id}.${feature_type}.with_fpkm.tsv"), emit: results
    
    // 显式捕获日志文件 - 修复这里的变量名
    path "${meta.id}.${feature_type}.add_rpkm.out", emit: custom_stdout
    path "${meta.id}.${feature_type}.add_rpkm.err", emit: custom_stderr

    script:
    // 定义日志文件名变量 - 修复这里的变量名
    def out_log = "${meta.id}.${feature_type}.add_rpkm.out"
    def err_log = "${meta.id}.${feature_type}.add_rpkm.err"

    """
    # 开始处理
    echo "[\\\$(date +'%Y-%m-%d %H:%M:%S')] Adding RPKM to features for sample: ${meta.id} (${feature_type})" > ${out_log}
    
    #!/usr/bin/env python3
    import sys
    import os
    import re
    
    # 获取输入参数
    sample_id = "$meta.id"
    feature_type = "$feature_type"
    feature_file = "$feature_file"
    fpkm_file = "$fpkm_file"
    feature_key_col = int("$feature_key_col") - 1
    fpkm_key_col = int("$fpkm_key_col") - 1
    fpkm_value_col = int("$fpkm_value_col") - 1
    
    output_file = f"{sample_id}.{feature_type}.with_fpkm.tsv"
    
    # 设置日志输出到文件
    log_output = []
    
    def log_message(message):
        log_output.append(message)
        print(message)
    
    log_message("=" * 60)
    log_message(f"样本ID: {sample_id}")
    log_message(f"特征类型: {feature_type}")
    log_message(f"特征文件: {feature_file}")
    log_message(f"FPKM文件: {fpkm_file}")
    log_message(f"输出文件: {output_file}")
    log_message(f"列配置:")
    log_message(f"  - 特征文件key列索引: {feature_key_col} (0-based)")
    log_message(f"  - FPKM文件key列索引: {fpkm_key_col} (0-based)")
    log_message(f"  - FPKM文件值列索引: {fpkm_value_col} (0-based)")
    log_message("=" * 60)
    
    try:
        # 步骤0: 检测特征文件的表头类型
        log_message("\\n步骤0: 检测特征文件的表头类型...")
        
        with open(feature_file, 'r') as f:
            first_line = f.readline().strip()
        
        header_type = "none"
        header_line = ""
        has_header = False
        
        # 检查是否是DIAMOND格式（以#开头）
        if first_line.startswith("#"):
            log_message("检测到DIAMOND格式文件（以#开头的注释行）")
            header_type = "diamond"
            has_header = True
            
            # 读取整个文件找Fields行
            with open(feature_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("# Fields:"):
                        # 提取字段名
                        fields_text = line.replace("# Fields: ", "")
                        # 将逗号分隔转换为制表符分隔
                        header_line = fields_text.replace(", ", "\\t")
                        log_message(f"找到字段定义: {fields_text}")
                        log_message(f"转换后表头: {header_line}")
                        break
            
            if not header_line:
                log_message("警告: 未找到# Fields:行，将使用默认表头")
                header_line = "Query_ID\\tSubject_ID\\tPerc_Ident\\tAlign_Length\\tQuery_Cover\\tSubject_Cover\\tEvalue\\tBit_Score"
                
        # 检查是否是标准表头
        elif re.search(r'Protein id|Query ID|Gene ID', first_line, re.IGNORECASE):
            log_message("检测到标准表头行")
            header_type = "standard"
            has_header = True
            header_line = first_line
        else:
            log_message("未检测到表头，直接处理数据行")
            header_type = "none"
            has_header = False
        
        log_message(f"表头类型: {header_type}")
        
        # 步骤1: 从fpkm文件中提取key-rpkm映射
        log_message("\\n步骤1: 从FPKM文件中提取key-rpkm映射...")
        
        rpkm_map = {}
        fpkm_total = 0
        fpkm_loaded = 0
        
        with open(fpkm_file, 'r') as f:
            for line_num, line in enumerate(f):
                line = line.strip()
                if not line:
                    continue
                
                fpkm_total += 1
                parts = line.split()
                
                if len(parts) > max(fpkm_key_col, fpkm_value_col):
                    key = parts[fpkm_key_col]
                    value = parts[fpkm_value_col]
                    rpkm_map[key] = value
                    fpkm_loaded += 1
        
        log_message(f"提取了 {fpkm_loaded}/{fpkm_total} 个key-rpkm映射")
        
        # 步骤2: 处理特征文件，添加rpkm值
        log_message("\\n步骤2: 处理特征文件并添加RPKM值...")
        
        matched_count = 0
        total_count = 0
        data_count = 0
        
        with open(feature_file, 'r') as fin, open(output_file, 'w') as fout:
            # 写入表头
            if header_type == "diamond":
                # 对于DIAMOND格式，写入提取的表头加上RPKM列
                fout.write(f"{header_line}\\tRPKM\\n")
            elif header_type == "standard":
                # 对于标准表头，原样写入加上RPKM列
                fout.write(f"{header_line}\\tRPKM\\n")
            
            # 处理数据行
            for line_num, line in enumerate(fin):
                line = line.strip()
                
                # 跳过空行
                if not line:
                    continue
                
                # 根据表头类型处理
                if header_type == "diamond":
                    # 跳过所有注释行
                    if line.startswith("#"):
                        continue
                elif header_type == "standard":
                    # 跳过第一行（表头行），已经处理过了
                    if line_num == 0:
                        continue
                
                # 处理数据行
                parts = line.split('\\t')
                total_count += 1
                
                if len(parts) > feature_key_col:
                    key = parts[feature_key_col]
                    rpkm_value = rpkm_map.get(key, 'NA')
                    
                    if rpkm_value != 'NA':
                        matched_count += 1
                    
                    # 写入结果
                    fout.write(f"{line}\\t{rpkm_value}\\n")
                    data_count += 1
                else:
                    # 列数不足
                    fout.write(f"{line}\\tNA\\n")
                    data_count += 1
        
        # 步骤3: 统计信息
        log_message("\\n" + "=" * 60)
        log_message("处理完成！")
        log_message("=" * 60)
        log_message(f"详细统计信息:")
        log_message(f"  - 数据行数: {data_count}")
        log_message(f"  - 成功匹配: {matched_count}")
        log_message(f"  - 未匹配: {data_count - matched_count}")
        
        if data_count > 0:
            match_rate = (matched_count / data_count) * 100
            log_message(f"  - 匹配率: {match_rate:.2f}%")
        
        log_message(f"\\n输出文件信息:")
        log_message(f"  - 文件名: {output_file}")
        
        # 显示输出文件的前几行
        log_message(f"\\n输出文件前3行:")
        with open(output_file, 'r') as f:
            for i, line in enumerate(f):
                if i < 3:
                    log_message(line.rstrip())
                else:
                    break
        
        log_message("=" * 60)
        
    except Exception as e:
        error_msg = f"\\n错误: {str(e)}"
        log_message(error_msg)
        import traceback
        traceback_str = traceback.format_exc()
        for line in traceback_str.split('\\n'):
            if line.strip():
                log_message(line)
        
        # 将错误信息写入err_log文件
        with open('${err_log}', 'a') as f:
            f.write(error_msg + "\\n")
            f.write(traceback_str + "\\n")
        
        sys.exit(1)
    
    # 将日志输出写入文件
    with open('${out_log}', 'a') as f:
        for message in log_output:
            f.write(message + "\\n")
    
    echo "[\\\$(date +'%Y-%m-%d %H:%M:%S')] RPKM addition completed for sample: ${meta.id} (${feature_type})" >> ${out_log}
    """
}
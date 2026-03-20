#!/bin/bash

# GitHub Push Script with Backup and Rollback
# 用于安全地将代码推送到GitHub，并提供回滚功能

set -e  # 遇到错误时退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 配置变量
BACKUP_DIR=".git-backups"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_NAME="backup_${TIMESTAMP}"
LOG_FILE=".git-push-log.txt"

# 函数：打印带颜色的消息
print_message() {
    local color=$1
    local message=$2
    echo -e "${color}${message}${NC}"
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ${message}" >> "$LOG_FILE"
}

# 函数：检查命令是否存在
check_command() {
    if ! command -v "$1" &> /dev/null; then
        print_message "$RED" "错误：$1 未安装"
        exit 1
    fi
}

# 函数：创建完整备份
create_backup() {
    print_message "$BLUE" "正在创建完整备份..."
    
    # 创建备份目录
    mkdir -p "$BACKUP_DIR"
    
    # 获取当前分支和状态信息
    CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "main")
    CURRENT_COMMIT=$(git rev-parse HEAD 2>/dev/null || echo "无提交历史")
    
    # 记录详细的备份信息
    cat > "$BACKUP_DIR/${BACKUP_NAME}_info.txt" << EOF
备份信息
========
备份名称: $BACKUP_NAME
创建时间: $(date '+%Y-%m-%d %H:%M:%S')
当前分支: $CURRENT_BRANCH
当前提交: $CURRENT_COMMIT

文件状态:
$(git status --porcelain 2>/dev/null || echo "无法获取文件状态")

最近的提交:
$(git log --oneline -5 2>/dev/null || echo "无提交历史")
EOF
    
    # 创建完整的工作目录备份（包含未跟踪文件）
    tar -czf "$BACKUP_DIR/${BACKUP_NAME}_full.tar.gz" \
        --exclude=".git" \
        --exclude="node_modules" \
        --exclude="__pycache__" \
        --exclude=".pytest_cache" \
        --exclude="*.pyc" \
        --exclude=".env" \
        --exclude="$BACKUP_DIR" \
        . 2>/dev/null || {
        print_message "$YELLOW" "警告：完整备份创建失败，可能由于没有文件或权限问题"
    }
    
    # 创建Git bundle备份（包含所有分支和提交历史）
    if git rev-parse HEAD &>/dev/null; then
        git bundle create "$BACKUP_DIR/${BACKUP_NAME}.bundle" --all 2>/dev/null || {
            print_message "$YELLOW" "警告：Git bundle备份创建失败"
        }
    else
        print_message "$YELLOW" "警告：没有Git提交历史，跳过bundle备份"
    fi
    
    # 创建当前工作状态的补丁（包含暂存和未暂存的更改）
    git diff HEAD > "$BACKUP_DIR/${BACKUP_NAME}_changes.patch" 2>/dev/null || true
    
    # 保存未跟踪的文件列表
    git ls-files --others --exclude-standard > "$BACKUP_DIR/${BACKUP_NAME}_untracked.txt" 2>/dev/null || true
    
    # 保存Git状态快照
    git status --porcelain > "$BACKUP_DIR/${BACKUP_NAME}_status.txt" 2>/dev/null || true
    
    print_message "$GREEN" "备份创建完成：$BACKUP_NAME"
    print_message "$YELLOW" "备份文件保存在：$BACKUP_DIR/"
    print_message "$BLUE" "备份包含："
    [[ -f "$BACKUP_DIR/${BACKUP_NAME}_full.tar.gz" ]] && print_message "$BLUE" "  - 完整工作目录备份 (${BACKUP_NAME}_full.tar.gz)"
    [[ -f "$BACKUP_DIR/${BACKUP_NAME}.bundle" ]] && print_message "$BLUE" "  - Git历史备份 (${BACKUP_NAME}.bundle)"  
    print_message "$BLUE" "  - 当前更改补丁 (${BACKUP_NAME}_changes.patch)"
    print_message "$BLUE" "  - 未跟踪文件列表 (${BACKUP_NAME}_untracked.txt)"
    print_message "$BLUE" "  - 状态快照 (${BACKUP_NAME}_status.txt)"
}

# 函数：显示详细状态
show_status() {
    print_message "$BLUE" "当前Git状态："
    echo "========================================"
    
    # 显示文件状态统计
    local untracked=$(git status --porcelain 2>/dev/null | grep '^??' | wc -l)
    local modified=$(git status --porcelain 2>/dev/null | grep '^ M' | wc -l)
    local deleted=$(git status --porcelain 2>/dev/null | grep '^ D' | wc -l)
    local added=$(git status --porcelain 2>/dev/null | grep '^A' | wc -l)
    local renamed=$(git status --porcelain 2>/dev/null | grep '^R' | wc -l)
    
    echo "文件状态统计："
    echo "  新增文件: $added"
    echo "  修改文件: $modified" 
    echo "  删除文件: $deleted"
    echo "  重命名文件: $renamed"
    echo "  未跟踪文件: $untracked"
    echo ""
    
    # 显示详细文件列表
    if [[ -n $(git status --porcelain) ]]; then
        echo "变更文件列表："
        git status --porcelain
    else
        echo "没有文件变更"
    fi
    
    echo "========================================"
    echo "当前分支：$(git rev-parse --abbrev-ref HEAD)"
    echo "远程仓库：$(git remote get-url origin 2>/dev/null || echo '未设置')"
    echo "========================================"
}

# 函数：智能添加文件（区分不同类型的变更）
add_files() {
    print_message "$BLUE" "正在智能添加文件..."
    
    # 获取详细的文件状态
    local status_output=$(git status --porcelain 2>/dev/null)
    
    if [[ -z "$status_output" ]]; then
        print_message "$YELLOW" "没有需要添加的文件"
        return 0
    fi
    
    # 统计不同类型的文件
    local untracked=$(echo "$status_output" | grep '^??' | wc -l)
    local modified=$(echo "$status_output" | grep '^ M' | wc -l)
    local deleted=$(echo "$status_output" | grep '^ D' | wc -l)
    local added=$(echo "$status_output" | grep '^A' | wc -l)
    local renamed=$(echo "$status_output" | grep '^R' | wc -l)
    
    print_message "$BLUE" "文件变更统计："
    [[ $untracked -gt 0 ]] && print_message "$YELLOW" "  新增文件: $untracked"
    [[ $modified -gt 0 ]] && print_message "$YELLOW" "  修改文件: $modified"
    [[ $deleted -gt 0 ]] && print_message "$YELLOW" "  删除文件: $deleted"
    [[ $added -gt 0 ]] && print_message "$YELLOW" "  已暂存文件: $added"
    [[ $renamed -gt 0 ]] && print_message "$YELLOW" "  重命名文件: $renamed"
    
    # 显示具体的文件列表
    print_message "$BLUE" "具体文件列表："
    echo "$status_output" | while IFS= read -r line; do
        local status=$(echo "$line" | cut -c1-2)
        local filename=$(echo "$line" | cut -c4-)
        
        case "$status" in
            "??") print_message "$GREEN" "  [新增] $filename" ;;
            " M") print_message "$BLUE" "  [修改] $filename" ;;
            " D") print_message "$RED" "  [删除] $filename" ;;
            "A ") print_message "$GREEN" "  [已添加] $filename" ;;
            "R ") print_message "$YELLOW" "  [重命名] $filename" ;;
            *) print_message "$YELLOW" "  [$status] $filename" ;;
        esac
    done
    
    # 添加所有文件（包括删除的文件）
    print_message "$BLUE" "正在添加所有变更..."
    git add -A
    
    # 验证添加结果
    local staged_files=$(git diff --cached --name-only | wc -l)
    if [[ $staged_files -gt 0 ]]; then
        print_message "$GREEN" "文件添加完成，已暂存 $staged_files 个文件"
        
        # 显示已暂存的文件列表
        print_message "$BLUE" "已暂存的文件："
        git diff --cached --name-status | while IFS= read -r line; do
            print_message "$GREEN" "  $line"
        done
    else
        print_message "$YELLOW" "没有文件被暂存"
    fi
}

# 函数：提交更改
commit_changes() {
    local commit_message=$1
    
    if [[ -z "$commit_message" ]]; then
        commit_message="自动提交 - $(date '+%Y-%m-%d %H:%M:%S')"
    fi
    
    # 检查是否有暂存的更改
    if git diff --cached --quiet; then
        print_message "$YELLOW" "没有需要提交的更改"
        return 0
    fi
    
    print_message "$BLUE" "正在提交更改..."
    git commit -m "$commit_message"
    print_message "$GREEN" "提交完成：$commit_message"
}

# 函数：推送到远程
push_to_remote() {
    local branch=$1
    local force=$2
    
    print_message "$BLUE" "正在推送到远程仓库..."
    
    # 检查远程仓库是否存在
    if ! git remote get-url origin &>/dev/null; then
        print_message "$RED" "错误：未设置远程仓库"
        print_message "$YELLOW" "请先设置远程仓库：git remote add origin <your-repo-url>"
        exit 1
    fi
    
    # 推送命令
    if [[ "$force" == "true" ]]; then
        print_message "$RED" "警告：使用强制推送！"
        git push --force-with-lease origin "$branch"
    else
        git push origin "$branch"
    fi
    
    print_message "$GREEN" "推送完成：$branch"
}

# 函数：回滚到备份（增强版）
rollback_to_backup() {
    local backup_name=$1
    local restore_type=${2:-"full"}  # full, git-only, files-only
    
    if [[ -z "$backup_name" ]]; then
        print_message "$RED" "错误：请指定备份名称"
        echo "可用备份："
        ls -la "$BACKUP_DIR"/*.bundle 2>/dev/null | sed 's/.*backup_/backup_/' | sed 's/\.bundle$//' || echo "无备份文件"
        exit 1
    fi
    
    local bundle_file="$BACKUP_DIR/${backup_name}.bundle"
    local full_backup="$BACKUP_DIR/${backup_name}_full.tar.gz"
    local info_file="$BACKUP_DIR/${backup_name}_info.txt"
    
    # 显示备份信息
    if [[ -f "$info_file" ]]; then
        print_message "$BLUE" "备份信息："
        cat "$info_file"
        echo ""
    fi
    
    print_message "$YELLOW" "警告：即将回滚到备份：$backup_name"
    print_message "$RED" "这将覆盖当前工作目录的所有更改！"
    print_message "$BLUE" "回滚选项："
    print_message "$BLUE" "  full      - 完整回滚（Git历史 + 工作目录）"
    print_message "$BLUE" "  git-only  - 仅回滚Git历史"
    print_message "$BLUE" "  files-only - 仅回滚工作目录文件"
    
    read -p "选择回滚类型 (full/git-only/files-only) [默认: full]: " -r
    restore_type=${REPLY:-"full"}
    
    read -p "确定要继续回滚吗？(y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_message "$BLUE" "正在回滚 ($restore_type)..."
        
        case "$restore_type" in
            "full")
                rollback_full "$backup_name"
                ;;
            "git-only")
                rollback_git_only "$backup_name"
                ;;
            "files-only")
                rollback_files_only "$backup_name"
                ;;
            *)
                print_message "$RED" "无效的回滚类型：$restore_type"
                exit 1
                ;;
        esac
        
        print_message "$GREEN" "回滚完成：$backup_name ($restore_type)"
    else
        print_message "$YELLOW" "回滚已取消"
        exit 0
    fi
}

# 函数：完整回滚
rollback_full() {
    local backup_name=$1
    local bundle_file="$BACKUP_DIR/${backup_name}.bundle"
    local full_backup="$BACKUP_DIR/${backup_name}_full.tar.gz"
    
    # 创建临时目录
    local temp_dir=$(mktemp -d)
    
    # 从bundle恢复Git历史
    if [[ -f "$bundle_file" ]]; then
        print_message "$BLUE" "正在恢复Git历史..."
        git clone "$bundle_file" "$temp_dir"
        cd "$temp_dir"
        git checkout $(git rev-parse HEAD)
        cd - > /dev/null
    fi
    
    # 从完整备份恢复工作目录
    if [[ -f "$full_backup" ]]; then
        print_message "$BLUE" "正在恢复工作目录..."
        
        # 备份当前未跟踪的文件（可选）
        if [[ -n $(git ls-files --others --exclude-standard) ]]; then
            local current_untracked_backup="$BACKUP_DIR/current_untracked_$(date +%Y%m%d_%H%M%S).tar.gz"
            print_message "$YELLOW" "备份当前未跟踪文件到: $current_untracked_backup"
            tar -czf "$current_untracked_backup" $(git ls-files --others --exclude-standard) 2>/dev/null || true
        fi
        
        # 解压完整备份
        tar -xzf "$full_backup"
        
        # 重新初始化Git仓库
        if [[ -f "$bundle_file" ]]; then
            rm -rf .git
            cp -r "$temp_dir/.git" .
        fi
    fi
    
    # 清理临时目录
    rm -rf "$temp_dir"
}

# 函数：仅回滚Git历史
rollback_git_only() {
    local backup_name=$1
    local bundle_file="$BACKUP_DIR/${backup_name}.bundle"
    
    if [[ ! -f "$bundle_file" ]]; then
        print_message "$RED" "错误：Git bundle备份文件不存在"
        exit 1
    fi
    
    print_message "$BLUE" "正在从bundle恢复Git历史..."
    
    # 创建临时目录并从bundle克隆
    local temp_dir=$(mktemp -d)
    git clone "$bundle_file" "$temp_dir"
    
    # 获取备份中的最新提交
    local backup_commit=$(cd "$temp_dir" && git rev-parse HEAD)
    
    # 重置当前仓库到备份状态
    git fetch "$temp_dir" +refs/heads/*:refs/remotes/backup/*
    git reset --hard "$backup_commit"
    
    # 清理临时目录
    rm -rf "$temp_dir"
}

# 函数：仅回滚工作目录文件
rollback_files_only() {
    local backup_name=$1
    local full_backup="$BACKUP_DIR/${backup_name}_full.tar.gz"
    
    if [[ ! -f "$full_backup" ]]; then
        print_message "$RED" "错误：完整备份文件不存在"
        exit 1
    fi
    
    print_message "$BLUE" "正在从完整备份恢复工作目录..."
    
    # 备份当前未跟踪的文件
    if [[ -n $(git ls-files --others --exclude-standard) ]]; then
        local current_untracked_backup="$BACKUP_DIR/current_untracked_$(date +%Y%m%d_%H%M%S).tar.gz"
        print_message "$YELLOW" "备份当前未跟踪文件到: $current_untracked_backup"
        tar -czf "$current_untracked_backup" $(git ls-files --others --exclude-standard) 2>/dev/null || true
    fi
    
    # 解压完整备份到当前目录
    tar -xzf "$full_backup"
}

# 函数：清理旧备份（增强版）
cleanup_old_backups() {
    local keep_days=${1:-7}  # 默认保留7天
    
    print_message "$BLUE" "正在清理旧备份（保留 $keep_days 天）..."
    
    # 清理不同类型的备份文件
    local deleted_count=0
    
    # 清理bundle备份
    while IFS= read -r -d '' file; do
        rm -f "$file"
        ((deleted_count++))
        print_message "$YELLOW" "  删除: $(basename "$file")"
    done < <(find "$BACKUP_DIR" -name "backup_*.bundle" -type f -mtime +$keep_days -print0)
    
    # 清理完整备份
    while IFS= read -r -d '' file; do
        rm -f "$file"
        ((deleted_count++))
        print_message "$YELLOW" "  删除: $(basename "$file")"
    done < <(find "$BACKUP_DIR" -name "backup_*_full.tar.gz" -type f -mtime +$keep_days -print0)
    
    # 清理补丁文件
    while IFS= read -r -d '' file; do
        rm -f "$file"
        ((deleted_count++))
        print_message "$YELLOW" "  删除: $(basename "$file")"
    done < <(find "$BACKUP_DIR" -name "backup_*_changes.patch" -type f -mtime +$keep_days -print0)
    
    # 清理未跟踪文件列表
    while IFS= read -r -d '' file; do
        rm -f "$file"
        ((deleted_count++))
        print_message "$YELLOW" "  删除: $(basename "$file")"
    done < <(find "$BACKUP_DIR" -name "backup_*_untracked.txt" -type f -mtime +$keep_days -print0)
    
    # 清理状态快照
    while IFS= read -r -d '' file; do
        rm -f "$file"
        ((deleted_count++))
        print_message "$YELLOW" "  删除: $(basename "$file")"
    done < <(find "$BACKUP_DIR" -name "backup_*_status.txt" -type f -mtime +$keep_days -print0)
    
    # 清理备份信息文件
    while IFS= read -r -d '' file; do
        rm -f "$file"
        ((deleted_count++))
        print_message "$YELLOW" "  删除: $(basename "$file")"
    done < <(find "$BACKUP_DIR" -name "backup_*_info.txt" -type f -mtime +$keep_days -print0)
    
    if [[ $deleted_count -eq 0 ]]; then
        print_message "$GREEN" "没有需要清理的旧备份"
    else
        print_message "$GREEN" "清理完成，共删除 $deleted_count 个备份文件"
    fi
}

# 函数：列出所有备份
list_backups() {
    print_message "$BLUE" "可用备份列表："
    echo "========================================"
    
    if [[ ! -d "$BACKUP_DIR" ]]; then
        print_message "$YELLOW" "备份目录不存在"
        return 0
    fi
    
    # 查找所有备份基础名称（从完整备份文件中提取）
    local backup_names=()
    while IFS= read -r -d '' file; do
        local basename=$(basename "$file" _full.tar.gz)
        backup_names+=("$basename")
    done < <(find "$BACKUP_DIR" -name "backup_*_full.tar.gz" -type f -print0)
    
    # 如果没有找到完整备份，尝试查找bundle文件
    if [[ ${#backup_names[@]} -eq 0 ]]; then
        while IFS= read -r -d '' file; do
            local basename=$(basename "$file" .bundle)
            backup_names+=("$basename")
        done < <(find "$BACKUP_DIR" -name "backup_*.bundle" -type f -print0)
    fi
    
    if [[ ${#backup_names[@]} -eq 0 ]]; then
        print_message "$YELLOW" "没有找到备份文件"
        return 0
    fi
    
    # 按时间排序（最新的在前）
    IFS=$'\n' backup_names=($(sort -r <<<"${backup_names[*]}"))
    
    for backup_name in "${backup_names[@]}"; do
        local info_file="$BACKUP_DIR/${backup_name}_info.txt"
        local full_backup="$BACKUP_DIR/${backup_name}_full.tar.gz"
        local bundle_file="$BACKUP_DIR/${backup_name}.bundle"
        local backup_date=$(echo "$backup_name" | sed 's/backup_//' | sed 's/_/ /')
        
        echo
        print_message "$GREEN" "备份名称: $backup_name"
        print_message "$BLUE" "备份日期: $backup_date"
        
        # 显示文件大小
        local full_size="N/A"
        local bundle_size="N/A"
        
        [[ -f "$full_backup" ]] && full_size=$(du -h "$full_backup" 2>/dev/null | cut -f1)
        [[ -f "$bundle_file" ]] && bundle_size=$(du -h "$bundle_file" 2>/dev/null | cut -f1)
        
        print_message "$BLUE" "文件大小:"
        [[ -f "$full_backup" ]] && print_message "$BLUE" "  完整备份: $full_size"
        [[ -f "$bundle_file" ]] && print_message "$BLUE" "  Git Bundle: $bundle_size"
        
        # 显示备份信息（如果有）
        if [[ -f "$info_file" ]]; then
            print_message "$BLUE" "备份信息:"
            grep -E "(当前分支|文件状态|最近的提交)" "$info_file" 2>/dev/null | head -10 | sed 's/^/  /'
        fi
        
        echo "----------------------------------------"
    done
    
    echo
    print_message "$YELLOW" "备份总数: ${#backup_names[@]}"
    print_message "$BLUE" "备份目录: $BACKUP_DIR"
}

# 函数：显示帮助
show_help() {
    echo "GitHub Push Script with Enhanced Backup and Rollback"
    echo "=================================================="
    echo
    echo "用法：$0 [选项] [参数]"
    echo
    echo "选项："
    echo "  push [message]     - 创建完整备份并推送（默认操作）"
    echo "  backup             - 仅创建完整备份"
    echo "  status             - 显示详细的Git状态"
    echo "  rollback <name>    - 交互式回滚到指定备份"
    echo "  cleanup [days]     - 清理旧备份（默认保留7天）"
    echo "  force-push [msg]   - 强制推送（谨慎使用）"
    echo "  list-backups       - 列出所有可用备份"
    echo "  help               - 显示此帮助信息"
    echo
    echo "示例："
    echo "  $0 push \"添加新功能\""
    echo "  $0 backup"
    echo "  $0 rollback backup_20240320_143000"
    echo "  $0 cleanup 3"
    echo "  $0 list-backups"
    echo
    echo "备份文件说明："
    echo "  backup_*.bundle          - Git历史备份（所有分支和提交）"
    echo "  backup_*_full.tar.gz     - 完整工作目录备份（包含未跟踪文件）"
    echo "  backup_*_changes.patch   - 当前更改补丁"
    echo "  backup_*_untracked.txt   - 未跟踪文件列表"
    echo "  backup_*_status.txt      - Git状态快照"
    echo "  backup_*_info.txt        - 备份详细信息"
    echo
    echo "备份文件保存在：$BACKUP_DIR/"
    echo "日志文件：$LOG_FILE"
}

# 主函数
main() {
    # 检查必要命令
    check_command "git"
    check_command "rsync"
    
    # 确保在Git仓库中
    if ! git rev-parse --git-dir &>/dev/null; then
        print_message "$RED" "错误：当前目录不是Git仓库"
        exit 1
    fi
    
    # 创建日志文件
    touch "$LOG_FILE"
    
    # 默认操作
    if [[ $# -eq 0 ]]; then
        ACTION="push"
    else
        ACTION=$1
        shift
    fi
    
    case $ACTION in
        "push")
            show_status
            create_backup
            add_files
            commit_changes "$1"
            push_to_remote "$(git rev-parse --abbrev-ref HEAD)" "false"
            cleanup_old_backups
            ;;
        "backup")
            create_backup
            ;;
        "status")
            show_status
            ;;
        "rollback")
            rollback_to_backup "$1"
            ;;
        "cleanup")
            cleanup_old_backups "$1"
            ;;
        "force-push")
            show_status
            create_backup
            add_files
            commit_changes "$1"
            push_to_remote "$(git rev-parse --abbrev-ref HEAD)" "true"
            ;;
        "help"|"-h"|"--help")
            show_help
            ;;
        "list-backups")
            list_backups
            ;;
        *)
            print_message "$RED" "错误：未知操作 '$ACTION'"
            show_help
            exit 1
            ;;
    esac
    
    print_message "$GREEN" "操作完成！"
}

# 运行主函数
main "$@"
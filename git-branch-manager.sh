#!/bin/bash

# Git分支管理脚本
# 用于管理多个分支，支持特性分支工作流

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
NC='\033[0m'

# 配置
MAIN_BRANCH="main"
DEVELOP_BRANCH="develop"
FEATURE_PREFIX="feature/"
BUGFIX_PREFIX="bugfix/"
HOTFIX_PREFIX="hotfix/"

# 函数：打印带颜色的消息
print_message() {
    local color=$1
    local message=$2
    echo -e "${color}${message}${NC}"
}

# 函数：获取当前分支
current_branch() {
    git rev-parse --abbrev-ref HEAD
}

# 函数：检查分支是否存在
branch_exists() {
    git show-ref --verify --quiet "refs/heads/$1"
    return $?
}

# 函数：显示所有分支
show_branches() {
    print_message "$BLUE" "=== 分支列表 ==="
    echo
    
    # 显示本地分支
    print_message "$GREEN" "本地分支："
    git branch -vv
    echo
    
    # 显示远程分支
    print_message "$GREEN" "远程分支："
    git branch -r -vv
    echo
    
    # 显示当前分支
    print_message "$YELLOW" "当前分支：$(current_branch)"
}

# 函数：创建新分支
create_branch() {
    local branch_name=$1
    local base_branch=$2
    
    if [[ -z "$branch_name" ]]; then
        print_message "$RED" "错误：请提供分支名称"
        return 1
    fi
    
    if [[ -z "$base_branch" ]]; then
        base_branch="$DEVELOP_BRANCH"
    fi
    
    if branch_exists "$branch_name"; then
        print_message "$RED" "错误：分支 '$branch_name' 已存在"
        return 1
    fi
    
    if ! branch_exists "$base_branch"; then
        print_message "$RED" "错误：基础分支 '$base_branch' 不存在"
        return 1
    fi
    
    print_message "$BLUE" "正在创建分支 '$branch_name' 基于 '$base_branch'..."
    git checkout "$base_branch"
    git pull origin "$base_branch"
    git checkout -b "$branch_name"
    
    print_message "$GREEN" "分支创建完成：$branch_name"
}

# 函数：切换分支
switch_branch() {
    local branch_name=$1
    
    if [[ -z "$branch_name" ]]; then
        print_message "$RED" "错误：请提供分支名称"
        return 1
    fi
    
    if ! branch_exists "$branch_name"; then
        print_message "$RED" "错误：分支 '$branch_name' 不存在"
        return 1
    fi
    
    print_message "$BLUE" "正在切换到分支 '$branch_name'..."
    git checkout "$branch_name"
    
    print_message "$GREEN" "已切换到分支：$branch_name"
}

# 函数：删除分支
delete_branch() {
    local branch_name=$1
    local force=$2
    
    if [[ -z "$branch_name" ]]; then
        print_message "$RED" "错误：请提供分支名称"
        return 1
    fi
    
    if ! branch_exists "$branch_name"; then
        print_message "$RED" "错误：分支 '$branch_name' 不存在"
        return 1
    fi
    
    current=$(current_branch)
    if [[ "$current" == "$branch_name" ]]; then
        print_message "$RED" "错误：不能删除当前分支"
        return 1
    fi
    
    local delete_cmd="git branch -d"
    if [[ "$force" == "force" ]]; then
        delete_cmd="git branch -D"
    fi
    
    print_message "$YELLOW" "正在删除分支 '$branch_name'..."
    $delete_cmd "$branch_name"
    
    print_message "$GREEN" "分支已删除：$branch_name"
}

# 函数：合并分支
merge_branch() {
    local source_branch=$1
    local target_branch=$2
    
    if [[ -z "$source_branch" ]] || [[ -z "$target_branch" ]]; then
        print_message "$RED" "错误：请提供源分支和目标分支"
        return 1
    fi
    
    if ! branch_exists "$source_branch" || ! branch_exists "$target_branch"; then
        print_message "$RED" "错误：指定的分支不存在"
        return 1
    fi
    
    current=$(current_branch)
    if [[ "$current" != "$target_branch" ]]; then
        print_message "$BLUE" "正在切换到目标分支 '$target_branch'..."
        git checkout "$target_branch"
    fi
    
    print_message "$BLUE" "正在拉取最新更改..."
    git pull origin "$target_branch"
    
    print_message "$BLUE" "正在合并 '$source_branch' 到 '$target_branch'..."
    git merge "$source_branch" --no-ff
    
    print_message "$GREEN" "合并完成：$source_branch -> $target_branch"
}

# 函数：推送分支
push_branch() {
    local branch_name=$1
    local set_upstream=$2
    
    if [[ -z "$branch_name" ]]; then
        branch_name=$(current_branch)
    fi
    
    if ! branch_exists "$branch_name"; then
        print_message "$RED" "错误：分支 '$branch_name' 不存在"
        return 1
    fi
    
    print_message "$BLUE" "正在推送分支 '$branch_name'..."
    
    if [[ "$set_upstream" == "set-upstream" ]]; then
        git push --set-upstream origin "$branch_name"
    else
        git push origin "$branch_name"
    fi
    
    print_message "$GREEN" "推送完成：$branch_name"
}

# 函数：创建特性分支
create_feature() {
    local feature_name=$1
    
    if [[ -z "$feature_name" ]]; then
        print_message "$RED" "错误：请提供特性名称"
        return 1
    fi
    
    local branch_name="${FEATURE_PREFIX}${feature_name}"
    create_branch "$branch_name" "$DEVELOP_BRANCH"
}

# 函数：创建修复分支
create_bugfix() {
    local bugfix_name=$1
    
    if [[ -z "$bugfix_name" ]]; then
        print_message "$RED" "错误：请提供修复名称"
        return 1
    fi
    
    local branch_name="${BUGFIX_PREFIX}${bugfix_name}"
    create_branch "$branch_name" "$DEVELOP_BRANCH"
}

# 函数：创建热修复分支
create_hotfix() {
    local hotfix_name=$1
    
    if [[ -z "$hotfix_name" ]]; then
        print_message "$RED" "错误：请提供热修复名称"
        return 1
    fi
    
    local branch_name="${HOTFIX_PREFIX}${hotfix_name}"
    create_branch "$branch_name" "$MAIN_BRANCH"
}

# 函数：同步分支
sync_branch() {
    local branch_name=$1
    
    if [[ -z "$branch_name" ]]; then
        branch_name=$(current_branch)
    fi
    
    print_message "$BLUE" "正在同步分支 '$branch_name'..."
    
    # 获取远程更新
    git fetch origin
    
    # 检查是否存在远程分支
    if git show-ref --verify --quiet "refs/remotes/origin/$branch_name"; then
        # 如果当前分支就是要同步的分支
        if [[ "$(current_branch)" == "$branch_name" ]]; then
            git pull origin "$branch_name"
        else
            print_message "$YELLOW" "远程分支存在，但当前不在该分支上"
        fi
    else
        print_message "$YELLOW" "远程分支 '$branch_name' 不存在"
    fi
    
    print_message "$GREEN" "同步完成：$branch_name"
}

# 函数：显示分支状态
branch_status() {
    local branch_name=$1
    
    if [[ -z "$branch_name" ]]; then
        branch_name=$(current_branch)
    fi
    
    print_message "$BLUE" "=== 分支状态：$branch_name ==="
    echo
    
    # 显示分支信息
    git log --oneline -5
    echo
    
    # 显示与远程分支的差异
    if git show-ref --verify --quiet "refs/remotes/origin/$branch_name"; then
        print_message "$YELLOW" "与远程分支的差异："
        git diff "origin/$branch_name" --stat
        echo
        
        # 显示未推送的提交
        local unpushed=$(git log "origin/$branch_name..HEAD" --oneline | wc -l)
        if [[ $unpushed -gt 0 ]]; then
            print_message "$GREEN" "未推送的提交数：$unpushed"
            git log "origin/$branch_name..HEAD" --oneline
        else
            print_message "$YELLOW" "没有未推送的提交"
        fi
    else
        print_message "$YELLOW" "远程分支不存在"
    fi
    
    # 显示未提交的更改
    if [[ -n $(git status --porcelain) ]]; then
        echo
        print_message "$RED" "未提交的更改："
        git status --short
    fi
}

# 函数：清理已合并的分支
cleanup_merged() {
    local base_branch=$1
    
    if [[ -z "$base_branch" ]]; then
        base_branch="$DEVELOP_BRANCH"
    fi
    
    print_message "$BLUE" "正在清理已合并到 '$base_branch' 的分支..."
    
    # 切换到基础分支
    git checkout "$base_branch"
    git pull origin "$base_branch"
    
    # 获取已合并的分支列表
    local merged_branches=$(git branch --merged | grep -v "^*" | grep -v "$base_branch" | grep -v "$MAIN_BRANCH" | sed 's/^ *//')
    
    if [[ -z "$merged_branches" ]]; then
        print_message "$YELLOW" "没有已合并的分支需要清理"
        return 0
    fi
    
    print_message "$YELLOW" "以下分支将被删除："
    echo "$merged_branches"
    echo
    
    read -p "确定要删除这些分支吗？(y/N): " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "$merged_branches" | while read -r branch; do
            if [[ -n "$branch" ]]; then
                git branch -d "$branch" 2>/dev/null || true
            fi
        done
        print_message "$GREEN" "清理完成"
    else
        print_message "$YELLOW" "清理已取消"
    fi
}

# 函数：显示帮助
show_help() {
    echo "Git分支管理脚本"
    echo "=================="
    echo
    echo "用法：$0 [选项] [参数]"
    echo
    echo "分支管理："
    echo "  list                           - 显示所有分支"
    echo "  create <branch> [base]         - 创建新分支"
    echo "  switch <branch>                - 切换分支"
    echo "  delete <branch> [force]        - 删除分支"
    echo "  merge <source> <target>        - 合并分支"
    echo "  push [branch] [set-upstream]   - 推送分支"
    echo "  sync [branch]                  - 同步分支"
    echo "  status [branch]                - 显示分支状态"
    echo
    echo "工作流："
    echo "  feature <name>                  - 创建特性分支"
    echo "  bugfix <name>                   - 创建修复分支"
    echo "  hotfix <name>                   - 创建热修复分支"
    echo "  cleanup-merged [base]           - 清理已合并分支"
    echo
    echo "示例："
    echo "  $0 list"
    echo "  $0 feature login-system"
    echo "  $0 merge feature/login-system develop"
    echo "  $0 cleanup-merged"
    echo
    echo "当前分支：$(current_branch)"
    echo "主分支：$MAIN_BRANCH"
    echo "开发分支：$DEVELOP_BRANCH"
}

# 主函数
main() {
    if [[ $# -eq 0 ]]; then
        show_help
        exit 0
    fi
    
    ACTION=$1
    shift
    
    case $ACTION in
        "list"|"ls")
            show_branches
            ;;
        "create")
            create_branch "$1" "$2"
            ;;
        "switch"|"checkout")
            switch_branch "$1"
            ;;
        "delete"|"remove")
            delete_branch "$1" "$2"
            ;;
        "merge")
            merge_branch "$1" "$2"
            ;;
        "push")
            push_branch "$1" "$2"
            ;;
        "sync"|"pull")
            sync_branch "$1"
            ;;
        "status")
            branch_status "$1"
            ;;
        "feature")
            create_feature "$1"
            ;;
        "bugfix")
            create_bugfix "$1"
            ;;
        "hotfix")
            create_hotfix "$1"
            ;;
        "cleanup-merged")
            cleanup_merged "$1"
            ;;
        "help"|"-h"|"--help")
            show_help
            ;;
        *)
            print_message "$RED" "错误：未知操作 '$ACTION'"
            show_help
            exit 1
            ;;
    esac
}

# 运行主函数
main "$@"
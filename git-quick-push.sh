#!/bin/bash

# Git快速推送脚本
# 简化版，用于快速推送代码

set -e

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# 获取当前分支
current_branch=$(git rev-parse --abbrev-ref HEAD)

# 检查是否有远程仓库
if ! git remote get-url origin &>/dev/null; then
    echo -e "${RED}错误：未设置远程仓库${NC}"
    echo "请先设置远程仓库："
    echo "git remote add origin <your-repo-url>"
    exit 1
fi

# 检查是否有变更
if [[ -z $(git status --porcelain) ]]; then
    echo -e "${YELLOW}没有需要提交的变更${NC}"
    exit 0
fi

# 显示状态
echo -e "${YELLOW}当前分支：${current_branch}${NC}"
echo -e "${YELLOW}检测到变更，正在处理...${NC}"

# 添加所有文件
git add .

# 获取提交信息
if [[ -n "$1" ]]; then
    commit_message="$1"
else
    commit_message="快速提交 - $(date '+%Y-%m-%d %H:%M:%S')"
fi

# 提交更改
git commit -m "$commit_message"
echo -e "${GREEN}✓ 提交完成：${commit_message}${NC}"

# 推送到远程
echo -e "${YELLOW}正在推送到远程仓库...${NC}"
git push origin "$current_branch"
echo -e "${GREEN}✓ 推送完成！${NC}"

# 显示提交历史
echo -e "${YELLOW}最近提交：${NC}"
git log --oneline -3
# GitHub 推送脚本使用指南

这个目录包含了几个用于简化Git操作的脚本，特别适用于BioPipe项目的开发工作流。

## 📋 脚本列表

### 1. `git-push-with-backup.sh` - 主要推送脚本
功能最全面的脚本，支持备份、回滚和详细的错误处理。

### 2. `git-branch-manager.sh` - 分支管理脚本
用于管理Git分支，支持特性分支工作流。

### 3. `git-quick-push.sh` - 快速推送脚本
简化版脚本，用于快速推送代码变更。

## 🚀 快速开始

### 设置执行权限
```bash
chmod +x git-push-with-backup.sh git-branch-manager.sh git-quick-push.sh
```

### 配置远程仓库（如果尚未设置）
```bash
git remote add origin https://github.com/your-username/your-repo.git
```

## 📖 详细使用说明

### 1. git-push-with-backup.sh 使用说明

#### 基本推送（推荐）
```bash
# 创建备份并推送代码
./git-push-with-backup.sh push "你的提交信息"

# 或者使用默认提交信息
./git-push-with-backup.sh push
```

#### 其他操作
```bash
# 仅创建备份
./git-push-with-backup.sh backup

# 显示当前状态
./git-push-with-backup.sh status

# 回滚到指定备份
./git-push-with-backup.sh rollback backup_20240320_143000

# 清理旧备份（保留7天）
./git-push-with-backup.sh cleanup

# 清理旧备份（保留3天）
./git-push-with-backup.sh cleanup 3

# 强制推送（谨慎使用）
./git-push-with-backup.sh force-push "紧急修复"
```

#### 备份机制
- **自动备份**：每次推送前自动创建备份
- **备份位置**：`.git-backups/` 目录
- **备份类型**：
  - Git Bundle：完整仓库备份
  - Patch文件：当前变更的补丁
- **日志记录**：`.git-push-log.txt` 文件记录所有操作

### 2. git-branch-manager.sh 使用说明

#### 查看分支
```bash
# 显示所有分支
./git-branch-manager.sh list
```

#### 创建分支
```bash
# 创建特性分支
./git-branch-manager.sh feature login-system

# 创建修复分支
./git-branch-manager.sh bugfix auth-error

# 创建热修复分支
./git-branch-manager.sh hotfix critical-bug

# 创建自定义分支
./git-branch-manager.sh create my-branch develop
```

#### 分支操作
```bash
# 切换分支
./git-branch-manager.sh switch feature/login-system

# 推送分支
./git-branch-manager.sh push feature/login-system

# 同步分支
./git-branch-manager.sh sync feature/login-system

# 查看分支状态
./git-branch-manager.sh status feature/login-system

# 删除分支
./git-branch-manager.sh delete old-branch
./git-branch-manager.sh delete old-branch force  # 强制删除
```

#### 合并分支
```bash
# 合并特性分支到开发分支
./git-branch-manager.sh merge feature/login-system develop
```

#### 清理工作流
```bash
# 清理已合并的分支
./git-branch-manager.sh cleanup-merged
```

### 3. git-quick-push.sh 使用说明

最简单的推送方式：
```bash
# 快速推送（使用默认提交信息）
./git-quick-push.sh

# 快速推送（自定义提交信息）
./git-quick-push.sh "修复登录问题"
```

## 🔄 推荐工作流

### 特性开发工作流
```bash
# 1. 创建特性分支
./git-branch-manager.sh feature new-feature

# 2. 开发代码...
# 3. 快速推送
./git-quick-push.sh "实现新功能"

# 4. 完成开发后，合并到开发分支
./git-branch-manager.sh merge feature/new-feature develop

# 5. 清理已合并的分支
./git-branch-manager.sh cleanup-merged
```

### 紧急修复工作流
```bash
# 1. 创建热修复分支
./git-branch-manager.sh hotfix critical-fix

# 2. 修复代码...
# 3. 推送修复
./git-push-with-backup.sh push "修复关键问题"

# 4. 合并到主分支
./git-branch-manager.sh merge hotfix/critical-fix main

# 5. 同步到开发分支
./git-branch-manager.sh merge main develop
```

## 🛡️ 安全特性

### 备份机制
- **自动备份**：每次推送前自动创建备份
- **回滚支持**：可以轻松回滚到任何备份点
- **多重备份**：支持Git Bundle和Patch两种备份格式

### 错误处理
- **命令检查**：自动检查所需命令是否可用
- **状态验证**：验证Git仓库状态和远程连接
- **详细日志**：完整的操作日志记录

### 分支保护
- **当前分支保护**：防止删除当前分支
- **强制删除确认**：需要用户确认危险操作
- **合并冲突检测**：提前检测潜在的合并冲突

## ⚠️ 注意事项

1. **首次使用**：确保已正确设置Git远程仓库
2. **备份存储**：备份文件存储在本地，建议定期清理旧备份
3. **强制操作**：强制推送和删除操作需要谨慎使用
4. **网络连接**：推送操作需要稳定的网络连接

## 🛠️ 故障排除

### 常见问题

**问题：推送失败**
```bash
# 检查远程仓库设置
git remote -v

# 检查网络连接
git ls-remote origin

# 使用详细模式查看错误
./git-push-with-backup.sh push "测试" 2>&1 | tee error.log
```

**问题：备份回滚失败**
```bash
# 检查备份文件是否存在
ls -la .git-backups/

# 手动回滚
git checkout backup_20240320_143000
git reset --hard backup_20240320_143000
```

**问题：分支合并冲突**
```bash
# 手动解决冲突
git status
git add .
git commit -m "解决合并冲突"
```

## 📚 相关命令

### 基础Git命令参考
```bash
# 查看状态
git status

# 查看提交历史
git log --oneline -10

# 查看分支
git branch -a

# 查看远程信息
git remote -v

# 查看差异
git diff
```

### 高级操作
```bash
# 查看 reflog（所有操作历史）
git reflog

# 恢复到指定提交
git reset --hard commit_hash

# 强制拉取（覆盖本地更改）
git fetch origin
git reset --hard origin/branch_name
```

## 📞 支持

如果遇到问题：
1. 检查Git版本：`git --version`
2. 查看脚本帮助：`./git-push-with-backup.sh help`
3. 检查日志文件：`.git-push-log.txt`
4. 确保有执行权限：`chmod +x script_name.sh`

---

*这些脚本旨在简化Git操作，但请确保理解每个操作的影响，特别是在生产环境中使用。*
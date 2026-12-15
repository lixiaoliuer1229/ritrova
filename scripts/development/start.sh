#!/bin/sh
# 从任意工作目录启动开发环境，前台展示两个服务的日志。
set -eu
cd "$(dirname "$0")/../.."
if [ ! -x .venv/bin/python ]; then
    echo "请按 README 创建 .venv 并安装项目依赖。" >&2
    exit 1
fi
exec .venv/bin/python scripts/development/local.py start

#!/bin/sh
# 仅通知本项目的本地启动器退出，不按端口终止其他进程。
set -eu
cd "$(dirname "$0")/../.."
exec .venv/bin/python scripts/development/local.py stop

"""管理 macOS/Linux 本地开发进程，使用文件锁防止重复启动。"""

import fcntl
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

RUN = Path(".ritrova-run")
STOP = RUN / "stop"
WEB = "http://127.0.0.1:3000"
API = "http://127.0.0.1:8000"


def serve():
    """只管理本次创建的子进程，启动失败或收到退出请求时一起回收。"""
    STOP.unlink(missing_ok=True)
    processes = []
    try:
        for args in (["-m", "uvicorn", "rag.app:create_app", "--factory", "--host", "127.0.0.1", "--port", "8000"],
                     ["-m", "http.server", "3000", "--bind", "127.0.0.1", "--directory", "web"]):
            processes.append(subprocess.Popen([sys.executable, *args], env=dict(os.environ, RITROVA_ENV="development")))
        deadline = time.monotonic() + 20
        ready = False
        while not STOP.exists():
            if any(p.poll() is not None for p in processes):
                sys.exit("服务已退出，请检查依赖及 3000、8000 端口。")
            if not ready:
                if time.monotonic() > deadline:
                    sys.exit("本地服务启动超时。")
                try:
                    for url in (WEB + "/config.json", API + "/upload-settings"):
                        with urlopen(url, timeout=1):
                            pass
                except (URLError, TimeoutError):
                    time.sleep(0.2)
                    continue
                ready = True
                print(f"上传页 {WEB}/   接口文档 {API}/docs   Ctrl+C 停止", flush=True)
            time.sleep(0.2)
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        STOP.unlink(missing_ok=True)


def request_stop(signum, frame):
    """让主循环统一处理终端中断和终止请求。"""
    STOP.touch()


def main(action):
    """启动时独占项目锁，停止时等待持锁进程清理完毕。"""
    RUN.mkdir(mode=0o700, exist_ok=True)
    with (RUN / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if action == "start":
                sys.exit("本项目的开发服务已经在运行。")
            STOP.touch()
            fcntl.flock(lock, fcntl.LOCK_EX)
            print("本地开发服务已停止。")
            return
        if action == "stop":
            print("没有由本脚本启动的服务。")
            return
        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)
        serve()


if __name__ == "__main__":
    main(sys.argv[1])

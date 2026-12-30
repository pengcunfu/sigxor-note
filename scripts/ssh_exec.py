#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
远端运维小工具：用仓库根目录 .env 里的凭据在服务器上执行命令 / 上传下载文件。

用法（在仓库根目录执行）：
  python scripts/ssh_exec.py "systemctl status signote-server --no-pager"
  python scripts/ssh_exec.py --upload local.txt /tmp/local.txt
  python scripts/ssh_exec.py --download /var/lib/signote/signote-server.db ./backup.db

不传命令时进入简易交互模式（逐行执行）。
"""

import sys

try:
    import paramiko  # noqa: F401
except ImportError:
    sys.exit("缺少依赖 paramiko，请先安装：pip install paramiko")

import deploy_common as common


def main():
    args = sys.argv[1:]
    common.load_env()
    try:
        ssh = common.connect_ssh()
    except RuntimeError as e:
        sys.exit(f"[错误] {e}")
    try:
        if len(args) == 3 and args[0] in ("--upload", "--download"):
            sftp = ssh.open_sftp()
            try:
                if args[0] == "--upload":
                    sftp.put(args[1], args[2])
                    print(f"已上传 {args[1]} -> {args[2]}")
                else:
                    sftp.get(args[1], args[2])
                    print(f"已下载 {args[1]} -> {args[2]}")
            finally:
                sftp.close()
            return 0

        if args:
            cmd = " ".join(args)
            _, stdout, stderr = ssh.exec_command(cmd)
            out = stdout.read().decode("utf-8", "replace")
            err = stderr.read().decode("utf-8", "replace")
            rc = stdout.channel.recv_exit_status()
            if out:
                print(out, end="" if out.endswith("\n") else "\n")
            if err:
                print(err, end="" if err.endswith("\n") else "\n", file=sys.stderr)
            return rc

        print("进入交互模式，输入命令回车执行，exit 退出。")
        while True:
            try:
                cmd = input("remote> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not cmd:
                continue
            if cmd in ("exit", "quit"):
                break
            _, stdout, stderr = ssh.exec_command(cmd)
            out = stdout.read().decode("utf-8", "replace")
            err = stderr.read().decode("utf-8", "replace")
            stdout.channel.recv_exit_status()
            if out:
                print(out, end="")
            if err:
                print(err, end="", file=sys.stderr)
        return 0
    finally:
        ssh.close()


if __name__ == "__main__":
    sys.exit(main())

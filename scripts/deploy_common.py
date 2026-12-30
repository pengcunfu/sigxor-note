#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
部署脚本公共工具：读取仓库根目录 .env 并建立 SSH 连接。

.env 中与部署相关的变量（真实环境变量优先）：
  DEPLOY_HOST / DEPLOY_SSH_PORT / DEPLOY_USER / DEPLOY_SSH_KEY / DEPLOY_PASSWORD
凭据只保存在本机 .env（已 gitignore），不要提交到仓库。
"""

import os
import sys

try:
    import paramiko
except ImportError:
    sys.exit("缺少依赖 paramiko，请先安装：pip install paramiko")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE = os.path.join(REPO_ROOT, ".env")


def load_env(path=ENV_FILE):
    """把 .env 中的键值写入 os.environ（已有环境变量优先）。"""
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export "):].strip()
            key, sep, value = line.partition("=")
            if not sep:
                continue
            key, value = key.strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            os.environ.setdefault(key, value)


def cfg(key, default=""):
    return os.environ.get(key, default)


def ssh_settings():
    host = cfg("DEPLOY_HOST")
    port = int(cfg("DEPLOY_SSH_PORT") or cfg("DEPLOY_PORT") or "22")
    user = cfg("DEPLOY_USER", "root")
    key = cfg("DEPLOY_SSH_KEY")
    password = cfg("DEPLOY_PASSWORD")
    return host, port, user, key, password


def connect_ssh(timeout=20):
    """按 .env 中的 DEPLOY_* 连接服务器：优先 SSH 密钥，其次密码。"""
    host, port, user, key, password = ssh_settings()
    if not host:
        raise RuntimeError("缺少 DEPLOY_HOST，请检查仓库根目录 .env")
    kwargs = dict(hostname=host, port=port, username=user, timeout=timeout)
    used = None
    if key:
        key_path = os.path.expanduser(key)
        if not os.path.isfile(key_path):
            raise RuntimeError(f"SSH 私钥不存在：{key_path}（检查 .env 的 DEPLOY_SSH_KEY）")
        kwargs["key_filename"] = key_path
        kwargs["look_for_keys"] = False
        kwargs["allow_agent"] = False
        used = f"密钥 {key_path}"
    elif password:
        kwargs["password"] = password
        kwargs["look_for_keys"] = False
        kwargs["allow_agent"] = False
        used = "密码"
    else:
        raise RuntimeError("缺少 SSH 凭据：请在 .env 配置 DEPLOY_SSH_KEY（推荐）或 DEPLOY_PASSWORD")

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(**kwargs)
    except Exception as e:
        raise RuntimeError(f"SSH 连接失败（{user}@{host}:{port}，{used}）：{e}")
    return ssh

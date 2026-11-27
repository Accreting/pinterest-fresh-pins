"""
shared_infra.publisher
~~~~~~~~~~~~~~~~~~~~~~
GitHub 自动化展示仓库发布与同步模块。
读取根目录 .env 中的 GITHUB_USER 与 GITHUB_TOKEN，
为 P1~P5 极速冲刺提供一键发布公共展示仓库能力，彻底消除后续项目的 Git 权限配置损耗。
"""

import os
import subprocess
import sys
from pathlib import Path
from dotenv import load_dotenv

# 加载根目录 .env
ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

GITHUB_USER = os.getenv("GITHUB_USER", "Accreting")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")


def get_authenticated_remote_url(repo_name: str) -> str:
    """构造带有 Token 凭据的安全推流地址"""
    clean_repo = repo_name.replace(".git", "").strip("/")
    if "/" in clean_repo:
        user_and_repo = clean_repo
    else:
        user_and_repo = f"{GITHUB_USER}/{clean_repo}"
    
    if GITHUB_TOKEN:
        return f"https://{GITHUB_TOKEN}@github.com/{user_and_repo}.git"
    return f"https://github.com/{user_and_repo}.git"


def run_git_cmd(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    """在指定目录安全执行 git 命令"""
    return subprocess.run(
        ["git"] + args,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True
    )


def push_to_github(staging_dir: str | Path, repo_name: str, commit_msg: str = "feat: automated release update") -> str:
    """
    将本地暂存目录一键推送到指定的 GitHub 仓库 main 分支。
    返回公开的 GitHub 访问链接。
    """
    target = Path(staging_dir).resolve()
    if not target.exists():
        raise FileNotFoundError(f"目录不存在: {target}")

    remote_url = get_authenticated_remote_url(repo_name)
    public_url = f"https://github.com/{GITHUB_USER}/{repo_name.split('/')[-1].replace('.git', '')}"

    # 1. 检查是否已有 .git
    if not (target / ".git").exists():
        run_git_cmd(["init", "-b", "main"], target)
        run_git_cmd(["remote", "add", "origin", remote_url], target)
    else:
        # 更新已存在的 remote url
        run_git_cmd(["remote", "set-url", "origin", remote_url], target)

    # 2. 暂存与提交
    run_git_cmd(["add", "."], target)
    try:
        run_git_cmd(["commit", "-m", commit_msg], target)
    except subprocess.CalledProcessError:
        # 如果没有更改需要提交，继续尝试 push
        pass

    # 3. 强制推送或正常推送到 main
    try:
        run_git_cmd(["push", "-u", "origin", "main"], target)
    except subprocess.CalledProcessError:
        # 兼容已有远程 commit 情况
        run_git_cmd(["push", "-u", "origin", "main", "--force"], target)

    return public_url


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Micro-SaaS GitHub Showcase Publisher")
    parser.add_argument("--repo", required=True, help="GitHub repository name (e.g. design-dna-extractor)")
    parser.add_argument("--dir", required=True, help="Local directory path to publish")
    parser.add_argument("--msg", default="feat: initial release", help="Git commit message")
    args = parser.parse_args()

    url = push_to_github(args.dir, args.repo, args.msg)
    print(f"✅ 成功发布到 GitHub 仓库: {url}")

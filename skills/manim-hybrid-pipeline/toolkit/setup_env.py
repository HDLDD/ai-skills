# -*- coding: utf-8 -*-
"""确保 manim-hybrid 共享 venv 可用,输出 venv python 路径(幂等)。
查找顺序:环境变量 MANIM_HYBRID_VENV → ~/.manim-hybrid/venv →
A:/making video/manim-hybrid-spike/.venv;都没有则创建首个候选并安装依赖。"""
import os
import subprocess
import sys
from pathlib import Path

PKGS = ["manim", "edge-tts", "pillow"]


def venv_python(p):
    return p / "Scripts" / "python.exe"


def usable(p):
    exe = venv_python(p)
    if not exe.exists():
        return False
    r = subprocess.run([str(exe), "-c", "import manim, edge_tts, PIL"],
                       capture_output=True)
    return r.returncode == 0


def main():
    cands = []
    if os.environ.get("MANIM_HYBRID_VENV"):
        cands.append(Path(os.environ["MANIM_HYBRID_VENV"]))
    cands.append(Path.home() / ".manim-hybrid" / "venv")
    cands.append(Path("A:/making video/manim-hybrid-spike/.venv"))

    for p in cands:
        if usable(p):
            print(p)
            return
    target = cands[0]
    print(f"创建 venv:{target} ...", file=sys.stderr)
    subprocess.run([sys.executable, "-m", "venv", str(target)], check=True)
    subprocess.run([str(venv_python(target)), "-m", "pip", "install",
                    "--disable-pip-version-check", *PKGS], check=True)
    if not usable(target):
        sys.exit("venv 创建后仍不可用(检查网络/代理)")
    print(target)


if __name__ == "__main__":
    main()

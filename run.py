#!/usr/bin/env python3
"""
院感指标SPC告警系统 - 便捷入口脚本
"""

import sys
import os
from pathlib import Path

# 确保src目录在路径中
script_dir = Path(__file__).parent.absolute()
src_dir = script_dir / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

# 导入并执行CLI
from cli import main

if __name__ == '__main__':
    main()
"""
院感指标SPC告警系统 - API 入口
启动 FastAPI 服务
"""

import uvicorn
import sys
import os

# 添加src目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    print("启动院感指标SPC告警系统 API 服务...")
    print("API 文档: http://localhost:8000/docs")
    print("按 Ctrl+C 停止服务")
    uvicorn.run(
        "src.export_api:app",
        host="0.0.0.0",
        port=8000,
        reload=False
    )
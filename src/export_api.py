"""
院感指标SPC告警系统 - REST API 模块
提供数据上传、分析、告警查询和报告导出接口
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Query, Path as FastAPIPath
from fastapi.responses import JSONResponse, FileResponse
from typing import List, Optional
import tempfile
import os
import sys

# 添加src目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_loader import DataLoader
from spc_engine import SPCCalculator
from alert_engine import AlertEngine
from report_generator import ReportGenerator
from chart_generator import SPCChartGenerator
from indicator_processor import get_indicator_dept_pairs, process_indicators_parallel, merge_results

# 创建FastAPI应用
app = FastAPI(
    title="院感指标SPC告警系统 API",
    description="医院感染指标统计过程控制告警系统的REST API接口",
    version="1.0.0"
)

# 全局变量存储分析结果
_analysis_results = {
    "spc_results": {},
    "alerts": [],
    "data_file": None
}


@app.get("/")
async def root():
    """API根路径，返回服务信息"""
    return {
        "name": "院感指标SPC告警系统 API",
        "version": "1.0.0",
        "endpoints": {
            "upload": "/upload - 上传数据文件",
            "analyze": "/analyze - 触发分析",
            "alerts": "/alerts - 查询告警",
            "export": "/export/{format} - 导出报告"
        }
    }


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    上传CSV/Excel数据文件

    Args:
        file: 上传的数据文件（CSV/Excel）

    Returns:
        JSON: 文件上传结果和记录数
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名为空")

    ext = Path(file.filename).suffix.lower()
    if ext not in ['.csv', '.xlsx', '.xls']:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件类型: {ext}，仅支持 CSV/Excel"
        )

    # 保存上传文件到临时目录
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # 加载并验证数据
        loader = DataLoader()
        df = loader.load(tmp_path)

        # 保存文件路径供后续分析使用
        _analysis_results["data_file"] = tmp_path

        return {
            "status": "success",
            "message": f"文件 {file.filename} 上传成功",
            "records": len(df),
            "columns": list(df.columns),
            "indicators": df['indicator'].unique().tolist() if 'indicator' in df.columns else [],
            "depts": df['dept'].unique().tolist() if 'dept' in df.columns else []
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"数据加载失败: {str(e)}")
    finally:
        # 清理临时文件
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.post("/analyze")
async def analyze(
    data_file: Optional[str] = Query(None, description="数据文件路径（若未上传则使用上次）"),
    group_by: Optional[str] = Query(None, description="分组方式：dept/indicator/both")
):
    """
    触发SPC分析流程

    Args:
        data_file: 数据文件路径（可选）
        group_by: 分组字段（可选）

    Returns:
        JSON: 分析结果摘要
    """
    # 确定数据文件
    file_path = data_file or _analysis_results.get("data_file")

    if not file_path or not os.path.exists(file_path):
        raise HTTPException(
            status_code=400,
            detail="未找到数据文件，请先上传文件或提供有效路径"
        )

    try:
        # 加载数据
        loader = DataLoader()
        df = loader.load(file_path)

        # 并行处理
        indicator_pairs = get_indicator_dept_pairs(df, group_by or "both")
        results = process_indicators_parallel(
            data_file=file_path,
            indicators_data=indicator_pairs,
            max_workers=4
        )

        # 合并结果
        spc_results, all_alerts = merge_results(results)

        # 保存结果供后续查询
        _analysis_results["spc_results"] = spc_results
        _analysis_results["alerts"] = all_alerts

        # 按级别统计
        level_counts = {"critical": 0, "warning": 0, "info": 0}
        for alert in all_alerts:
            level = alert.level.value if hasattr(alert.level, 'value') else str(alert.level)
            if level in level_counts:
                level_counts[level] += 1

        return {
            "status": "success",
            "message": "分析完成",
            "total_alerts": len(all_alerts),
            "alert_summary": level_counts,
            "spc_groups": len(spc_results),
            "indicators_processed": list(set(a.indicator for a in all_alerts)),
            "depts_processed": list(set(a.dept for a in all_alerts))
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


@app.get("/alerts")
async def get_alerts(
    dept: Optional[str] = Query(None, description="按科室过滤"),
    indicator: Optional[str] = Query(None, description="按指标过滤"),
    level: Optional[str] = Query(None, description="按告警级别过滤"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """
    查询告警结果

    Args:
        dept: 科室过滤（可选）
        indicator: 指标过滤（可选）
        level: 告警级别过滤（可选）
        page: 页码（默认1）
        page_size: 每页数量（默认20）

    Returns:
        JSON: 分页告警列表
    """
    alerts = _analysis_results.get("alerts", [])

    if not alerts:
        return {
            "status": "success",
            "message": "暂无告警数据，请先执行分析",
            "total": 0,
            "page": page,
            "page_size": page_size,
            "data": []
        }

    # 过滤
    filtered = alerts
    if dept:
        filtered = [a for a in filtered if a.dept == dept]
    if indicator:
        filtered = [a for a in filtered if a.indicator == indicator]
    if level:
        filtered = [a for a in filtered if a.level.value == level]

    # 分页
    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size
    page_data = filtered[start:end]

    # 格式化
    data = []
    for alert in page_data:
        level_str = alert.level.value if hasattr(alert.level, 'value') else str(alert.level)
        data.append({
            "level": level_str,
            "indicator": alert.indicator,
            "dept": alert.dept,
            "date": alert.date,
            "value": alert.value,
            "description": alert.description,
            "suggestion": alert.suggestion,
            "alert_type": getattr(alert, 'alert_type', 'unknown')
        })

    return {
        "status": "success",
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
        "data": data
    }


@app.get("/export/{export_format}")
async def export_report(
    export_format: str = FastAPIPath(..., description="导出格式：text/csv/markdown/excel"),
    dept: Optional[str] = Query(None, description="按科室过滤")
):
    """
    导出告警报告

    Args:
        export_format: 导出格式（text/csv/markdown/excel）
        dept: 科室过滤（可选）

    Returns:
        FileResponse: 报告文件
    """
    alerts = _analysis_results.get("alerts", [])

    if not alerts:
        raise HTTPException(status_code=400, detail="暂无告警数据可导出")

    # 过滤
    if dept:
        alerts = [a for a in alerts if a.dept == dept]

    # 生成报告
    report_gen = ReportGenerator()

    # 创建临时目录
    temp_dir = tempfile.mkdtemp()
    timestamp = "20260520_000000"  # 默认时间戳

    try:
        if export_format == "text":
            output_path = os.path.join(temp_dir, f"alerts_{timestamp}.txt")
            content = report_gen.generate_text_report(alerts)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return FileResponse(
                path=output_path,
                filename=f"alerts_{timestamp}.txt",
                media_type="text/plain"
            )

        elif export_format == "csv":
            output_path = os.path.join(temp_dir, f"alerts_{timestamp}.csv")
            report_gen.generate_csv_report(alerts, output_path)
            return FileResponse(
                path=output_path,
                filename=f"alerts_{timestamp}.csv",
                media_type="text/csv"
            )

        elif export_format == "markdown":
            output_path = os.path.join(temp_dir, f"alerts_{timestamp}.md")
            report_gen.generate_markdown_report(alerts, output_path)
            return FileResponse(
                path=output_path,
                filename=f"alerts_{timestamp}.md",
                media_type="text/markdown"
            )

        elif export_format == "excel":
            output_path = os.path.join(temp_dir, f"alerts_{timestamp}.xlsx")
            report_gen.generate_excel_report(alerts, output_path)
            return FileResponse(
                path=output_path,
                filename=f"alerts_{timestamp}.xlsx",
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

        else:
            raise HTTPException(status_code=400, detail=f"不支持的格式: {export_format}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {"status": "healthy", "service": "infection-spc-alert-api"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
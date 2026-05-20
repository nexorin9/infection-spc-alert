"""
院感指标SPC告警系统 - 数据加载模块
支持从CSV/Excel读取院感指标数据
"""

import pandas as pd
from pathlib import Path
from typing import Optional, Dict, List


class CSVLoader:
    """CSV文件加载器"""

    def read_csv(self, path: str) -> pd.DataFrame:
        df = pd.read_csv(path)
        return self._normalize_columns(df)

    def _normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """标准化列名"""
        return df


class ExcelLoader:
    """Excel文件加载器"""

    def read_excel(self, path: str) -> pd.DataFrame:
        df = pd.read_excel(path)
        return self._normalize_columns(df)

    def read_excel_sheet(self, path: str, sheet_name: str) -> pd.DataFrame:
        df = pd.read_excel(path, sheet_name=sheet_name)
        return self._normalize_columns(df)

    def _normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """标准化列名"""
        return df


class DataLoaderFactory:
    """数据加载器工厂类"""

    _loaders = {
        '.csv': CSVLoader(),
        '.xlsx': ExcelLoader(),
        '.xls': ExcelLoader(),
    }

    @classmethod
    def get_loader(cls, file_path: str):
        ext = Path(file_path).suffix.lower()
        loader = cls._loaders.get(ext)
        if loader is None:
            raise ValueError(f"不支持的文件类型: {ext}")
        return loader

    @classmethod
    def load(cls, file_path: str, sheet_name: Optional[str] = None) -> pd.DataFrame:
        loader = cls.get_loader(file_path)
        if sheet_name and hasattr(loader, 'read_excel_sheet'):
            return loader.read_excel_sheet(file_path, sheet_name)
        if hasattr(loader, 'read_csv'):
            return loader.read_csv(file_path)
        elif hasattr(loader, 'read_excel'):
            return loader.read_excel(file_path)
        raise ValueError(f"加载器不支持读取文件: {file_path}")


class DataLoader:
    """数据加载器主类"""

    # 列名映射表
    COLUMN_MAPPINGS = {
        'date': ['日期', 'date', '日期', '时间', 'report_date', '记录日期'],
        'indicator': ['指标', 'indicator', '类型', '感染类型', 'indicator_name', '指标名称'],
        'rate': ['感染率', 'rate', '‰', 'ratio', '感染率‰', 'rate_per_mille'],
        'dept': ['科室', 'department', 'dept', '部门', '科室名称', 'dept_name'],
    }

    def __init__(self):
        self.df: Optional[pd.DataFrame] = None
        self.column_mapping: Dict[str, str] = {}
        self._last_loaded_file: Optional[str] = None

    def load(self, file_path: str, sheet_name: Optional[str] = None) -> pd.DataFrame:
        """加载数据文件"""
        self.df = DataLoaderFactory.load(file_path, sheet_name)
        self._last_loaded_file = file_path
        self._map_columns()
        self._validate()
        self._clean()
        self._rename_columns()
        return self.df

    def _normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """标准化列名"""
        return df

    def _map_columns(self) -> None:
        """映射列名"""
        if self.df is None:
            return

        self.column_mapping = {}
        df_columns = [c.strip() for c in self.df.columns]

        for target, aliases in self.COLUMN_MAPPINGS.items():
            for col in df_columns:
                if col in aliases:
                    self.column_mapping[col] = target
                    break

    def _rename_columns(self) -> None:
        """根据映射重命名列"""
        if self.df is None:
            return
        rename_dict = {actual: target for actual, target in self.column_mapping.items() if actual != target}
        if rename_dict:
            self.df = self.df.rename(columns=rename_dict)

    def _validate(self) -> None:
        """验证必要列是否存在"""
        if self.df is None:
            raise ValueError("数据未加载")

        required = ['date', 'indicator', 'rate', 'dept']
        missing = [col for col in required if col not in self.column_mapping.values()]

        if missing:
            raise ValueError(f"缺少必要列: {missing}")

    def _clean(self) -> None:
        """数据清洗"""
        if self.df is None:
            return

        # 去除空值行
        mapped_cols = list(self.column_mapping.keys())
        self.df = self.df.dropna(subset=mapped_cols)

        # 去除重复行
        self.df = self.df.drop_duplicates()

        # 确保rate列为数值类型
        rate_col = self._get_col_by_mapping('rate')
        if rate_col:
            self.df[rate_col] = pd.to_numeric(self.df[rate_col], errors='coerce')
            self.df = self.df.dropna(subset=[rate_col])

    def _get_col_by_mapping(self, target: str) -> Optional[str]:
        """根据映射目标获取实际列名"""
        for actual_col, mapped_target in self.column_mapping.items():
            if mapped_target == target:
                return actual_col
        return None

    def get_data(self) -> pd.DataFrame:
        """获取处理后的数据"""
        return self.df
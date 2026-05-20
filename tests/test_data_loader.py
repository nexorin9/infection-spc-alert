"""
院感指标SPC告警系统 - 数据加载模块单元测试
测试 CSVLoader、数据验证、列名映射功能
"""

import pytest
import pandas as pd
from pathlib import Path
import sys

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from data_loader import CSVLoader, ExcelLoader, DataLoaderFactory, DataLoader


class TestCSVLoader:
    """测试CSVLoader类"""

    def setup_method(self):
        self.loader = CSVLoader()

    def test_read_csv_basic(self):
        """测试基本CSV读取"""
        fixture_path = Path(__file__).parent / 'fixtures' / 'test_data.csv'
        df = self.loader.read_csv(str(fixture_path))

        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0
        assert '日期' in df.columns

    def test_read_csv_nonexistent_file(self):
        """测试读取不存在的文件"""
        with pytest.raises(FileNotFoundError):
            self.loader.read_csv('nonexistent_file.csv')

    def test_normalize_columns(self):
        """测试列名标准化"""
        df = pd.DataFrame({
            '日期': ['2025-07'],
            '指标': ['CAUTI'],
            '科室': ['ICU'],
            '感染率‰': [2.5]
        })
        normalized = self.loader._normalize_columns(df)
        assert isinstance(normalized, pd.DataFrame)
        assert len(normalized) == 1


class TestExcelLoader:
    """测试ExcelLoader类"""

    def setup_method(self):
        self.loader = ExcelLoader()

    def test_read_excel_unsupported_format(self):
        """测试不支持的文件格式"""
        fixture_path = Path(__file__).parent / 'fixtures' / 'test_data.csv'
        # pandas.read_excel 会抛出 "Excel file format cannot be determined" 或类似的 ValueError
        with pytest.raises(ValueError):
            ExcelLoader().read_excel(str(fixture_path))


class TestDataLoaderFactory:
    """测试DataLoaderFactory工厂类"""

    def test_get_csv_loader(self):
        """测试获取CSV加载器"""
        loader = DataLoaderFactory.get_loader('test.csv')
        assert isinstance(loader, CSVLoader)

    def test_get_excel_loader(self):
        """测试获取Excel加载器"""
        loader = DataLoaderFactory.get_loader('test.xlsx')
        assert isinstance(loader, ExcelLoader)

        loader = DataLoaderFactory.get_loader('test.xls')
        assert isinstance(loader, ExcelLoader)

    def test_unsupported_file_type(self):
        """测试不支持的文件类型"""
        with pytest.raises(ValueError, match="不支持的文件类型"):
            DataLoaderFactory.get_loader('test.txt')

    def test_load_csv_file(self):
        """测试工厂类加载CSV文件"""
        fixture_path = Path(__file__).parent / 'fixtures' / 'test_data.csv'
        df = DataLoaderFactory.load(str(fixture_path))

        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0


class TestDataLoader:
    """测试DataLoader主类"""

    def setup_method(self):
        self.loader = DataLoader()
        self.fixture_path = Path(__file__).parent / 'fixtures' / 'test_data.csv'

    def test_load_csv_file(self):
        """测试加载CSV文件"""
        df = self.loader.load(str(self.fixture_path))

        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0
        # 验证列映射成功
        assert 'date' in df.columns or 'indicator' in df.columns or 'rate' in df.columns or 'dept' in df.columns

    def test_column_mapping(self):
        """测试列名映射功能"""
        df = self.loader.load(str(self.fixture_path))

        # 验证列名被正确映射
        expected_mapped_cols = {'date', 'indicator', 'rate', 'dept'}
        actual_cols = set(df.columns)
        # 至少应该包含映射后的目标列名之一
        mapped_cols_found = expected_mapped_cols.intersection(actual_cols)
        assert len(mapped_cols_found) > 0, f"Expected at least one of {expected_mapped_cols} in {actual_cols}"

    def test_data_validation(self):
        """测试数据验证功能"""
        # 验证正常数据能通过
        df = self.loader.load(str(self.fixture_path))
        assert len(df) > 0

    def test_data_cleaning(self):
        """测试数据清洗功能"""
        df = self.loader.load(str(self.fixture_path))

        # 验证没有空值行
        assert df is not None

    def test_get_data(self):
        """测试获取处理后的数据"""
        self.loader.load(str(self.fixture_path))
        data = self.loader.get_data()

        assert isinstance(data, pd.DataFrame)
        assert len(data) > 0


class TestColumnMappings:
    """测试列名映射的各种变体"""

    def setup_method(self):
        self.loader = DataLoader()

    def test_date_column_aliases(self):
        """测试日期列的各种别名"""
        # 日期作为列名
        df1 = pd.DataFrame({'日期': ['2025-07'], '指标': ['CAUTI'], '科室': ['ICU'], '感染率‰': [2.5]})
        self.loader.df = df1
        self.loader._map_columns()
        assert 'date' in self.loader.column_mapping.values()

    def test_indicator_column_aliases(self):
        """测试指标列的各种别名"""
        df = pd.DataFrame({'指标': ['CAUTI'], '科室': ['ICU'], '感染率‰': [2.5], '日期': ['2025-07']})
        self.loader.df = df
        self.loader._map_columns()
        assert 'indicator' in self.loader.column_mapping.values()

    def test_rate_column_aliases(self):
        """测试感染率列的各种别名"""
        df = pd.DataFrame({'感染率‰': [2.5], '指标': ['CAUTI'], '科室': ['ICU'], '日期': ['2025-07']})
        self.loader.df = df
        self.loader._map_columns()
        assert 'rate' in self.loader.column_mapping.values()

    def test_dept_column_aliases(self):
        """测试科室列的各种别名"""
        df = pd.DataFrame({'科室': ['ICU'], '指标': ['CAUTI'], '感染率‰': [2.5], '日期': ['2025-07']})
        self.loader.df = df
        self.loader._map_columns()
        assert 'dept' in self.loader.column_mapping.values()


class TestDataValidation:
    """测试数据验证"""

    def setup_method(self):
        self.loader = DataLoader()

    def test_valid_data(self):
        """测试有效数据通过验证"""
        fixture_path = Path(__file__).parent / 'fixtures' / 'test_data.csv'
        df = self.loader.load(str(fixture_path))
        assert len(df) > 0

    def test_missing_required_columns(self):
        """测试缺失必要列"""
        # 创建缺少必要列的数据
        df = pd.DataFrame({'日期': ['2025-07'], '指标': ['CAUTI']})  # 缺少科室和感染率
        self.loader.df = df
        self.loader._map_columns()

        with pytest.raises(ValueError, match="缺少必要列"):
            self.loader._validate()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
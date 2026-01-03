"""
API-версия CSV Analysis Agent для интеграции с внешними сервисами
Julius.ai style - многоэтапный анализ с красивым выводом результатов
Поддерживает историю диалога и возвращает результаты в JSON с base64 изображениями
"""

import os
import io
import json
import traceback
import gc
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import contextlib
import base64
from datetime import datetime

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from openai import OpenAI


# Конфигурация доступных моделей
AVAILABLE_MODELS = {
    "claude-sonnet-4.5": {
        "id": "anthropic/claude-sonnet-4.5",
        "name": "Claude Sonnet 4.5",
        "provider": "Anthropic",
        "description": "Лучшая модель для сложного анализа данных и генерации кода",
        "context_length": 200000,
        "recommended": True
    },
    "gpt-4o": {
        "id": "openai/gpt-4o",
        "name": "GPT-4o",
        "provider": "OpenAI",
        "description": "Мощная модель от OpenAI с отличным пониманием данных",
        "context_length": 128000,
        "recommended": True
    },
    "deepseek-chat": {
        "id": "deepseek/deepseek-chat",
        "name": "DeepSeek Chat",
        "provider": "DeepSeek",
        "description": "Быстрая и эффективная модель для анализа данных",
        "context_length": 64000,
        "recommended": False
    },
    "qwen-2.5-72b": {
        "id": "qwen/qwen-2.5-72b-instruct",
        "name": "Qwen 2.5 72B",
        "provider": "Alibaba",
        "description": "Открытая модель с отличным качеством",
        "context_length": 32000,
        "recommended": False
    },
    "llama-3.3-70b": {
        "id": "meta-llama/llama-3.3-70b-instruct",
        "name": "Llama 3.3 70B",
        "provider": "Meta",
        "description": "Открытая модель от Meta с хорошими аналитическими способностями",
        "context_length": 128000,
        "recommended": False
    }
}

# Модель по умолчанию
DEFAULT_MODEL = "claude-sonnet-4.5"


class CSVAnalysisAgentAPI:
    """
    API-версия агента для анализа CSV файлов (Julius.ai style)
    Поддерживает историю диалога и возвращает результаты в формате API
    """

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL):
        """
        Инициализация агента

        Args:
            api_key: API ключ для OpenRouter
            model: Короткое имя модели (например, "claude-sonnet-4.5", "gpt-4o")
                   По умолчанию используется Claude Sonnet 4.5
        """
        self.api_key = api_key

        # Инициализация клиента OpenRouter
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key
        )

        # Проверка и установка модели
        if model not in AVAILABLE_MODELS:
            raise ValueError(
                f"Модель '{model}' не поддерживается. "
                f"Доступные модели: {', '.join(AVAILABLE_MODELS.keys())}"
            )

        self.model_key = model  # Короткое имя (ключ)
        self.model = AVAILABLE_MODELS[model]["id"]  # Полный ID для API
        self.model_info = AVAILABLE_MODELS[model]  # Полная информация о модели

        self.current_df = None
        self.original_df = None  # Храним оригинал
        self.dataframes = {}  # Хранилище для множественных DataFrame: {filename: df}
        self.max_retries = 3

        # Метаданные о данных
        self.data_metadata = {
            "has_unnamed_columns": False,
            "first_row_is_header": False,
            "columns_cleaned": False,
            "rows_removed": 0,
            "cols_removed": 0
        }

        # Настройки для графиков
        sns.set_style("whitegrid")
        plt.rcParams['figure.figsize'] = (10, 6)
        plt.rcParams['figure.dpi'] = 100

    def _detect_encoding(self, file_bytes: bytes) -> str:
        """Determines the encoding of a file."""
        encodings = ['utf-8', 'latin1', 'cp1251', 'cp1252', 'utf-16', 'ISO-8859-1']
        for enc in encodings:
            try:
                file_bytes.decode(enc)
                return enc
            except UnicodeDecodeError:
                continue
        return 'utf-8'  # Fallback

    def _detect_header_row(self, df_raw: pd.DataFrame, max_scan: int = 10) -> Optional[int]:
        """
        Scans the first `max_scan` rows to find the most likely header row.
        Strategy: Look for the row with the most string-like unique values that are not empty.
        """
        best_row_idx = -1
        max_score = -1
        
        # Limit scan to dataframe size
        scan_limit = min(len(df_raw), max_scan)
        
        for i in range(scan_limit):
            row = df_raw.iloc[i]
            
            # Score criteria:
            # 1. Number of string values (headers properly strings)
            # 2. Number of unique values (headers usually unique)
            # 3. Not just numbers (timestamps/IDs often look like numbers but aren't headers)
            
            str_count = sum(1 for val in row if isinstance(val, str))
            unique_count = len(row.unique())
            non_empty_count = row.count() # non-NaN cells
            
            # Simple heuristic score
            if non_empty_count == 0:
                continue
                
            score = (str_count * 1.5) + unique_count
            
            # Check row below (if exists) for data type contrast
            if i + 1 < len(df_raw):
                row_below = df_raw.iloc[i+1]
                # If row below is numeric and current is string => strong signal
                numeric_below = sum(1 for val in row_below if pd.notna(val) and isinstance(val, (int, float, np.number)))
                if numeric_below > len(row_below) * 0.5 and str_count > len(row) * 0.5:
                    score += 5 # Boost score
            
            if score > max_score:
                max_score = score
                best_row_idx = i
                
        # If best row is 0, check if it's really a header or just data
        if best_row_idx == 0:
             # If columns are already "Unnamed", then 0 might be header.
             # If columns look like proper names, maybe no header adjustment needed (already loaded correct)
             # But pd.read_csv without header= header already put first row as col names.
             # So we are looking for getting headers from *body* if read_csv failed to pick it.
             pass

        return best_row_idx

    def smart_load_csv(self, file_bytes: bytes, filename: str = "data.csv") -> Dict[str, Any]:
        """
        Smart load CSV with robust encoding, separator, and header detection.
        """
        load_info = {
            "filename": filename,
            "steps": [],
            "warnings": [],
            "original_shape": None,
            "final_shape": None,
            "success": True,
            "preview_data": None
        }

        try:
            # 1. Detect Encoding
            encoding = self._detect_encoding(file_bytes)
            load_info["steps"].append(f"🔤 Detected encoding: {encoding}")

            # 2. Load "raw" to inspect structure
            try:
                # Use python engine for more robust separator sniffing
                df_raw = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding, sep=None, engine='python', header=None)
            except Exception:
                 # Fallback to default separator
                df_raw = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding, sep=',', header=None)

            load_info["original_shape"] = df_raw.shape
            load_info["steps"].append(f"📥 Raw load: {df_raw.shape[0]} rows × {df_raw.shape[1]} columns")

            # 3. Detect Header Row
            header_row_idx = self._detect_header_row(df_raw)
            
            if header_row_idx is not None and header_row_idx >= 0:
                # Set header
                new_header = df_raw.iloc[header_row_idx]
                
                # Handle duplicate columns
                new_header_list = []
                counts = {}
                for col in new_header:
                    col_str = str(col).strip()
                    if col_str in counts:
                        counts[col_str] += 1
                        new_header_list.append(f"{col_str}_{counts[col_str]}")
                    else:
                        counts[col_str] = 1
                        new_header_list.append(col_str)
                
                df_raw.columns = new_header_list
                # Slice data starting after header
                df_raw = df_raw.iloc[header_row_idx+1:].reset_index(drop=True)
                
                if header_row_idx > 0:
                   load_info["steps"].append(f"🎯 Header found at row {header_row_idx+1}, skipped preceding garbage.")
                   self.data_metadata["first_row_is_header"] = True

            # 4. Clean empty rows/cols
            df_raw.dropna(how='all', inplace=True)
            df_raw.dropna(axis=1, how='all', inplace=True)
            
            # 5. Type Inference (Soft)
            # Try to convert object columns to numbers if possible
            for col in df_raw.columns:
                if df_raw[col].dtype == 'object':
                    try:
                         # Try numeric conversion
                        df_raw[col] = pd.to_numeric(df_raw[col])
                    except (ValueError, TypeError):
                        pass

            self.current_df = df_raw.reset_index(drop=True)
            
             # Save to dict
            clean_name = Path(filename).stem
            self.dataframes[clean_name] = self.current_df
            
            load_info["final_shape"] = self.current_df.shape
            load_info["steps"].append(f"✅ Final data: {self.current_df.shape[0]} rows × {self.current_df.shape[1]} columns")
            
            # Add preview data (head 7)
            # Convert to dict for JSON serialization, handle NaN and Dates
            preview = self.current_df.head(7).copy()
            # Convert all to string for safe display to avoid JSON issues with NaN/Infinity
            load_info["preview_data"] = preview.astype(object).where(pd.notnull(preview), None).to_dict(orient='records')
            load_info["columns"] = list(self.current_df.columns)

            return load_info

        except Exception as e:
            load_info["success"] = False
            load_info["error"] = str(e)
            # Log trace
            print(f"Error loading CSV: {e}")
            raise Exception(f"Error loading CSV '{filename}': {str(e)}")

    def load_csv_from_bytes(self, file_bytes: bytes, filename: str = "data.csv") -> pd.DataFrame:
        """
        Загрузить CSV из байтов (с умной очисткой)

        Args:
            file_bytes: Байты CSV файла
            filename: Имя файла

        Returns:
            DataFrame с данными
        """
        self.smart_load_csv(file_bytes, filename)
        return self.current_df

    def load_multiple_csv(self, files_data: List[Tuple[bytes, str]]) -> Dict[str, pd.DataFrame]:
        """
        Загрузить несколько CSV файлов одновременно

        Args:
            files_data: Список кортежей (file_bytes, filename)

        Returns:
            Словарь {filename: DataFrame}
        """
        loaded = {}
        for file_bytes, filename in files_data:
            self.smart_load_csv(file_bytes, filename)
            clean_name = Path(filename).stem
            loaded[clean_name] = self.dataframes[clean_name]

        # Первый файл - основной
        if files_data:
            self.current_df = loaded[Path(files_data[0][1]).stem]

        return loaded

    def load_csv_from_file(self, file_path: str) -> pd.DataFrame:
        """
        Загрузить CSV из пути

        Args:
            file_path: Путь к файлу

        Returns:
            DataFrame
        """
        with open(file_path, 'rb') as f:
            file_bytes = f.read()
        return self.load_csv_from_bytes(file_bytes, os.path.basename(file_path))

    def analyze_csv_schema(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Анализ схемы CSV файла

        Args:
            df: DataFrame для анализа

        Returns:
            Словарь с информацией о схеме
        """
        schema = {
            "columns": list(df.columns),
            "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
            "shape": {"rows": int(df.shape[0]), "columns": int(df.shape[1])},
            "missing_values": {col: int(count) for col, count in df.isnull().sum().items()},
            "sample_data": df.head(5).to_dict(orient='records'),
            "summary_stats": {},
            "metadata": self.data_metadata
        }

        # Статистика для числовых колонок
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 0:
            stats_df = df[numeric_cols].describe()
            schema["summary_stats"] = {
                col: {stat: float(val) for stat, val in stats_df[col].items()}
                for col in numeric_cols
            }

        return schema

    def execute_python_code(self, code: str, df: pd.DataFrame) -> Tuple[bool, Any, str, List[str]]:
        """
        Безопасное выполнение Python кода с возвращением изображений в base64

        Args:
            code: Python код для выполнения
            df: DataFrame для работы (основной)

        Returns:
            Кортеж (успех, результат, вывод/ошибка, список base64 изображений)
        """
        local_vars = {
            'df': df.copy(),
            'pd': pd,
            'np': np,
            'plt': plt,
            'sns': sns,
            'result': None
        }

        # Добавляем все загруженные DataFrame'ы
        for name, dataframe in self.dataframes.items():
            local_vars[name] = dataframe.copy()

        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()
        plot_base64_list = []

        try:
            with contextlib.redirect_stdout(stdout_capture), \
                 contextlib.redirect_stderr(stderr_capture):

                # Выполняем код
                exec(code, local_vars)

                # Получаем результат
                result = local_vars.get('result', None)
                output = stdout_capture.getvalue()

                # Конвертируем результат в JSON-serializable формат
                if isinstance(result, (np.integer, np.floating)):
                    result = float(result)
                elif isinstance(result, np.ndarray):
                    result = result.tolist()
                elif isinstance(result, pd.DataFrame) or isinstance(result, pd.Series):
                    # Если AI вернул DataFrame вместо Markdown - конвертируем в строку
                    result = str(result)

                # Сохраняем графики в base64
                if plt.get_fignums():
                    for fig_num in plt.get_fignums():
                        fig = plt.figure(fig_num)

                        # Сохраняем в буфер
                        buffer = io.BytesIO()
                        fig.savefig(buffer, format='png', bbox_inches='tight', dpi=150)
                        buffer.seek(0)

                        # Конвертируем в base64
                        img_base64 = base64.b64encode(buffer.read()).decode('utf-8')
                        plot_base64_list.append(f"data:image/png;base64,{img_base64}")

                        buffer.close()

                    plt.close('all')

                return True, result, output, plot_base64_list

        except Exception as e:
            error_msg = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
            return False, None, error_msg, []
        finally:
            # Полная очистка matplotlib
            plt.close('all')
            plt.clf()
            # Очищаем локальные переменные
            local_vars.clear()

    def _inspect_columns(self, column_names: List[str]) -> Dict[str, Any]:
        """
        Deep inspection of specific columns to help LLM understand data format.
        Checks for:
        - Date formats
        - Numeric values stored as strings (e.g. "1,000.00")
        - Unique values for categories
        """
        inspection = {}
        df = self.current_df
        
        for col in column_names:
            if col not in df.columns:
                continue
                
            col_data = df[col]
            info = {
                "dtype": str(col_data.dtype),
                "unique_count": len(col_data.unique()),
                "missing_count": int(col_data.isna().sum()),
                "sample_values": col_data.dropna().head(5).tolist()
            }
            
            # Check for numeric-as-string
            if col_data.dtype == 'object':
                # Try to find if it looks like a number with separators
                sample_str = [str(x) for x in col_data.dropna().head(10)]
                is_numeric_str = any(any(c.isdigit() for c in s) for s in sample_str)
                if is_numeric_str:
                    info["looks_like_numeric"] = True
                    # Check for common separators
                    if any(',' in s for s in sample_str):
                        info["has_comma"] = True
                    if any('$' in s or '€' in s or '₽' in s for s in sample_str):
                        info["has_currency_symbol"] = True
            
            # Check for date-like
            if col_data.dtype == 'object':
                 # Simple date check on first non-null
                 first_val = col_data.dropna().iloc[0] if not col_data.dropna().empty else ""
                 try:
                     pd.to_datetime(first_val)
                     info["looks_like_date"] = True
                 except:
                     pass

            # Min/Max for numbers
            if pd.api.types.is_numeric_dtype(col_data):
                info["min"] = float(col_data.min())
                info["max"] = float(col_data.max())
            
            inspection[col] = info
            
        return inspection

    def generate_code_with_retry(self, user_query: str, schema: Dict,
                                 chat_history: List[Dict] = None,
                                 previous_error: Optional[str] = None,
                                 inspection_data: Dict[str, Any] = None) -> str:
        """
        AI Code Generation with multi-step logic and deep data inspection.

        Args:
            user_query: User's question
            schema: CSV Schema
            chat_history: Chat history
            previous_error: Previous error if any
            inspection_data: Detailed stats about relevant columns (pre-calculated)

        Returns:
            Python code
        """
        system_prompt = """Ты эксперт-аналитик данных, работающий как Julius.ai.

🎯 ТВОЯ ЗАДАЧА: Писать код который работает ПОЭТАПНО и ЛОГИРУЕТ каждый шаг.

📋 ОБЯЗАТЕЛЬНАЯ СТРУКТУРА КОДА:

```python
# === ШАГ 1: ПОНИМАНИЕ ДАННЫХ ===
print("🔍 ШАГ 1: Изучаю структуру данных...")
print(f"Размер данных: {len(df)} строк, {len(df.columns)} колонок")
print(f"Колонки: {list(df.columns)}")

# === ШАГ 2: ПРОВЕРКА И ОЧИСТКА ===
print("\\n🧹 ШАГ 2: Проверяю качество данных...")

# Ищем нужные колонки (гибкий поиск)
def find_column(df, keywords):
    for col in df.columns:
        col_lower = str(col).lower()
        if any(keyword.lower() in col_lower for keyword in keywords):
            return col
    return None

year_col = find_column(df, ['year', 'год', 'date'])
amount_col = find_column(df, ['amount', 'сумма', 'total', 'value'])

if not year_col or not amount_col:
    result = f"❌ Ошибка: не найдены нужные колонки. Доступные: {list(df.columns)}"
else:
    print(f"✅ Найдены колонки: {year_col}, {amount_col}")

    # Преобразуем типы данных
    df[year_col] = pd.to_numeric(df[year_col], errors='coerce')
    df[amount_col] = pd.to_numeric(df[amount_col], errors='coerce')

    # Удаляем строки с пустыми значениями
    df_clean = df.dropna(subset=[year_col, amount_col])
    print(f"✅ Данные очищены: {len(df_clean)} валидных строк")

    # === ШАГ 3: АНАЛИЗ ===
    print("\\n📊 ШАГ 3: Выполняю анализ...")

    # Группировка и агрегация
    result_df = df_clean.groupby(year_col)[amount_col].sum().reset_index()
    result_df = result_df.sort_values(year_col)

    print(f"✅ Агрегировано: {len(result_df)} групп")

    # === ШАГ 4: ВИЗУАЛИЗАЦИЯ ===
    print("\\n📈 ШАГ 4: Создаю визуализацию...")

    plt.figure(figsize=(12, 6))
    plt.plot(result_df[year_col], result_df[amount_col],
             marker='o', linewidth=2, markersize=8)
    plt.title('Динамика показателей', fontsize=16, fontweight='bold')
    plt.xlabel(year_col, fontsize=12)
    plt.ylabel(amount_col, fontsize=12)
    plt.grid(True, alpha=0.3)

    # Форматируем ось Y с запятыми
    ax = plt.gca()
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x:,.0f}'))

    plt.tight_layout()
    print("✅ График создан")

    # === ШАГ 5: ФОРМАТИРОВАННЫЙ РЕЗУЛЬТАТ ===
    print("\\n✅ ШАГ 5: Формирую финальный отчет...")

    # Создаем MARKDOWN таблицу (НЕ код-блок!)
    display_df = result_df.copy()

    # Форматируем числа
    display_df[amount_col] = display_df[amount_col].apply(lambda x: f"{x:,.0f}")

    # Генерируем Markdown таблицу ВРУЧНУЮ
    markdown_table = f"| {year_col} | {amount_col} |\\n"
    markdown_table += "|" + "-" * (len(str(year_col)) + 2) + "|" + "-" * (len(str(amount_col)) + 2) + "|\\n"

    for _, row in display_df.iterrows():
        markdown_table += f"| {int(row[year_col])} | {row[amount_col]} |\\n"

    # Статистика
    total_sum = result_df[amount_col].sum()
    avg_value = result_df[amount_col].mean()

    result = f\"\"\"
## 📊 Результаты анализа

### 📈 Данные по годам

{markdown_table}

### 📌 Статистика

| Показатель | Значение |
|------------|----------|
| Всего записей | {len(df_clean)} |
| Общая сумма | {total_sum:,.0f} |
| Среднее значение | {avg_value:,.0f} |

✅ Анализ выполнен успешно
\"\"\"

    print("✅ Анализ завершен успешно!")
```

🎯 КЛЮЧЕВЫЕ ПРАВИЛА:

1. **ЛОГИРУЙ КАЖДЫЙ ШАГ** через print():
   - Что делаешь сейчас
   - Сколько данных обработано
   - Какие промежуточные результаты

2. **ИЩИ КОЛОНКИ ГИБКО**:
   - Используй функцию find_column()
   - Ищи по ключевым словам
   - Проверяй существование

3. **ПРОВЕРЯЙ ВСЁ**:
   - Существование колонок
   - Типы данных
   - Пустые значения

4. **ФОРМАТИРУЙ ЧИСЛА**:
   - В таблицах: `{value:,.0f}` или `{value:,.2f}`
   - На графиках: `plt.FuncFormatter(lambda x, p: f'{x:,.0f}')`

5. **СОЗДАВАЙ MARKDOWN ТАБЛИЦЫ** (НЕ код-блоки!):
   - Используй формат: `| Колонка | Значение |`
   - Разделитель: `|---------|----------|`
   - Генерируй таблицу циклом или через петлю
   - НЕ используй ``` вокруг таблиц!
   - Форматируй числа ПЕРЕД выводом

6. **result В MARKDOWN**:
   - Заголовки ##, ###
   - Таблицы НАПРЯМУЮ в Markdown (| col | val |)
   - Эмодзи для наглядности
   - **НЕ ПЕЧАТАЙ result через print!**
   - **НЕ ИСПОЛЬЗУЙ ``` вокруг таблиц данных!**

7. **ОБРАБОТКА ОШИБОК**:
   - Если колонки не найдены - сообщи об этом в result
   - Покажи какие колонки доступны
   - Дай рекомендацию пользователю

Доступные DataFrame'ы: 'df' (основной){available_dataframes}

Помни: ты должен работать КАК НАСТОЯЩИЙ АНАЛИТИК - пошагово, с объяснениями, с проверками!
"""

        # Добавляем информацию о дополнительных файлах в промпт
        available_dataframes_text = ""
        if len(self.dataframes) > 1:
            other_files = [name for name in self.dataframes.keys()]
            if other_files:
                names_quoted = [f"'{name}'" for name in other_files]
                available_dataframes_text = f", {', '.join(names_quoted)}"

        system_prompt = system_prompt.replace("{available_dataframes}", available_dataframes_text)

        # Формируем детальное описание данных
        column_details = []
        for col in schema['columns']:
            dtype = schema['dtypes'][col]
            missing = schema['missing_values'].get(col, 0)

            # Примеры значений
            examples = []
            if len(schema['sample_data']) > 0:
                for row in schema['sample_data'][:3]:
                    val = row.get(col)
                    if pd.notna(val):
                        examples.append(str(val))

            examples_str = ", ".join(examples[:3]) if examples else "нет данных"

            col_info = f"  • '{col}' ({dtype})"
            if missing > 0:
                col_info += f" [⚠️ пустых: {missing}]"
            col_info += f"\n    Примеры: {examples_str}"
            column_details.append(col_info)

        # Add deep inspection data if available
        inspection_text = ""
        if inspection_data:
            inspection_text = "\n🔍 ДЕТАЛЬНЫЙ АНАЛИЗ КОЛОНОК (ВАЖНО ДЛЯ КОДА):\n"
            for col, info in inspection_data.items():
                inspection_text += f"- Колонки '{col}':\n"
                inspection_text += f"  • Тип: {info['dtype']}\n"
                inspection_text += f"  • Уникальных: {info['unique_count']}\n"
                inspection_text += f"  • Пустых: {info['missing_count']}\n"
                if info.get('looks_like_numeric'):
                    inspection_text += f"  • ⚠️ ЭТО ЧИСЛО В ВИДЕ СТРОКИ! (нужен .replace(',', '').astype(float))\n"
                if info.get('looks_like_date'):
                    inspection_text += f"  • 📅 ЭТО ДАТА! (нужен pd.to_datetime)\n"
                inspection_text += f"  • Примеры: {info['sample_values']}\n"
        
        user_message = f"""
📊 ДАННЫЕ CSV ФАЙЛА:

РАЗМЕР: {schema['shape']['rows']} строк × {schema['shape']['columns']} колонок

КОЛОНКИ:
{chr(10).join(column_details)}

{inspection_text}
ПРИМЕРЫ ПЕРВЫХ СТРОК:
{json.dumps(schema['sample_data'][:3], indent=2, ensure_ascii=False)}

🎯 ЗАПРОС ПОЛЬЗОВАТЕЛЯ: {user_query}

⚡ ВАЖНО:
- Логируй каждый шаг через print()
- Ищи колонки гибко (по ключевым словам)
- Проверяй существование колонок
- Форматируй ВСЕ числа
- Создавай красивые таблицы
"""

        if self.data_metadata.get("first_row_is_header"):
            user_message += "\n\n✅ ПРИМЕЧАНИЕ: Первая строка CSV была автоматически преобразована в заголовки."

        # Добавляем историю если есть
        if chat_history and len(chat_history) > 0:
            history_text = "\n\nИстория предыдущих запросов:\n"
            for i, item in enumerate(chat_history[-5:], 1):
                history_text += f"\n{i}. Запрос: {item.get('query', '')}\n"
                if item.get('success'):
                    history_text += f"   Результат: {item.get('text_output', '')[:200]}\n"
            user_message += history_text

        if previous_error:
            user_message += f"""

ПРЕДЫДУЩАЯ ПОПЫТКА ЗАВЕРШИЛАСЬ ОШИБКОЙ:
{previous_error}

Исправь код, учитывая эту ошибку.
"""

        # Формируем сообщения для API
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]

        # Отправляем запрос к Claude/GPT
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.2,
                max_tokens=4000
            )

            code = response.choices[0].message.content.strip()

            # Убираем markdown разметку если есть
            if code.startswith("```python"):
                code = code[9:]
            if code.startswith("```"):
                code = code[3:]
            if code.endswith("```"):
                code = code[:-3]

            return code.strip()

        except Exception as e:
            error_msg = str(e)

            # Улучшенная диагностика ошибок аутентификации
            if "401" in error_msg or "Unauthorized" in error_msg or "User not found" in error_msg:
                raise Exception(
                    f"Ошибка аутентификации OpenRouter (401): API ключ неверный или истек. "
                    f"Проверьте OPENROUTER_API_KEY в .env файле. "
                    f"Получите новый ключ на https://openrouter.ai/keys. "
                    f"Детали: {error_msg}"
                )
            elif "403" in error_msg:
                raise Exception(
                    f"Доступ запрещен (403): У API ключа нет доступа к модели {self.model} "
                    f"или недостаточно кредитов. Детали: {error_msg}"
                )
            elif "429" in error_msg:
                raise Exception(
                    f"Превышен лимит запросов (429): Слишком много запросов к API. "
                    f"Подождите немного и попробуйте снова. Детали: {error_msg}"
                )
            else:
                raise Exception(f"Ошибка при генерации кода: {error_msg}")

    def _identify_relevant_columns(self, query: str, schema: Dict) -> List[str]:
        """
        Step 1: Ask LLM which columns are relevant for the query.
        """
        cols = schema['columns']
        # Short system prompt for fast identifying
        prompt = f"""
        Given the user query: "{query}"
        And these CSV columns: {json.dumps(cols, ensure_ascii=False)}
        
        Return a JSON list of ONLY the column names that are relevant and needed to answer the query.
        Return ONLY valid JSON ["col1", "col2"]. Do not wrap in markdown.
        """
        
        try:
             response = self.client.chat.completions.create(
                model=self.model, # Use same model or a faster one if available
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=200
            )
             content = response.choices[0].message.content.strip()
             # Cleanup
             if content.startswith("```json"): content = content[7:]
             if content.startswith("```"): content = content[3:]
             if content.endswith("```"): content = content[:-3]
             
             relevant_cols = json.loads(content.strip())
             if isinstance(relevant_cols, list):
                 return [c for c in relevant_cols if c in cols]
             return []
        except Exception as e:
            print(f"Warning: Failed to identify columns: {e}")
            return []

    def analyze(self, user_query: str, chat_history: List[Dict] = None) -> Dict[str, Any]:
        """
        Main Analysis Pipeline:
        1. Parse & Schema
        2. Plan (Identify Cols)
        3. Inspect Cols (Python)
        4. Generate Code (LLM)
        5. Execute
        """
        if self.current_df is None:
            return {
                "success": False,
                "error": "CSV файл не загружен",
                "timestamp": datetime.utcnow().isoformat()
            }

        # 1. Get Schema
        schema = self.analyze_csv_schema(self.current_df)

        result = {
            "success": False,
            "query": user_query,
            "code_attempts": [],
            "final_code": None,
            "result_data": None,
            "text_output": None,
            "plots": [],
            "error": None,
            "attempts_count": 0,
            "timestamp": datetime.utcnow().isoformat(),
            "load_info": self.data_metadata,
            # Pass preview data from load if available, or generate now
            "preview_data": schema['sample_data'], 
            "columns_info": schema['columns']
        }

        # 2. Planning Phase: Identify Relevant Columns
        relevant_cols = self._identify_relevant_columns(user_query, schema)
        
        # 3. Inspection Phase: Deep dive into those columns
        inspection_data = {}
        if relevant_cols:
            inspection_data = self._inspect_columns(relevant_cols)
        
        # Add inspection info to result metadata for debugging/UI
        result["inspection_info"] = inspection_data

        # 4. Generation & Execution Phase
        previous_error = None

        for attempt in range(self.max_retries):
            result["attempts_count"] = attempt + 1

            # Generate code with inspection context
            try:
                code = self.generate_code_with_retry(
                    user_query,
                    schema,
                    chat_history,
                    previous_error,
                    inspection_data # Pass the deep inspection data
                )

                result["code_attempts"].append({
                    "attempt": attempt + 1,
                    "code": code,
                    "success": False
                })

            except Exception as e:
                result["error"] = f"Ошибка генерации кода: {str(e)}"
                break

            # Execute code
            success, exec_result, output, plot_base64_list = self.execute_python_code(
                code, self.current_df
            )

            if success:
                result["success"] = True
                result["final_code"] = code
                result["result_data"] = exec_result
                result["text_output"] = output
                result["plots"] = plot_base64_list
                result["code_attempts"][-1]["success"] = True
                break
            else:
                previous_error = output
                result["code_attempts"][-1]["error"] = output

                if attempt == self.max_retries - 1:
                    result["error"] = f"Не удалось выполнить код после {self.max_retries} попыток"
                    result["error_details"] = output

        return result

    def get_schema_info(self) -> Dict[str, Any]:
        """
        Получить информацию о текущем CSV файле

        Returns:
            Информация о схеме данных
        """
        if self.current_df is None:
            return {
                "success": False,
                "error": "CSV файл не загружен"
            }

        schema = self.analyze_csv_schema(self.current_df)
        return {
            "success": True,
            "schema": schema,
            "timestamp": datetime.utcnow().isoformat()
        }

    def cleanup(self):
        """
        Очистка памяти после использования агента
        Вызывайте этот метод после завершения работы с агентом
        """
        # Удаляем все DataFrame'ы
        if self.current_df is not None:
            del self.current_df
            self.current_df = None

        if self.original_df is not None:
            del self.original_df
            self.original_df = None

        if self.dataframes:
            self.dataframes.clear()

        # Закрываем все matplotlib фигуры
        plt.close('all')

        # Форсируем сборку мусора
        gc.collect()

# Полная инструкция по интеграции CSV Analysis Agent API с фронтенд-сайтом

## 📋 Содержание
1. [Обзор системы](#обзор-системы)
2. [API Endpoints](#api-endpoints)
3. [Интеграция: шаг за шагом](#интеграция-шаг-за-шагом)
4. [Примеры кода](#примеры-кода)
5. [Отображение результатов](#отображение-результатов)
6. [Обработка ошибок](#обработка-ошибок)
7. [Чеклист для AI-агента](#чеклист-для-ai-агента)

---

## 🎯 Обзор системы

### Что делает этот сервер?
Сервер предоставляет **AI-powered анализ CSV файлов** в стиле Julius.ai:
- Пользователь загружает CSV файл
- Задает вопрос на естественном языке (например: "Построй график продаж по месяцам")
- AI анализирует данные, генерирует Python код, выполняет его
- Возвращает результаты: текст (Markdown), графики (PNG в base64), код

### Архитектура взаимодействия
```
[Фронтенд сайт] → HTTP POST multipart/form-data → [CSV Agent API]
                                                           ↓
                                                    [Claude Sonnet 4.5]
                                                           ↓
[Фронтенд сайт] ← JSON (result_data, plots, logs) ← [CSV Agent API]
```

### Технический стек сервера
- **Framework**: FastAPI (Python)
- **AI Model**: Claude Sonnet 4.5 / GPT-4o через OpenRouter
- **Data Processing**: pandas, numpy
- **Visualization**: matplotlib, seaborn
- **Format**: JSON API с CORS enabled

---

## 🔌 API Endpoints

### 1. Health Check
**URL**: `GET /health`
**Назначение**: Проверка работоспособности сервера

**Пример ответа**:
```json
{
  "status": "healthy",
  "timestamp": "2024-01-04T12:00:00.000000"
}
```

### 2. Получить список доступных AI моделей
**URL**: `GET /api/models`
**Назначение**: Получить список всех доступных моделей для анализа

**Пример ответа**:
```json
{
  "success": true,
  "models": [
    {
      "key": "claude-sonnet-4.5",
      "name": "Claude Sonnet 4.5",
      "provider": "Anthropic",
      "description": "Лучшая модель для сложного анализа данных",
      "context_length": 200000,
      "recommended": true,
      "is_default": true
    },
    {
      "key": "gpt-4o",
      "name": "GPT-4o",
      "provider": "OpenAI",
      "description": "Мощная модель от OpenAI",
      "context_length": 128000,
      "recommended": true,
      "is_default": false
    }
  ],
  "default_model": "claude-sonnet-4.5",
  "timestamp": "2024-01-04T12:00:00.000000"
}
```

### 3. Получить схему CSV файла
**URL**: `POST /api/schema`
**Назначение**: Получить информацию о структуре CSV (колонки, типы данных, статистику)

**Параметры**:
- `file` (File) - CSV файл

**Пример ответа**:
```json
{
  "success": true,
  "schema": {
    "columns": ["date", "product", "price", "quantity"],
    "dtypes": {
      "date": "object",
      "product": "object",
      "price": "float64",
      "quantity": "int64"
    },
    "shape": {"rows": 100, "columns": 4},
    "missing_values": {"date": 0, "product": 2, "price": 1, "quantity": 0},
    "sample_data": [
      {"date": "2024-01-01", "product": "Laptop", "price": 999.99, "quantity": 2}
    ]
  },
  "filename": "data.csv",
  "timestamp": "2024-01-04T12:00:00.000000"
}
```

### 4. ⭐ ГЛАВНЫЙ ENDPOINT: Анализ CSV
**URL**: `POST /api/analyze`
**Назначение**: Основной endpoint для анализа данных с помощью AI

**Параметры** (multipart/form-data):
| Параметр | Тип | Обязательный | Описание |
|----------|-----|--------------|----------|
| file | File | ✅ Да | CSV файл для анализа |
| query | String | ✅ Да | Вопрос пользователя на естественном языке |
| chat_history | String (JSON) | ❌ Нет | История предыдущих запросов для контекста |
| model | String | ❌ Нет | AI модель (по умолчанию: "claude-sonnet-4.5") |

**Формат chat_history** (JSON строка):
```json
[
  {
    "query": "Какая средняя цена?",
    "success": true,
    "text_output": "Средняя цена: 299.99",
    "result_data": {"mean": 299.99}
  }
]
```

**Пример успешного ответа**:
```json
{
  "success": true,
  "query": "Построй график распределения цен по месяцам",

  "result_data": "## 📊 Результаты анализа\n\n| Месяц | Средняя цена |\n|-------|-------------|\n| Январь | 299.99 |\n| Февраль | 350.00 |\n\n✅ Анализ выполнен успешно",

  "text_output": "🔍 ШАГ 1: Изучаю структуру данных...\nРазмер данных: 100 строк, 4 колонки\n\n🧹 ШАГ 2: Очищаю данные...\n✅ Данные очищены\n\n📊 ШАГ 3: Создаю визуализацию...\n✅ График создан",

  "plots": [
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAA..."
  ],

  "final_code": "import pandas as pd\nimport matplotlib.pyplot as plt\n\n# Группировка по месяцам\ndf['month'] = pd.to_datetime(df['date']).dt.month\nresult = df.groupby('month')['price'].mean()\n\n# Построение графика\nplt.figure(figsize=(10, 6))\nplt.bar(result.index, result.values)\nplt.title('Средняя цена по месяцам')\nplt.show()",

  "code_attempts": [
    {
      "attempt": 1,
      "code": "...",
      "success": true
    }
  ],

  "attempts_count": 1,
  "error": null,
  "timestamp": "2024-01-04T12:00:00.000000",

  "file_info": {
    "filename": "sales.csv",
    "size_bytes": 15234,
    "rows": 100,
    "columns": 4
  },

  "model_info": {
    "model_key": "claude-sonnet-4.5",
    "model_name": "Claude Sonnet 4.5",
    "provider": "Anthropic"
  }
}
```

**Пример ответа с ошибкой**:
```json
{
  "success": false,
  "query": "некорректный запрос",
  "result_data": null,
  "text_output": null,
  "plots": [],
  "final_code": null,
  "error": "Не удалось выполнить код после 3 попыток",
  "error_details": "NameError: name 'unknown_column' is not defined",
  "code_attempts": [
    {
      "attempt": 1,
      "code": "...",
      "success": false,
      "error": "NameError: ..."
    }
  ],
  "attempts_count": 3,
  "timestamp": "2024-01-04T12:00:00.000000"
}
```

### 5. Быстрый анализ (без истории)
**URL**: `POST /api/quick-analyze`
**Назначение**: Упрощенный endpoint для одиночных запросов без истории

**Параметры**: те же что у `/api/analyze`, но без `chat_history`

---

## 🚀 Интеграция: шаг за шагом

### Шаг 1: UI компоненты, которые нужны на сайте

#### 1.1 Загрузка файла
```html
<!-- Drag & Drop зона или кнопка выбора файла -->
<input type="file" accept=".csv" id="csvFileInput" />
```

**Требования**:
- Принимать только `.csv` файлы
- Показывать предпросмотр: имя файла, размер
- Опционально: вызвать `/api/schema` сразу после загрузки, чтобы показать превью данных

#### 1.2 Поле ввода запроса
```html
<!-- Текстовое поле для вопроса пользователя -->
<textarea placeholder="Задайте вопрос о ваших данных..." id="queryInput"></textarea>
```

**Примеры запросов** (можно показать как подсказки):
- "Построй график продаж по месяцам"
- "Какая средняя выручка?"
- "Покажи топ-5 товаров по продажам"
- "Есть ли выбросы в данных?"

#### 1.3 Кнопка отправки
```html
<button id="analyzeButton">Анализировать</button>
```

**Состояния**:
- Обычное: "Анализировать"
- Загрузка: "Анализирую..." (с анимацией)
- Disabled: если файл не загружен или запрос пустой

#### 1.4 Область результатов
Нужно предусмотреть 4 блока:
1. **Markdown результат** (`result_data`) - основной ответ
2. **Графики** (`plots`) - массив изображений
3. **Логи выполнения** (`text_output`) - пошаговое описание работы AI
4. **Код** (`final_code`) - Python код, который выполнил AI

---

### Шаг 2: JavaScript код для отправки запроса

#### 2.1 Базовый пример на чистом JavaScript

```javascript
// Получаем элементы
const fileInput = document.getElementById('csvFileInput');
const queryInput = document.getElementById('queryInput');
const analyzeButton = document.getElementById('analyzeButton');

// Обработчик клика на кнопку
analyzeButton.addEventListener('click', async () => {
  // Проверка что файл выбран
  if (!fileInput.files[0]) {
    alert('Пожалуйста, выберите CSV файл');
    return;
  }

  // Проверка что запрос не пустой
  const query = queryInput.value.trim();
  if (!query) {
    alert('Пожалуйста, введите ваш вопрос');
    return;
  }

  // Показываем индикатор загрузки
  analyzeButton.disabled = true;
  analyzeButton.textContent = 'Анализирую...';

  try {
    // Формируем данные для отправки
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    formData.append('query', query);

    // Отправляем запрос
    const response = await fetch('http://localhost:8000/api/analyze', {
      method: 'POST',
      body: formData
      // НЕ добавляем Content-Type - браузер сам установит с boundary для multipart
    });

    // Проверяем статус ответа
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    // Парсим JSON
    const result = await response.json();

    // Отображаем результаты
    displayResults(result);

  } catch (error) {
    console.error('Ошибка при анализе:', error);
    alert('Произошла ошибка при анализе. Попробуйте еще раз.');
  } finally {
    // Возвращаем кнопку в исходное состояние
    analyzeButton.disabled = false;
    analyzeButton.textContent = 'Анализировать';
  }
});

// Функция отображения результатов
function displayResults(result) {
  if (result.success) {
    // 1. Отображаем Markdown результат
    document.getElementById('resultData').innerHTML =
      markdownToHTML(result.result_data);

    // 2. Отображаем графики
    const plotsContainer = document.getElementById('plots');
    plotsContainer.innerHTML = '';
    result.plots.forEach((plotBase64, index) => {
      const img = document.createElement('img');
      img.src = plotBase64; // Уже в формате data:image/png;base64,...
      img.alt = `График ${index + 1}`;
      img.style.maxWidth = '100%';
      plotsContainer.appendChild(img);
    });

    // 3. Отображаем логи (collapsible)
    document.getElementById('logs').textContent = result.text_output;

    // 4. Отображаем код (collapsible)
    document.getElementById('code').textContent = result.final_code;

  } else {
    // Обработка ошибки
    alert(`Ошибка анализа: ${result.error}`);
  }
}

// Простая функция для конвертации Markdown в HTML
// В реальном проекте используйте библиотеку типа marked.js или react-markdown
function markdownToHTML(markdown) {
  // Это упрощенная версия - используйте нормальную библиотеку!
  return markdown
    .replace(/^## (.*$)/gim, '<h2>$1</h2>')
    .replace(/\*\*(.*)\*\*/gim, '<strong>$1</strong>')
    .replace(/\n/g, '<br>');
}
```

#### 2.2 Пример с историей чата

```javascript
// Хранилище истории
let chatHistory = [];

async function analyzeWithHistory(file, query) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('query', query);

  // Добавляем историю если есть
  if (chatHistory.length > 0) {
    formData.append('chat_history', JSON.stringify(chatHistory));
  }

  const response = await fetch('http://localhost:8000/api/analyze', {
    method: 'POST',
    body: formData
  });

  const result = await response.json();

  // Если успешно - добавляем в историю
  if (result.success) {
    chatHistory.push({
      query: query,
      success: result.success,
      text_output: result.text_output,
      result_data: result.result_data
    });
  }

  return result;
}

// Функция очистки истории (для новой сессии/файла)
function clearHistory() {
  chatHistory = [];
}
```

---

### Шаг 3: React компонент (если используется React)

```jsx
import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';

function CSVAnalyzer() {
  const [file, setFile] = useState(null);
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState([]);
  const [showLogs, setShowLogs] = useState(false);
  const [showCode, setShowCode] = useState(false);

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile && selectedFile.name.endsWith('.csv')) {
      setFile(selectedFile);
      // Опционально: сразу получить схему
      // fetchSchema(selectedFile);
    } else {
      alert('Пожалуйста, выберите CSV файл');
    }
  };

  const handleAnalyze = async () => {
    if (!file || !query.trim()) {
      alert('Пожалуйста, выберите файл и введите запрос');
      return;
    }

    setLoading(true);

    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('query', query);

      // Добавляем историю
      if (history.length > 0) {
        formData.append('chat_history', JSON.stringify(history));
      }

      const response = await fetch('http://localhost:8000/api/analyze', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      setResult(data);

      // Обновляем историю
      if (data.success) {
        setHistory([...history, {
          query: query,
          success: data.success,
          text_output: data.text_output,
          result_data: data.result_data
        }]);
        setQuery(''); // Очищаем поле ввода
      }

    } catch (error) {
      console.error('Ошибка:', error);
      alert('Произошла ошибка при анализе');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="csv-analyzer">
      {/* Загрузка файла */}
      <div className="upload-section">
        <input
          type="file"
          accept=".csv"
          onChange={handleFileChange}
          id="fileInput"
        />
        <label htmlFor="fileInput" className="file-label">
          {file ? file.name : 'Выберите CSV файл'}
        </label>
      </div>

      {/* Поле запроса */}
      <div className="query-section">
        <textarea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Задайте вопрос о ваших данных..."
          rows={3}
        />
        <button
          onClick={handleAnalyze}
          disabled={loading || !file || !query.trim()}
        >
          {loading ? 'Анализирую...' : 'Анализировать'}
        </button>
      </div>

      {/* Результаты */}
      {result && result.success && (
        <div className="results-section">
          {/* Основной результат */}
          <div className="result-data">
            <ReactMarkdown>{result.result_data}</ReactMarkdown>
          </div>

          {/* Графики */}
          {result.plots && result.plots.length > 0 && (
            <div className="plots-section">
              {result.plots.map((plot, index) => (
                <div key={index} className="plot-container">
                  <img
                    src={plot}
                    alt={`График ${index + 1}`}
                    style={{ maxWidth: '100%', borderRadius: '8px' }}
                  />
                </div>
              ))}
            </div>
          )}

          {/* Логи (collapsible) */}
          <details className="logs-section">
            <summary>🔍 Логи выполнения</summary>
            <pre className="logs-content">{result.text_output}</pre>
          </details>

          {/* Код (collapsible) */}
          <details className="code-section">
            <summary>💻 Исполненный код</summary>
            <SyntaxHighlighter language="python">
              {result.final_code}
            </SyntaxHighlighter>
          </details>

          {/* Информация о модели */}
          <div className="model-info">
            <small>
              Модель: {result.model_info?.model_name}
              ({result.model_info?.provider})
            </small>
          </div>
        </div>
      )}

      {/* Ошибки */}
      {result && !result.success && (
        <div className="error-section">
          <p>❌ {result.error}</p>
          {result.error_details && (
            <details>
              <summary>Детали ошибки</summary>
              <pre>{result.error_details}</pre>
            </details>
          )}
        </div>
      )}
    </div>
  );
}

export default CSVAnalyzer;
```

---

## 🎨 Отображение результатов

### Структура ответа API
```json
{
  "result_data": "Markdown текст с таблицами и эмодзи",
  "text_output": "Пошаговые логи работы AI",
  "plots": ["data:image/png;base64,..."],
  "final_code": "Python код"
}
```

### 1. result_data - Основной результат (ОБЯЗАТЕЛЬНО)

**Что это**: Финальный ответ AI в формате Markdown с таблицами, эмодзи, заголовками.

**Как отображать**:
- Использовать Markdown рендерер (например: `marked.js`, `react-markdown`)
- Поддержка таблиц обязательна (GitHub Flavored Markdown)
- Отображать как основной контент

**Пример**:
```markdown
## 📊 Результаты анализа

| Месяц | Средняя цена | Количество |
|-------|-------------|-----------|
| Январь | 299.99 | 150 |
| Февраль | 350.00 | 180 |

✅ Анализ выполнен успешно!
```

**React компонент**:
```jsx
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm'; // для таблиц

<ReactMarkdown remarkPlugins={[remarkGfm]}>
  {result.result_data}
</ReactMarkdown>
```

**Чистый JS** (с библиотекой marked.js):
```html
<script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
<div id="resultData"></div>

<script>
  marked.setOptions({
    gfm: true, // GitHub Flavored Markdown
    breaks: true
  });
  document.getElementById('resultData').innerHTML =
    marked.parse(result.result_data);
</script>
```

### 2. plots - Графики (если есть)

**Что это**: Массив изображений в формате Base64 (готовые data URLs).

**Как отображать**:
```jsx
{result.plots.map((plotBase64, index) => (
  <div key={index} className="plot-wrapper">
    <img
      src={plotBase64}  // Уже в формате: data:image/png;base64,...
      alt={`График ${index + 1}`}
      style={{
        maxWidth: '100%',
        borderRadius: '12px',
        boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
        margin: '16px 0'
      }}
    />
  </div>
))}
```

**ВАЖНО**: НЕ нужно декодировать base64 - просто вставляйте строку в `src`!

### 3. text_output - Логи выполнения (рекомендуется)

**Что это**: Пошаговые логи работы AI в стиле Julius.ai (эмодзи + шаги).

**Пример**:
```
🔍 ШАГ 1: Изучаю структуру данных...
Размер данных: 100 строк, 4 колонки
Колонки: ['date', 'product', 'price', 'quantity']

🧹 ШАГ 2: Очищаю данные...
✅ Данные очищены: 98 валидных строк

📊 ШАГ 3: Создаю визуализацию...
✅ График создан успешно
```

**Как отображать**: В collapsible блоке (чтобы не загромождать UI).

**React**:
```jsx
<details className="logs-section">
  <summary>🔍 Логи выполнения</summary>
  <pre className="logs-content">{result.text_output}</pre>
</details>
```

**HTML**:
```html
<details>
  <summary>🔍 Логи выполнения</summary>
  <pre id="logs" style="
    background: #1e1e1e;
    color: #d4d4d4;
    padding: 16px;
    border-radius: 8px;
    overflow-x: auto;
  "></pre>
</details>
```

**CSS**:
```css
.logs-content {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 16px;
  border-radius: 8px;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 14px;
  line-height: 1.6;
  overflow-x: auto;
  white-space: pre-wrap;
}
```

### 4. final_code - Python код (опционально)

**Что это**: Код который сгенерировал и выполнил AI.

**Как отображать**: В collapsible блоке с подсветкой синтаксиса.

**React** (с react-syntax-highlighter):
```jsx
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';

<details className="code-section">
  <summary>💻 Исполненный код</summary>
  <SyntaxHighlighter
    language="python"
    style={vscDarkPlus}
    customStyle={{
      borderRadius: '8px',
      fontSize: '14px'
    }}
  >
    {result.final_code}
  </SyntaxHighlighter>
</details>
```

**HTML** (с Prism.js):
```html
<link href="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/themes/prism-tomorrow.min.css" rel="stylesheet" />
<script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/prism.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/components/prism-python.min.js"></script>

<details>
  <summary>💻 Исполненный код</summary>
  <pre><code class="language-python" id="pythonCode"></code></pre>
</details>

<script>
  document.getElementById('pythonCode').textContent = result.final_code;
  Prism.highlightAll();
</script>
```

---

## ⚠️ Обработка ошибок

### Типы ошибок

#### 1. Ошибка загрузки файла
```javascript
if (!file.name.endsWith('.csv')) {
  alert('Пожалуйста, выберите CSV файл');
  return;
}
```

#### 2. HTTP ошибка
```javascript
if (!response.ok) {
  if (response.status === 400) {
    alert('Неверный формат файла или параметров');
  } else if (response.status === 500) {
    alert('Ошибка сервера. Попробуйте позже');
  } else if (response.status === 503) {
    alert('Сервер недоступен. Попробуйте позже');
  }
  return;
}
```

#### 3. Ошибка анализа (success: false)
```javascript
const result = await response.json();

if (!result.success) {
  // Показываем пользователю ошибку
  showError(result.error);

  // Опционально: показываем детали для отладки
  if (result.error_details) {
    console.error('Детали ошибки:', result.error_details);
  }

  // Опционально: показываем попытки выполнения кода
  if (result.code_attempts) {
    console.log('Попытки выполнения:', result.code_attempts);
  }
}
```

#### 4. Network ошибка
```javascript
try {
  const response = await fetch(...);
} catch (error) {
  if (error.name === 'TypeError' && error.message.includes('Failed to fetch')) {
    alert('Не удалось подключиться к серверу. Проверьте соединение');
  } else {
    alert('Произошла ошибка: ' + error.message);
  }
}
```

### Пользовательские сообщения об ошибках

```javascript
function getUserFriendlyError(result) {
  if (!result.success) {
    const errorLower = result.error?.toLowerCase() || '';

    if (errorLower.includes('parse')) {
      return 'Не удалось прочитать CSV файл. Проверьте формат файла.';
    } else if (errorLower.includes('encoding')) {
      return 'Проблема с кодировкой файла. Сохраните файл в формате UTF-8.';
    } else if (errorLower.includes('column') || errorLower.includes('колонка')) {
      return 'Не найдена указанная колонка. Проверьте названия колонок в файле.';
    } else if (errorLower.includes('code')) {
      return 'AI не смог выполнить анализ. Попробуйте переформулировать запрос.';
    } else {
      return result.error || 'Произошла неизвестная ошибка';
    }
  }
  return null;
}

// Использование
if (!result.success) {
  alert(getUserFriendlyError(result));
}
```

---

## ✅ Чеклист для AI-агента по созданию сайта

### Frontend компоненты

- [ ] **Загрузка файла**
  - [ ] Input type="file" с accept=".csv"
  - [ ] Отображение имени выбранного файла
  - [ ] Валидация расширения файла (.csv)
  - [ ] Опционально: drag & drop зона

- [ ] **Поле запроса**
  - [ ] Textarea или input для вопроса пользователя
  - [ ] Placeholder с примерами запросов
  - [ ] Валидация: не пустое поле

- [ ] **Кнопка анализа**
  - [ ] Disabled если нет файла или запроса
  - [ ] Состояние загрузки (loading state)
  - [ ] Текст меняется: "Анализировать" → "Анализирую..."

- [ ] **Отображение результатов**
  - [ ] Markdown рендерер для `result_data`
  - [ ] Поддержка таблиц (GitHub Flavored Markdown)
  - [ ] Отображение графиков из массива `plots`
  - [ ] Collapsible секция для `text_output` (логи)
  - [ ] Collapsible секция для `final_code` (с подсветкой синтаксиса)

### API интеграция

- [ ] **Запрос**
  - [ ] URL: `POST http://your-server.com/api/analyze`
  - [ ] Content-Type: multipart/form-data
  - [ ] Поля: `file`, `query`, опционально `chat_history`

- [ ] **Обработка ответа**
  - [ ] Проверка HTTP статуса
  - [ ] Парсинг JSON
  - [ ] Проверка поля `success`
  - [ ] Обработка ошибок

- [ ] **История чата** (если нужна)
  - [ ] Хранение истории в state
  - [ ] Отправка истории в `chat_history`
  - [ ] Очистка истории при загрузке нового файла

### UI/UX

- [ ] **Loading states**
  - [ ] Индикатор загрузки при анализе
  - [ ] Disabled кнопки во время загрузки

- [ ] **Обработка ошибок**
  - [ ] Отображение пользовательских сообщений об ошибках
  - [ ] Логирование технических деталей в console

- [ ] **Responsive design**
  - [ ] Адаптивность для мобильных устройств
  - [ ] Горизонтальный скролл для широких таблиц

### Библиотеки (рекомендуется)

**Для React**:
- [ ] `react-markdown` + `remark-gfm` (для Markdown с таблицами)
- [ ] `react-syntax-highlighter` (для подсветки кода)

**Для vanilla JS**:
- [ ] `marked.js` (для Markdown)
- [ ] `prism.js` (для подсветки кода)

### Тестирование

- [ ] Протестировать с реальным CSV файлом
- [ ] Проверить различные типы запросов
- [ ] Проверить обработку ошибок
- [ ] Проверить отображение графиков
- [ ] Проверить responsive дизайн

---

## 📝 Примеры запросов для тестирования

### Простые запросы
- "Покажи первые 5 строк"
- "Сколько строк и колонок в данных?"
- "Какие есть колонки?"

### Статистика
- "Покажи статистику по всем числовым колонкам"
- "Какая средняя цена?"
- "Найди максимальное и минимальное значение продаж"

### Графики
- "Построй график продаж по месяцам"
- "Покажи распределение цен"
- "Построй гистограмму количества заказов"
- "Создай круговую диаграмму по категориям"

### Анализ
- "Есть ли выбросы в данных?"
- "Покажи корреляцию между ценой и количеством"
- "Найди топ-10 товаров по продажам"
- "Сгруппируй данные по категориям и покажи суммы"

---

## 🔧 Настройка URL сервера

### Development
```javascript
const API_URL = 'http://localhost:8000';
```

### Production
```javascript
const API_URL = 'https://your-domain.com';

// Или через переменные окружения (React)
const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';
```

### CORS
API уже настроен на прием запросов от любых доменов (`allow_origins=["*"]`).
Для production рекомендуется ограничить конкретными доменами в `api_server.py`.

---

## 📚 Полезные ссылки

- **Полная документация API**: [API_DOCUMENTATION.md](./API_DOCUMENTATION.md)
- **Быстрый старт**: [API_QUICKSTART.md](./API_QUICKSTART.md)
- **Структура ответов**: [API_RESPONSE_STRUCTURE.md](./API_RESPONSE_STRUCTURE.md)
- **Деплой сервера**: [DEPLOYMENT.md](./DEPLOYMENT.md)
- **Swagger UI**: http://your-server.com/docs

---

## 🎯 Итоговый checklist

### Минимальный функционал (MVP)
1. ✅ Загрузка CSV файла
2. ✅ Ввод текстового запроса
3. ✅ Отправка POST запроса на `/api/analyze`
4. ✅ Отображение `result_data` как Markdown
5. ✅ Отображение графиков из `plots`
6. ✅ Обработка ошибок

### Расширенный функционал
7. ✅ Отображение `text_output` (логи)
8. ✅ Отображение `final_code` (код)
9. ✅ История чата (`chat_history`)
10. ✅ Выбор AI модели
11. ✅ Превью CSV (через `/api/schema`)
12. ✅ Красивый UI в стиле Julius.ai

---

**Готово! Следуя этой инструкции, AI-агент сможет создать полностью функциональный фронтенд для вашего CSV Analysis сервера.** 🚀

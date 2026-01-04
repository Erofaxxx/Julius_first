# Промпт для AI-агента по созданию сайта

## 🎯 Задача
Создай веб-приложение для анализа CSV файлов с помощью AI. Пользователь загружает CSV файл, задает вопрос на естественном языке, и получает анализ с графиками.

## 🔌 API сервер
- **URL**: `http://localhost:8000` (для разработки)
- **Production URL**: замени на реальный URL сервера
- **Документация**: `/docs` (Swagger)

## 📡 Главный endpoint: POST /api/analyze

### Запрос (multipart/form-data):
```javascript
const formData = new FormData();
formData.append('file', csvFile);           // CSV файл
formData.append('query', 'ваш вопрос');     // Текст запроса
formData.append('chat_history', JSON.stringify(history)); // Опционально
```

### Ответ (JSON):
```json
{
  "success": true,
  "result_data": "## 📊 Результаты\n\n| Колонка | Значение |...",
  "text_output": "🔍 ШАГ 1: Изучаю данные...\n✅ Готово",
  "plots": ["data:image/png;base64,iVBORw0K..."],
  "final_code": "import pandas as pd\n..."
}
```

## 🎨 Что нужно отобразить на сайте

### 1. result_data - ГЛАВНЫЙ результат
- **Формат**: Markdown текст с таблицами, эмодзи, заголовками
- **Как показать**: Используй Markdown рендерер с поддержкой таблиц
- **Библиотеки**:
  - React: `react-markdown` + `remark-gfm`
  - Vanilla JS: `marked.js`

```jsx
// React
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

<ReactMarkdown remarkPlugins={[remarkGfm]}>
  {result.result_data}
</ReactMarkdown>
```

### 2. plots - Графики
- **Формат**: Массив строк вида `["data:image/png;base64,..."]`
- **Как показать**: Просто вставь в `<img src={plot} />`

```jsx
{result.plots.map((plot, i) => (
  <img key={i} src={plot} alt={`График ${i+1}`} style={{maxWidth: '100%'}} />
))}
```

### 3. text_output - Логи выполнения (опционально)
- **Формат**: Текст с эмодзи и шагами
- **Как показать**: В collapsible блоке (`<details>`)

```jsx
<details>
  <summary>🔍 Логи выполнения</summary>
  <pre style={{
    background: '#1e1e1e',
    color: '#d4d4d4',
    padding: '16px',
    borderRadius: '8px'
  }}>
    {result.text_output}
  </pre>
</details>
```

### 4. final_code - Python код (опционально)
- **Формат**: Строка с Python кодом
- **Как показать**: С подсветкой синтаксиса в collapsible блоке

```jsx
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';

<details>
  <summary>💻 Код</summary>
  <SyntaxHighlighter language="python">
    {result.final_code}
  </SyntaxHighlighter>
</details>
```

## 📋 UI компоненты, которые нужно создать

### 1. Загрузка файла
```jsx
<input
  type="file"
  accept=".csv"
  onChange={(e) => setFile(e.target.files[0])}
/>
```

### 2. Поле ввода запроса
```jsx
<textarea
  placeholder="Задайте вопрос о ваших данных..."
  value={query}
  onChange={(e) => setQuery(e.target.value)}
  rows={3}
/>
```

**Примеры для placeholder**:
- "Построй график продаж по месяцам"
- "Какая средняя цена?"
- "Покажи топ-10 товаров"

### 3. Кнопка анализа
```jsx
<button
  onClick={handleAnalyze}
  disabled={!file || !query || loading}
>
  {loading ? 'Анализирую...' : 'Анализировать'}
</button>
```

### 4. Область результатов
```jsx
{result && result.success && (
  <div>
    {/* Markdown результат */}
    <ReactMarkdown remarkPlugins={[remarkGfm]}>
      {result.result_data}
    </ReactMarkdown>

    {/* Графики */}
    {result.plots.map((plot, i) => (
      <img key={i} src={plot} alt={`График ${i+1}`} />
    ))}

    {/* Логи (collapsible) */}
    <details>
      <summary>🔍 Логи</summary>
      <pre>{result.text_output}</pre>
    </details>

    {/* Код (collapsible) */}
    <details>
      <summary>💻 Код</summary>
      <SyntaxHighlighter language="python">
        {result.final_code}
      </SyntaxHighlighter>
    </details>
  </div>
)}
```

## 🚀 Полный пример кода

### React компонент
```jsx
import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';

function CSVAnalyzer() {
  const [file, setFile] = useState(null);
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleAnalyze = async () => {
    if (!file || !query) return;

    setLoading(true);
    const formData = new FormData();
    formData.append('file', file);
    formData.append('query', query);

    try {
      const response = await fetch('http://localhost:8000/api/analyze', {
        method: 'POST',
        body: formData
      });

      const data = await response.json();
      setResult(data);

      if (data.success) {
        setQuery(''); // Очистить поле
      }
    } catch (error) {
      alert('Ошибка: ' + error.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container">
      <h1>CSV Анализатор</h1>

      {/* Загрузка файла */}
      <input
        type="file"
        accept=".csv"
        onChange={(e) => setFile(e.target.files[0])}
      />

      {/* Запрос */}
      <textarea
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Задайте вопрос о данных..."
        rows={3}
      />

      {/* Кнопка */}
      <button
        onClick={handleAnalyze}
        disabled={!file || !query || loading}
      >
        {loading ? 'Анализирую...' : 'Анализировать'}
      </button>

      {/* Результаты */}
      {result && result.success && (
        <div className="results">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {result.result_data}
          </ReactMarkdown>

          {result.plots.map((plot, i) => (
            <img key={i} src={plot} alt={`График ${i+1}`} />
          ))}

          <details>
            <summary>🔍 Логи</summary>
            <pre>{result.text_output}</pre>
          </details>

          <details>
            <summary>💻 Код</summary>
            <SyntaxHighlighter language="python">
              {result.final_code}
            </SyntaxHighlighter>
          </details>
        </div>
      )}

      {/* Ошибки */}
      {result && !result.success && (
        <div className="error">
          ❌ {result.error}
        </div>
      )}
    </div>
  );
}

export default CSVAnalyzer;
```

### Необходимые пакеты (npm)
```bash
npm install react-markdown remark-gfm react-syntax-highlighter
```

## ⚠️ Важные моменты

### 1. НЕ забудь поддержку таблиц в Markdown
```jsx
import remarkGfm from 'remark-gfm';

<ReactMarkdown remarkPlugins={[remarkGfm]}>
  {result.result_data}
</ReactMarkdown>
```

### 2. Графики уже в формате data URL
```jsx
// ✅ Правильно
<img src={plot} />

// ❌ Неправильно - НЕ нужно декодировать
<img src={`data:image/png;base64,${plot}`} />
```

### 3. Обработка ошибок
```jsx
if (!response.ok) {
  throw new Error(`HTTP ${response.status}`);
}

const data = await response.json();

if (!data.success) {
  alert(data.error);
  return;
}
```

### 4. Loading state
```jsx
const [loading, setLoading] = useState(false);

// Перед запросом
setLoading(true);

// После запроса (в finally)
setLoading(false);

// В UI
<button disabled={loading}>
  {loading ? 'Загрузка...' : 'Анализировать'}
</button>
```

## 🎨 CSS рекомендации

```css
/* Логи */
.logs {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 16px;
  border-radius: 8px;
  font-family: 'Consolas', monospace;
  overflow-x: auto;
}

/* Графики */
.plot {
  max-width: 100%;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  margin: 16px 0;
}

/* Markdown таблицы */
table {
  border-collapse: collapse;
  width: 100%;
  margin: 16px 0;
}

th, td {
  border: 1px solid #ddd;
  padding: 12px;
  text-align: left;
}

th {
  background: #f5f5f5;
  font-weight: 600;
}
```

## ✅ Чеклист

Убедись что реализовал:
- [ ] Загрузка CSV файлов (accept=".csv")
- [ ] Поле ввода текстового запроса
- [ ] Кнопка "Анализировать" с loading state
- [ ] Отображение `result_data` как Markdown **с поддержкой таблиц**
- [ ] Отображение графиков из массива `plots`
- [ ] Collapsible блок для логов (`text_output`)
- [ ] Collapsible блок для кода (`final_code`) с подсветкой
- [ ] Обработка ошибок (проверка `success`)
- [ ] Responsive дизайн

## 📚 Полная документация

Подробная документация: [INTEGRATION_GUIDE.md](./INTEGRATION_GUIDE.md)

---

**Следуя этому промпту, создай полнофункциональный веб-интерфейс для CSV анализа!** 🚀

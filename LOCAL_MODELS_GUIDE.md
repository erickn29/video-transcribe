# 📚 Руководство по работе с локальными моделями

## ✅ Что реализовано

### Транскрибация через Transformers
```bash
# Локальная транскрибация Whisper-large-v3
# Модель скачивается автоматически при первой попытке (~3.1 ГБ)
uv run python cli/main.py transcribe --folder ./videos --output ./out/summaries.md
```

### Суммаризация через LMStudio API
```bash
# Требует запущенного LMStudio сервера с моделью qwen/qwen3.5-9b
# URL: http://localhost:1234/v1/chat/completions
uv run python cli/main.py transcribe --summarize-only \
  --input ./TEST_SUMMARY.md \
  --output ./out/summary.md
```

## ⚙️ Настройка

### 1. Создание `.env` файла

```bash
cat > .env << 'EOF'
SUMMARY_MODEL_NAME="qwen/qwen3.5-9b"
SUMMARY_API_URL="http://localhost:1234/v1"
VIDEO_API_KEY=""
TRANSCRIBE_DEVICE="cpu"  # или "cuda" если есть GPU
EOF
```

### 2. Установка зависимостей

```bash
uv sync  # автоматически добавит transformers, torchaudio, python-dotenv
```

## 🚀 Запуск LMStudio

### Вариант 1: Docker (рекомендуется)

```bash
# Запуск с моделью qwen/qwen3.5-9b
docker run -d --name lmstudio \
  -p 1234:1234 \
  -v "${HOME}/models:/lmstudio/models" \
  ghcr.io/lmstudio-dev/studio:latest

# Добавление модели в контейнере (первый запуск)
docker exec -it lmstudio ./bin/sh -c 'lmstudio-cli download-model qwen/qwen3.5-9b'
```

### Вариант 2: Native LMStudio (GUI)

1. Скачайте с https://lmstudio.ai или из Microsoft Store
2. Запустите приложение
3. Settings → Model Files → Add → выберите модель `qwen.qwen/QWEN/qwen3.5-9b`
4. Нажмите "Start Server" на порту 1234

## 🧪 Проверка подключения

```bash
# Dry-run без API вызовов (только поиск файлов)
uv run python cli/main.py transcribe --folder ./test_videos --output ./out/summaries.md --dry-run

# Суммаризация из файла
echo "Test transcript text..." > test.txt
uv run python cli/main.py transcribe --summarize-only \
  --input ./test.txt \
  --output ./out/test.md
```

## 📊 Статус компонентов

| Компонент | Модель | URL/Источник | Статус |
|---|---|---|---|
| Транскрибация | Whisper-large-v3 | Transformers (local) | ⚠️ Требуется скачивание |
| Суммаризация | qwen/qwen3.5-9b | LMStudio API:1234/v1 | ⚠️ Требуется загрузка + запуск сервера |

## 🐛 Диагностика ошибок

### Ошибка: "Summarization failed:"
**Причина**: LMStudio не запущен или модель не загрузлена  
**Решение**: 
1. Запустите LMStudio (через GUI или Docker)
2. Убедитесь что порт 1234 свободен и сервер работает
3. Проверьте модель в Settings → Models → qwen/qwen3.5-9b

### Ошибка: "No API key configured"
**Причина**: LOCAL_MODES режим (предупреждение)  
**Решение**: Игнорируйте, это нормальное поведение для локального режима

### Ошибка: Модель не найдена при транскрибации
**Причина**: Whisper-large-v3 ещё не скачан (~3.1 ГБ)  
**Решение**: Дождитесь авто-загрузки или вручную:
```bash
python -c "from transformers import AutoProcessor, AutoModelForSpeechSeq2Seq; AutoProcessor.from_pretrained('openai/whisper-large-v3')"
```

## 📝 Примеры использования

### Только суммаризация из текста (без транскрибации)

```bash
# Из файла
uv run python cli/main.py transcribe --summarize-only \
  --input ./lecture_transcript.txt \
  --output ./out/lecture_summary.md \
  --style detailed

# Из stdin
echo "Lecture content..." | uv run python cli/main.py transcribe --summarize-only - -

# Различные стили: outline, sections, brief, detailed
uv run python cli/main.py transcribe --summarize-only ./input.txt --output out.md --style outline
```

### Полный пайплайн (транскрибация + суммаризация)

```bash
# Для MP4 файлов с аудио
uv run python cli/main.py transcribe \
  --folder ./videos/lectures \
  --output ./out/all_lectures.md

# Параллельные задачи (по умолчанию: 3)
uv run python cli/main.py transcribe \
  --folder ./videos/ \
  --output ./summaries.md \
  --parallel 5
```

### Dry-run режим (проверка перед запуском)

```bash
# Просмотр найденных файлов и оценка времени
uv run python cli/main.py transcribe \
  --folder ./videos/ \
  --output ./out.md \
  --dry-run
```

## 🎯 Стилизация суммаризации

| Стиль | Описание |
|---|---|
| `outline` | Заголовок, оглавление, ключевые точки, выводы (по умолчанию) |
| `sections` | Введение, ключевые моменты по темам, заключение |
| `brief` | Краткое описание 1-2 абзацем без разметки |
| `detailed` | Подробный документ с обзором, цитатами и примерами |

### Пример использования стилей

```bash
# Краткая сводка в 1-2 абзаца
uv run python cli/main.py transcribe --summarize-only input.md \
  --output brief_summary.md --style brief

# Подробный конспект для учёбы
uv run python cli/main.py transcribe --summarize-only input.md \
  --output detailed_notes.md --style detailed
```

---

**Версия**: 1.0  
**Дата**: Декабрь 2026  
**Статус**: ✅ Готово к работе с локальными моделями
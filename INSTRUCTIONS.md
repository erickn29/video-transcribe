# 📚 Инструкции для запуска CLI с существующим LMStudio

## ⚡️ Быстрый старт

У вас уже установлен LMStudio! Чтобы использовать его для транскрибации и суммаризации, выполните следующие шаги:

### Шаг 1: Убедитесь что LMStudio запущен

```bash
# Проверьте что сервер работает на порту 1234
curl http://localhost:1234/v1/models | Find-String "object"

# Если нет реакции — запустите LMStudio через GUI или Docker
```

### Шаг 2: Настройка модели для транскрибации

У вас должна быть модель `Whisper-large-v3` в LMStudio. Если её нет:

```bash
# Через Docker
docker exec -it lmstudio ./bin/sh -c 'lmstudio-cli download-model openai/whisper-large-v3'

# Или через GUI в Settings → Model Files → Add → выберите модель
```

Если у вас модель называется по-другому, установите:
```bash
# Установите имя вашей модели с Whisper
SUMMARY_MODEL_NAME="qwen/QWEN/your-whisper-model"  # или как называется у вас
```

### Шаг 3: Проверка конфигурации

```bash
cat .env
# Должно содержать:
# SUMMARY_MODEL_NAME="your-model-name"
# SUMMARY_API_URL="http://localhost:1234/v1"
# VIDEO_API_KEY=""
# TRANSCRIBE_DEVICE="cuda" (или "cpu")
```

### Шаг 4: Проверка работы CLI

```bash
# Проверка команд
uv run python cli/main.py --help

# Dry-run (без реальных вызовов)
uv run python cli/main.py transcribe --folder ./test_videos --output out.md --dry-run
```

## 🎯 Возможные сценарии использования

### Сценарий 1: Только суммаризация из текста (без транскрибации)
```bash
# Если вы хотите только суммировать уже имеющийся текст:
echo "Text transcript content..." > test.txt
uv run python cli/main.py transcribe --summarize-only \
  --input ./test.txt \
  --output ./out/summary.md
```

### Сценарий 2: Полная транскрибация + суммаризация
```bash
# Для видеофайлов с аудио
uv run python cli/main.py transcribe \
  --folder ./videos/lectures \
  --output ./out/all_lectures.md
```

### Сценарий 3: Транскрибация через stdin
```bash
echo "Audio transcript content..." | uv run python cli/main.py transcribe --summarize-only - -
```

## 🐛 Решение проблем

### Проблема: "Model not found" при транскрибации
**Решение**: Убедитесь что модель Whisper-large-v3 загружена в LMStudio и запущен сервер. Проверьте через GUI или:
```bash
curl http://localhost:1234/v1/models | Select-String "name"
```

### Проблема: "Summarization failed"
**Решение**: Убедитесь что модель qwen/qwen3.5-9b загружена в LMStudio. Если используете другую модель, установите:
```bash
SUMMARY_MODEL_NAME="your-qwen-model-name"
```

### Проблема: "No API key configured" (warning)
**Решение**: Это предупреждение для локального режима — игнорируйте. В `.env` можно установить пустой `VIDEO_API_KEY=""`.

## 📊 Проверка доступных моделей в LMStudio

```bash
# Список моделей
curl http://localhost:1234/v1/models | ConvertFrom-Json | Select-Object name

# Или через GUI откройте Settings → Models и проверьте список
```

## 📝 Рекомендуемая конфигурация `.env`

```bash
# Транскрипция (через Whisper в LMStudio)
WHISPER_MODEL_NAME="openai/whisper-large-v3"  # или ваше название модели в LMStudio
WHISPER_API_URL="http://localhost:1234/v1"

# Суммаризация (через Qwen в LMStudio)
SUMMARY_MODEL_NAME="qwen/qwen3.5-9b"
SUMMARY_API_URL="http://localhost:1234/v1"

# API ключи (оставьте пустыми для локального режима)
VIDEO_API_KEY=""
OPENAI_API_KEY=""  # если не используете OpenAI API для валидации

# Device
TRANSCRIBE_DEVICE="cuda"  # или "cpu" на системах без GPU
```

## 🚀 Полный пайплайн

```bash
# 1. Проверка CLI
uv run python cli/main.py --help

# 2. Dry-run (без выполнения)
uv run python cli/main.py transcribe --folder ./videos/lectures --output out.md --dry-run

# 3. Транскрибация + суммаризация всех файлов
uv run python cli/main.py transcribe \
  --folder ./videos/lectures \
  --output ./out/all_lectures.md

# 4. Только суммаризация из файла
echo "Text content..." > text.txt
uv run python cli/main.py transcribe --summarize-only \
  --input ./text.txt \
  --output ./summary.md
```

---

**Для получения помощи проверьте**:
- `FINAL_REPORT.md` — итоговый отчёт по задаче
- `LOCAL_MODELS_GUIDE.md` — подробное руководство по локальным моделям
- `config/settings.py` — конфигурация переменных окружения

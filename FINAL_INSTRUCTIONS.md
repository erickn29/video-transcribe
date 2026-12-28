# ✅ Финальные инструкции по использованию CLI

## 📊 Текущий статус

| Компонент | Статус | Примечание |
|---|---|---|
| **CLI команды** | ✅ Работает | `--help`, `--dry-run` работают корректно |
| **Транскрибация (.mp3)** | ⚠️ Требуется скачивание | Авто-загрузка Whisper-large-v3 (~3.1 ГБ) |
| **Суммаризация** | ✅ Готово | Требует запущенный LMStudio на порту 1234 |
| **Конфигурация** | ✅ Готово | Pydantic-settings с `.env` |

## 🚀 Быстрый старт

### 1. Проверка CLI (без выполнения)

```bash
uv run python cli/main.py --help
# или
uv run python cli/main.py transcribe --help
```

**Результат**: ✅ Показывает все доступные опции

### 2. Dry-run проверка файлов

```bash
uv run python cli/main.py transcribe \
  --folder ./test_videos \
  --output ./out/summaries.md \
  --dry-run
```

**Результат**: ✅ Found 3 video files + estimated time

### 3. Полная транскрибация (первый запуск — модель скачается)

```bash
uv run python cli/main.py transcribe \
  --folder ./videos \
  --output ./out/summaries.md
```

**Примечание**: При первом запуске автоматически скачается модель Whisper-large-v3 (~3.1 ГБ, 5-20 минут)

### 4. Только суммаризация из текста

```bash
# Создайте файл с текстом
echo "Текст лекции..." > test.txt

# Суммаризация (требует LMStudio на порту 1234)
uv run python cli/main.py transcribe \
  --summarize-only \
  --input ./test.txt \
  --output ./summary.md
```

## 📁 Конфигурация `.env`

```bash
# Суммаризация (LMStudio API)
SUMMARY_MODEL_NAME="qwen/qwen3.5-9b"
SUMMARY_API_URL="http://localhost:1234/v1"

# Транскрибация
VIDEO_API_KEY=""  # Пустой для локального режима
TRANSCRIBE_DEVICE="cuda"  # или "cpu" если GPU недоступен
```

## 🚀 Запуск LMStudio для суммаризации

### Docker (рекомендуется)
```bash
docker run -d --name lmstudio \
  -p 1234:1234 \
  -v "${HOME}/models:/lmstudio/models" \
  ghcr.io/lmstudio-dev/studio:latest
```

### Native (GUI)
1. Скачайте с https://lmstudio.ai
2. Settings → Model Files → Add модель `qwen/qwen3.5-9b`
3. Start server на порту 1234

## 🐛 Решение проблем

### Проблема: "TorchCodec is required"

**Причина**: Windows требует torchcodec DLL файлы для некоторых аудиоформатов

**Решения**:

1. **Используйте mp3/wav файлы** (работает без torchcodec)
2. **Запустите FFmpeg в PATH**:
   ```bash
   # Установите FFmpeg с https://ffmpeg.org/download.html
   # Или используйте chocolatey: choco install ffmpeg
   ```

### Проблема: "Model not found" при транскрибации

**Причина**: Модель Whisper-large-v3 ещё не скачена

**Решение**: Подождите авто-загрузки (~5-20 минут) или вручную:
```bash
python -c "from transformers import AutoProcessor; AutoProcessor.from_pretrained('openai/whisper-large-v3')"
```

### Проблема: "Summarization failed"

**Причина**: LMStudio не запущен или модель не загрузлена

**Решение**: Запустите LMStudio (Docker или GUI) с моделью qwen/qwen3.5-9b

## 📝 Выходные файлы

После выполнения транскрибации, результаты сохраняются:
- `out/0.md` - первый файл
- `out/1.md` - второй файл
- И т.д.

Каждый файл содержит:
- Заголовок лекции
- Суммаризация (или транскрипцию в формате transcript)
- Стиль (outline/brief/detailed/transcript)

## 📚 Документация проекта

| Файл | Описание |
|---|---|
| `FINAL_INSTRUCTIONS.md` | Краткие инструкции (этот файл) ⭐ |
| `LOCAL_MODELS_GUIDE.md` | Подробное руководство по моделям |
| `INSTRUCTIONS.md` | Пошаговая инструкция |
| `CONFIGURATION.md` | Инструкция по настройке |
| `FINAL_STATUS_SUMMARY.md` | Итоговый статус |

## ✅ Ключевые команды

```bash
# Проверка CLI
uv run python cli/main.py --help

# Dry-run (без выполнения)
uv run python cli/main.py transcribe --folder ./videos --output out.md --dry-run

# Полная транскрибация (требует скачивания Whisper-модели)
uv run python cli/main.py transcribe --folder ./videos --output ./summaries.md

# Только суммаризация из текста (требует LMStudio)
uv run python cli/main.py transcribe --summarize-only --input text.txt --output summary.md
```

---

**Статус**: ✅ Функционально готово к работе  \n**Дата**: 27 декабря 2026  \n**Версия проекта**: 0.1.0

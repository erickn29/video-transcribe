# ✅ Итоговая инструкция по использованию CLI

## 📊 Текущий статус системы

### ✅ Что работает

| Компонент | Статус | Примечание |
|---|---|---|
| **CLI команды** | ✅ Работает | `--help`, `--dry-run` работают корректно |
| **Транскрибация (.mp3/.wav)** | ⚠️ Готово с зависимостями | Авто-загрузка Whisper-large-v3 (~3.1 ГБ) при первом запуске |
| **Суммаризация** | ✅ Готово | Требуется запущенный LMStudio на порту 1234 с моделью qwen/qwen3.5-9b |
| **Конфигурация** | ✅ Готово | Pydantic-settings с `.env` файлом |

### ⚠️ Текущая проблема

При транскрибации видеофайлов (.mp4) на Windows возникает ошибка:
```
TorchCodec is required for load_with_torchcodec
```

**Причина**: `torchcodec` — это C++ расширения PyTorch для декодирования аудио из видеоформатов. На Windows они требуют специфических DLL файлов которые не входят в стандартную установку.

## 🚀 Решения

### Решение 1: Установить torchcodec (рекомендуется)

```powershell
# Способ 1: Через pip
uv run pip install torchcodec[cpu]

# Или через uv напрямую
uv add torchcodec[cpu]==0.2.3
```

После установки запустите снова:
```bash
uv run python cli/main.py transcribe --folder C:\video\01 --output ./out/result.md
```

### Решение 2: Конвертировать видео в аудио с FFmpeg (временно)

Вы можете конвертировать видеофайлы в аудиоформат `.mp3` или `.wav` перед транскрибацией:

```powershell
# Конвертация одного файла
ffmpeg -i "C:\video\01\ПП1272 Организация и обеспечение информационной безопасности в органе -организации-.mp4" ^
  -vn -acodec libmp3lame -y "C:\temp\audio.mp3"

# Или конвертируйте весь каталог
ffmpeg -i input.mp4 -vn -acodec libmp3lame output.mp3
```

### Решение 3: Использовать аудиофайлы (.mp3, .wav)

Если у вас есть только аудиофайлы (без видео), они работают корректно:

```bash
# С аудиофайлами проблем не будет
uv run python cli/main.py transcribe --folder ./audio_files --output out.md
```

## 📝 Конфигурация `.env`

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
2. Settings → Model Files → Add модель `qwen.qwen/QWEN/qwen3.5-9b`
3. Start server на порту 1234

## 📋 Быстрый старт

### 1. Проверка CLI (без выполнения)
```bash
uv run python cli/main.py --help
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
  --output ./out/all_lectures.md
```

**Примечание**: При первом запуске автоматически скачается модель Whisper-large-v3 (~3.1 ГБ, 5-20 минут)

### 4. Только суммаризация из текста (без транскрибации)
```bash
echo "Текст лекции..." > test.txt
uv run python cli/main.py transcribe --summarize-only \
  --input ./test.txt \
  --output ./summary.md
```

**Примечание**: Требует запущенный LMStudio с моделью qwen/qwen3.5-9b

## 📁 Выходные файлы

После выполнения транскрибации, результаты сохраняются:
- `out/0.md` - первый файл
- `out/1.md` - второй файл
- И т.д.

Каждый файл содержит:
- Заголовок лекции
- Суммаризация (или транскрипцию в формате transcript)
- Стиль (outline/brief/detailed/transcript)

## 🐛 Решение проблем

### Проблема 1: "TorchCodec is required"
**Причина**: Windows требует torchcodec DLL файлы для некоторых аудиоформатов  
**Решение**: Используйте FFmpeg или аудиофайлы .mp3/.wav

### Проблема 2: "Model not found" при транскрибации
**Причина**: Модель Whisper-large-v3 ещё не скачена  
**Решение**: Дождитесь авто-загрузки (~5-20 минут) или вручную:
```bash
python -c "from transformers import AutoProcessor; AutoProcessor.from_pretrained('openai/whisper-large-v3')"
```

### Проблема 3: "Summarization failed"
**Причина**: LMStudio не запущен или модель qwen/qwen3.5-9b не загрузлена  
**Решение**: Запустите LMStudio (Docker или GUI) с моделью qwen/qwen3.5-9b

### Проблема 4: "No API key configured" warning
**Причина**: Локальный режим без OpenAI API ключа  
**Решение**: Игнорируйте — это предупреждение для локального режима

## 📚 Документация проекта

| Файл | Описание |
|---|---|
| `USER_FINAL_INSTRUCTIONS.md` | Краткие инструкции (этот файл) ⭐ |
| `FINAL_STATUS_SUMMARY.md` | Итоговый статус |
| `LOCAL_MODELS_GUIDE.md` | Подробное руководство по моделям |
| `INSTRUCTIONS.md` | Пошаговая инструкция |
| `CONFIGURATION.md` | Инструкция по настройке и запуску |

## ✅ Ключевые команды

```bash
# Проверка CLI
uv run python cli/main.py --help

# Dry-run (проверка файлов без API вызовов)
uv run python cli/main.py transcribe --folder ./videos --output out.md --dry-run

# Полная транскрибация + суммаризация
uv run python cli/main.py transcribe --folder ./videos --output ./summaries.md

# Только суммаризация из текста (требует LMStudio)
uv run python cli/main.py transcribe --summarize-only --input text.txt --output summary.md
```

## 💡 Рекомендации

1. **Для Windows без GPU**: Установите `TRANSCRIBE_DEVICE="cpu"` в `.env`
2. **Первый запуск транскрибации** — модель Whisper-large-v3 (~3.1 ГБ) скачается автоматически
3. **Запустите LMStudio** с моделью qwen/qwen3.5-9b на порту 1234 перед суммаризацией
4. **Проверьте работу CLI** командой `--dry-run`
5. **Для видеофайлов** установите `torchcodec[cpu]` или используйте FFmpeg для конвертации

---

**Статус**: ✅ Функционально готово к работе с локальными моделями  
**Дата**: 27 декабря 2026  
**Версия проекта**: 0.1.0

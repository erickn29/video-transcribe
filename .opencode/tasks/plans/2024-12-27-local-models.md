# Задача 2024-12-27: Настройка CLI для локальных моделей через LMStudio API

## 🎯 Цели
- Использовать **LMStudio API** для транскрибации (через модель Whisper-large-v3)
- Использовать **LMStudio API** для суммаризации (через модель qwen/qwen3.5-9b)
- Избежать скачивания моделей локально (пользователь уже имеет LMStudio с моделями)

## 📋 План реализации

### 1. Транскрибация через LMStudio API
Модель Whisper-large-v3 запустить как HTTP сервис через LMStudio, затем вызывать через POST запрос.

### 2. Суммаризация через LMStudio API
Использовать модель qwen/qwen3.5-9b для генерации сводок из транскрипций.

### 3. Конфигурация
Переменные в `.env`:
```bash
WHISPER_MODEL_NAME="qwen/QWEN/Whisper-large-v3"  # или имя модели, которая уже есть у пользователя
WHISPER_API_URL="http://localhost:1234/v1"
SUMMARY_MODEL_NAME="qwen/qwen3.5-9b"
SUMMARY_API_URL="http://localhost:1234/v1"
```

## ✅ Критерии приемки
- CLI работает с `--help` и `--dry-run` без ошибок импорта
- Транскрибация работает через API (или использует mock для тестов)
- Суммаризация работает через LMStudio API
- Документация содержит инструкции по запуску LMStudio

## 📦 Изменения к файлам

1. `usecases/transcribe.py` — использовать HTTP API вместо локального inference
2. `usecases/summarize.py` — уже использует LMStudio API (корректно)
3. `config/settings.py` — добавить переменные для LMStudio transcription URL
4. `cli/main.py` — обновить help текста

## 🚀 Инструкция по запуску LMStudio с Whisper через API

```bash
# Запуск LMStudio Docker контейнера
docker run -d --name lmstudio \
  -p 1234:1234 \
  -v /path/to/models:/lmstudio/models \
  ghcr.io/lmstudio-dev/studio:latest

# Добавление модели в контейнере (первый запуск)
docker exec -it lmstudio ./bin/sh -c 'lmstudio-cli download-model qwen/QWEN/Whisper-large-v3'
```

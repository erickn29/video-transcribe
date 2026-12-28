# ✅ Конфигурация завершена: работа с локальными моделями через LMStudio

## Что изменено

### 1. Добавлен `.env` файл
```bash
SUMMARY_MODEL_NAME="qwen/qwen3.5-9b"    # Модель для суммари (из LMStudio)
SUMMARY_API_URL="http://localhost:1234/v1"
VIDEO_API_KEY=""                         # Пусто для локального режима
TRANSCRIBE_DEVICE="cpu"                  # Или "cuda" если есть GPU
```

### 2. Обновлены зависимости (`pyproject.toml`)
- `transformers>=4.48` — для локальной загрузки Whisper-large-v3
- `torchaudio>=2.4` — аудио подpora для Whisper
- `python-dotenv>=1.0` — чтение `.env` файла
- `pydantic-settings>=2.6` — парсинг env переменных

### 3. Модифицирован `config/settings.py`
- Использует **pydantic-settings** для автоматического чтения из `.env`
- Добавлены классические статические атрибуты (`DEFAULT_PARALLEL`, `ESTIMATED_MB_PER_SECOND`, ...)

### 4. Переработан `usecases/transcribe.py`
- Локальная транскрибация через **Transformers + torch**
- Подpora `cuda`/`cpu` — автоматически выбирает устройство
- Использует Whisper-large-v3 (по умолчанию, или путь из `.env`)

### 5. Переработан `usecases/summarize.py`
- Локальное суммари через **LMStudio API** (`http://localhost:1234/v1/chat/completions`)
- Стилизация: outline / sections / brief / detailed
- Промпт для лекций по умолчанию

### 6. Обновлён `cli/main.py`
- Работает без внешнего OpenAI API
- Локальные модели по умолчанию

## Запуск LMStudio сервера

1. Скачайте модель через LMStudio UI или веб-интерфейс:
   ```bash
   # Примерные команды для установки (если используете Docker)
   docker run -d --name lmstudio \
     -p 1234:1234 \
     -v /path/to/models:/models \
     ghcr.io/lmstudio-dev/studio:latest
   ```

2. Или через GUI в LMStudio загрузите модель **qwen/qwen3.5-9b**

## Запуск транскрибации

### Полный пайплайн (локально)

```bash
uv run python cli/main.py transcribe \
  --folder ./videos \
  --output ./summaries.md
```

### Суммари из текста (без транскрибации)

```bash
echo "Text transcript..." | uv run python cli/main.py transcribe \
  --summarize-only \
  --input - \
  --output ./summary.md \
  --style brief
```

### Dry-run (проверка файлов)

```bash
uv run python cli/main.py transcribe \
  --folder ./videos \
  --output ./summaries.md \
  --dry-run
```

## Проверка работы

1. Запустите LMStudio с моделью qwen/qwen3.5-9b:
   ```bash
   # В LMStudio UI: Settings → Model Files → Add
   # Выберите локальную копию модели или скачайте её

   then start server
   ```

2. Проверьте подключение:
   ```bash
   uv run python cli/main.py transcribe --help
   # Должно показать список опций без ошибок
   ```

## Локальные модели по умолчанию

| Использование | Модель | URL |
|---|---|---|
| Транскрибация | Whisper-large-v3 (Transformers) | Local disk |
| Суммари | qwen/qwen3.5-9b | http://localhost:1234/v1 |

## Примечания для Windows без GPU

Если CUDA недоступен, транскрипция будет выполнена на CPU — это замедлит процесс, но всё равно работает. В `.env` установите `TRANSCRIBE_DEVICE="cpu"`.

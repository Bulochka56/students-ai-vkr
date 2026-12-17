# Контракт API бэкенда v0.2

Контракт согласован потоками backend и mobile. FastAPI публикует те же схемы в `/docs`.

## Эндпоинты

| Метод | Путь | Назначение |
|---|---|---|
| POST | `/notes` | Загрузить одну или несколько страниц фото |
| GET | `/notes/{id}` | Получить статус, OCR-текст, предмет и тему |
| GET | `/notes` | Список с фильтрами `subject`, `topic` и поиском `q` |
| POST | `/notes/{id}/chat` | Вопрос по тексту конкретного конспекта |
| DELETE | `/notes/{id}` | Удалить конспект и фото |

## Загрузка фото

`POST /notes` принимает `multipart/form-data` с повторяющимся полем `files`. Поддерживаются MIME-типы `image/jpeg`, `image/png`, `image/heic`, `image/webp`. Один файл не больше 15 МБ, запрос не больше 30 страниц.

Ответ `201` имеет поля `note_id`, `status` (`processing`, `ready`, `failed`) и `pages`.

Клиент использует `note_id` и опрашивает `GET /notes/{id}`, если статус `processing`.

## Результат распознавания

`GET /notes/{id}` возвращает `note_id`, `status`, `created_at`, `text`, `pages`, `subject`, `topic`, `summary`. Элемент `pages` содержит `index`, `text`, `ocr_engine` и nullable `confidence`. Нумерация страниц начинается с нуля.

`text` и `pages` могут быть пустыми или частично заполненными при `processing`. `subject` и `topic` имеют тип `string|null`, `summary` зарезервирован для модуля суммаризации.

## Чат и источники

Тело `POST /notes/{id}/chat` имеет вид `{ "question": "..." }`. Ответ содержит `answer`, `sources` и `answerable`. Элемент `sources` имеет `page` и `fragment`. При отсутствии ответа `answerable=false`, а `sources` пуст.

## Ошибки

Ошибки возвращаются с HTTP 404, 413, 415 или 422 и JSON `{ "detail": "..." }`. Клиент не должен считать тело ошибки успешным ответом.

Все обращения к OCR, классификатору и LLM идут через бэкенд.

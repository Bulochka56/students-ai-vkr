# Контракт: формат датасета

Версия 0.1 (черновик). Подробные правила разметки: `../data/dataset_protocol.md`.

Примечание (v2 протокола): данные берутся из открытых наборов и набора автора. В `metadata.csv` добавлен столбец `source` (имя набора или `own`), `author_id` для открытых наборов может быть пустым. Разбиение по авторам нужно только при дообучении (не планируется).

## Структура
```
dataset/
  images/raw/       {author}_{subject}_{lecture}_{page}.jpg   пример: A01_phys_L03_p01.jpg
  transcripts/      {тот же id}.txt                           эталонный текст
  qa/               lecture_{lecture_id}_qa.json
  metadata.csv
  splits.json
```

## metadata.csv
`page_id, author_id, subject, topic, lecture_id, device, lighting, paper, pen, angle_deg, legibility, split, has_formulas, has_diagrams`

- `split`: train / val / test.
- `subject`, `topic`: из закрытого списка (задаётся в `data/`).

## splits.json
```json
{"seed": 42, "train": ["A01_phys_L03_p01"], "val": [], "test": []}
```
Разбиение по авторам: один автор попадает ровно в одну выборку.

## qa/*.json
```json
{"lecture_id": "L03",
 "questions": [{"q": "...", "answer": "...", "answerable": true, "type": "fact"}]}
```
`answerable: false` для вопросов, ответа на которые в лекции нет.

## Нормализация текста для метрик
Нижний регистр, `ё`=`е`, лишние пробелы удаляются; пунктуация считается в двух вариантах (с ней и без).

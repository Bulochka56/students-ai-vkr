# TF-IDF baseline классификации лекций

Корпус состоит из открытых лекционных текстов (в основном Wikipedia, CC BY-SA). Он не является полноценной выборкой рукописных конспектов. Размер 18 лекций мал для сильных обобщений.

Разбиение: 12 train / 6 validation целых лекций, seed=42. Фрагменты одной лекции не пересекают выборки.

Тема кодируется номером 01/02/03 внутри предмета; названия тем приведены в lecture_catalog.csv.

## Метрики

| Модель | Цель | Accuracy | Macro-F1 | Weighted-F1 |
|---|---|---:|---:|---:|
| word_tfidf+logistic_regression | subject | 1.000000 | 1.000000 | 1.000000 |
| word_tfidf+logistic_regression | topic | 0.000000 | 0.000000 | 0.000000 |
| char_tfidf+logistic_regression | subject | 1.000000 | 1.000000 | 1.000000 |
| char_tfidf+logistic_regression | topic | 0.000000 | 0.000000 | 0.000000 |
| majority | subject | 0.166667 | 0.047619 | 0.047619 |
| majority | topic | 0.333333 | 0.166667 | 0.166667 |

Лучший вариант по предмету: word и char TF-IDF + LogisticRegression (macro-F1=1.000000, accuracy=1.000000). Для темы по macro-F1 лучше majority baseline (0.166667), тогда как обе TF-IDF модели получили 0.000000; это нестабильная оценка на шести validation-лекциях.

Результаты baseline нужны для последующего сравнения с эмбеддингами и zero-shot LLM.

Метрики, предсказания и матрицы ошибок сохранены в results/nlp/.

## Методическая ссылка

Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026). Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents. https://doi.org/10.48550/arXiv.2609.00065

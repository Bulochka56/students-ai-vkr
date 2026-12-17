# Сравнение TF-IDF, LSA-эмбеддингов и zero-shot LLM

Разбиение сохранено прежним: 12 train / 6 validation, seed=42; лекции целиком не пересекают выборки.

Эмбеддинговый вариант: локальный dense LSA (TF-IDF → TruncatedSVD, dimensions=11) + LogisticRegression.

| Модель | Цель | Accuracy | Macro-F1 | Weighted-F1 |
|---|---|---:|---:|---:|
| word_tfidf+logistic_regression | subject | 1.000000 | 1.000000 | 1.000000 |
| word_tfidf+logistic_regression | topic | 0.000000 | 0.000000 | 0.000000 |
| char_tfidf+logistic_regression | subject | 1.000000 | 1.000000 | 1.000000 |
| char_tfidf+logistic_regression | topic | 0.000000 | 0.000000 | 0.000000 |
| lsa_embedding+logistic_regression | subject | 1.000000 | 1.000000 | 1.000000 |
| lsa_embedding+logistic_regression | topic | 0.000000 | 0.000000 | 0.000000 |
| majority | subject | 0.166667 | 0.047619 | 0.047619 |
| majority | topic | 0.333333 | 0.166667 | 0.166667 |
| zero_shot_llm | subject | NA | NA | NA |
| zero_shot_llm | topic | NA | NA | NA |

Zero-shot LLM: статус `unavailable`. В текущем окружении endpoint не настроен, поэтому тексты корпуса не отправлялись внешнему сервису; метрики и матрицы LLM помечены как недоступные.

LSA дал те же значения, что и TF-IDF на этом split: предмет 1.000000/1.000000/1.000000, тема 0.000000/0.000000/0.000000. Это не доказывает превосходство метода из-за малого корпуса и одной фиксированной валидации.

Корпус состоит из открытых лекционных текстов и не является полноценной выборкой рукописных конспектов; 18 документов недостаточно для сильных обобщений.

Артефакты: embedding_llm_comparison_metrics.csv, embedding_llm_predictions.csv, confusion_matrix_lsa_embedding_*.csv, zero_shot_llm_status.json.

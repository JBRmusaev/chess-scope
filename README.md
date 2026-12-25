# Chess-Scope

Учебная веб-платформа анализа завершённых шахматных партий Lichess. Основная исследовательская часть — ML-антифрод на базе Stockfish и Isolation Forest.

## Локальный запуск

```bash
sudo apt install stockfish python3-venv
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn webapp.main:app --host 127.0.0.1 --port 8000
```

Открыть http://127.0.0.1:8000. Для получения индекса подозрительности требуется локальная обученная модель antifraud/models/model.joblib, совместимая с версией Stockfish и глубиной обучения. Без неё сайт честно сообщает об отсутствии модели.

- [Веб-платформа и интеграция](webapp/README.md)
- [Антифрод: методология, обучение, CLI](antifraud/README.md)
- [Результаты локального эксперимента на 429 партиях](antifraud/experiment_429.json)

Результаты предоставлены автором локального эксперимента: 257 train, 86 calibration, 86 test. ROC-AUC 0.9502 при 50% симулированной помощи движка. Это результаты на искусственно изменённых признаках, не качество обнаружения подтверждённого читерства. Индекс не является вероятностью или доказательством нарушений.

## Исходный макет

<img width="676" height="687" alt="Исходный макет" src="https://github.com/user-attachments/assets/c52a1c68-100c-4bdc-a1c8-f85e2a930efe" />

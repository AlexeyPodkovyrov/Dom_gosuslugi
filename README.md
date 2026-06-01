# Практика 2026

## Проект для сбора данных о зданиях и визуализации в Apache Superset

### 1. Клонирование проекта

```bash
git clone https://github.com/AlexeyPodkovyrov/Dom_gosuslugi
```

### 2. Docker

```bash
docker compose up -d
```

### 3. Superset

```
docker compose exec superset superset db upgrade
docker compose exec superset superset fab create-admin --username admin --password admin --firstname Admin --lastname User --email admin@example.com
docker compose exec superset superset init
```

### 4. Database + Python

```
pip install -r requirements.txt
python dom_gosuslugi.py
```

### 5. Дашборд с графиками

```
Dashboards -> Import dashboard -> файл superset/dashboard_export.zip
```
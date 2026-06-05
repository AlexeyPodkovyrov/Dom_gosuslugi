# Практика 2026

## Проект для сбора данных о зданиях и визуализации в Apache Superset

## Структура проекта

* `db_models.py` - модели SQLAlchemy для БД

* `dom_gosuslugi.py` - синхронизация справочников улиц и зданий (регион и город заданы заранее)

* `dom.gosuslugi.ru_Archive.zip` - архив с HAR-файлом `dom.gosuslugi.ru_Archive [26-06-04 13-36-38].har`

* `get_passport_guid.py` - извлечение GUID паспортов домов из HAR-файла браузера

* `get_passport_data.py` - загрузка параметров паспортов через API

* `create_views.py` - создание в БД SQL-представлений для дальнейшей аналитики в Apache Superset

* `superset/` - папка с `.zip` архивом для экспорт дашбордов в Apache Superset


---

## Структура БД

### Основные таблицы:

* `regions` - регионы

* `cities` - города

* `streets` - улицы

* `buildings` - здания

* `passports` - электронные паспорта домов (из API)

* `passport_data` - параметры паспортов (износ, этажность, площадь и т.д.)


### Аналитические представления:

*Создается в `dom_gosuslugi.py`:*

* `v_streets_houses_stats` - количество домов на каждой улице

*Создается в `create_views.py`:*

* `v_geo_stats` - общая статистика по области и городу

* `v_houses_full` - полное объединенное представление со всеми параметрами о домах

* `v_houses_by_year` - распределение по годам постройки

* `v_houses_by_floors` - распределение по этажности

* `v_houses_by_wear` - распределение по уровню износа

* `v_streets_stats` - подробная статистика по улицам

* `v_emergency_houses` - официально признанные аварийные дома

* `v_houses_by_project` - статистика по сериям проектов

* `v_houses_by_energy_class` - классы энергоэффективности домов

---

## Запуск проекта

### 1. Клонирование репозитория

```bash
git clone https://github.com/AlexeyPodkovyrov/Dom_gosuslugi
```
---

### 2. Docker

```bash
docker compose up -d
```

---

### 3. Apache Superset

```bash
docker compose exec superset superset db upgrade

docker compose exec superset superset fab create-admin --username admin --password admin --firstname Admin --lastname User --email admin@example.com

docker compose exec superset superset init
```

---

### 4. Database PostgreSQL (DBeaver) + Python

**Установка зависимостей:**

```bash
pip install -r requirements.txt 
```

**Модуль сбора списка улиц и домов через GET-запросы:**

```bash
python dom_gosuslugi.py
```

**Распаковка HAR-файла:**

*Распакуйте архив `dom.gosuslugi.ru_Archive.zip` в корень проекта:*

```bash
Expand-Archive -Path dom.gosuslugi.ru_Archive.zip -DestinationPath .
```

*После распаковки появится файл: dom.gosuslugi.ru_Archive [26-06-04 13-36-38].har*


**Получение записей из HAR-файл через POST-запросы:**

```bash
python get_passport_guid.py
```

**Получение параметров паспортов через POST-запросы:**

```bash
python get_passport_data.py
```

**Создание SQL-представлений для датасетов:**

```bash
python create_views.py
```

---

### 5. Дашборд с графиками и таблицами

*В Apache Superset:*

```bash
Dashboards -> Import dashboard -> файл superset/dashboard_export.zip
```
---
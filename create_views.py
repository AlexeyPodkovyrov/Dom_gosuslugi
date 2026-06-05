import logging
from sqlalchemy import create_engine, text

DB = "postgresql://superset:superset@localhost:5433/dom_gosuslugi"

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

engine = create_engine(DB, pool_pre_ping=True)


def create_views():
    with engine.connect() as conn:

        logger.info("Удаление старых представлений...")
        views_to_drop = [
            'v_houses_full',
            'v_houses_by_year',
            'v_houses_by_floors',
            'v_houses_by_wear',
            'v_geo_stats',
            'v_streets_stats',
            'v_emergency_houses',
            'v_houses_by_project',
            'v_houses_by_energy_class',
            'v_region_summary',
            'v_cities_stats',
        ]

        for view in views_to_drop:
            try:
                conn.execute(text(f"DROP VIEW IF EXISTS {view} CASCADE"))
                logger.info(f"  * {view} удалено")
            except Exception as e:
                logger.warning(f"  ! {view}: {e}")

        conn.commit()

        # 1. полное объединенное представление о домах
        logger.info("\nСоздание v_houses_full...")
        conn.execute(text("""
            CREATE VIEW v_houses_full AS
            SELECT 
                p.passport_guid,
                p.address AS passport_address,
                p.fias_house_guid,
                p.house_type_code,
                b.guid AS building_guid,
                b.house_number,
                b.building_number,
                b.struct_number,
                b.postal_code,
                s.name AS street_name,
                s.short_name AS street_type,
                c.name AS city_name,
                r.name AS region_name,
                pd.passport_date,
                pd.cadastre_number,
                pd.year_built,
                pd.year_construction,
                pd.lifecycle_stage,
                pd.project_series,
                pd.floors,
                pd.underground_floors,
                pd.entrances_count,
                pd.elevators_count,
                pd.residential_premises_count,
                pd.non_residential_premises_count,
                pd.building_area,
                pd.residential_area,
                pd.wear_percent,
                pd.emergency_reason,
                pd.energy_efficiency_class,
                pd.updated_at
            FROM passports p
            LEFT JOIN passport_data pd ON p.passport_guid = pd.passport_guid
            LEFT JOIN buildings b ON p.fias_house_guid = b.guid
            LEFT JOIN streets s ON b.street_guid = s.ao_guid
            LEFT JOIN cities c ON s.city_guid = c.ao_guid
            LEFT JOIN regions r ON c.region_guid = r.ao_guid
        """))
        conn.commit()
        logger.info("  * v_houses_full создано")


        # 2. статистика по годам постройки (только где год указан)
        logger.info("Создание v_houses_by_year...")
        conn.execute(text(r"""
            CREATE VIEW v_houses_by_year AS
            SELECT 
                pd.year_built AS "Год постройки",
                COUNT(*) AS "Количество домов",
                ROUND(AVG(pd.floors), 1) AS "Средняя этажность",
                ROUND(AVG(pd.residential_premises_count), 1) AS "Среднее кол-во квартир",
                ROUND(AVG(pd.wear_percent), 1) AS "Средний износ, %",
                ROUND(AVG(pd.building_area), 1) AS "Средняя площадь, м²"      
            FROM passport_data pd
            WHERE pd.year_built IS NOT NULL 
              AND pd.year_built ~ '^\d{4}$'
            GROUP BY pd.year_built
            ORDER BY pd.year_built
        """))
        conn.commit()
        logger.info("  * v_houses_by_year создано")


        # 3. статистика по этажности
        logger.info("Создание v_houses_by_floors...")
        conn.execute(text("""
            CREATE VIEW v_houses_by_floors AS
            SELECT 
                pd.floors AS "Этажей",
                COUNT(*) AS "Количество домов",
                SUM(pd.residential_premises_count) AS "Всего квартир",
                ROUND(AVG(pd.wear_percent), 1) AS "Средний износ, %",
                ROUND(AVG(pd.building_area), 1) AS "Средняя площадь, м²"                            
            FROM passport_data pd
            WHERE pd.floors IS NOT NULL
            GROUP BY pd.floors
            ORDER BY pd.floors
        """))
        conn.commit()
        logger.info("  * v_houses_by_floors создано")


        # 4. распределение по уровню износа
        logger.info("Создание v_houses_by_wear...")
        conn.execute(text(r"""
            CREATE VIEW v_houses_by_wear AS
            SELECT 
                CASE 
                    WHEN pd.wear_percent IS NULL THEN 'Нет данных'
                    WHEN pd.wear_percent < 10 THEN 'Низкий (0%-10%)'
                    WHEN pd.wear_percent < 30 THEN 'Умеренный (10%-30%)'
                    WHEN pd.wear_percent < 50 THEN 'Средний (30%-50%)'
                    WHEN pd.wear_percent < 70 THEN 'Высокий (50%-70%)'
                    ELSE 'Критический (70%+)'
                END AS "Уровень износа",
                COUNT(*) AS "Количество домов",
                ROUND(AVG(pd.wear_percent), 1) AS "Средний износ, %",
                ROUND(AVG(
                    CASE 
                        WHEN pd.year_built IS NOT NULL AND pd.year_built ~ '^\d{4}$' 
                        THEN EXTRACT(YEAR FROM NOW()) - pd.year_built::int
                        ELSE NULL
                    END
                ), 0) AS "Средний возраст, лет"
            FROM passport_data pd
            GROUP BY 
                CASE 
                    WHEN pd.wear_percent IS NULL THEN 'Нет данных'
                    WHEN pd.wear_percent < 10 THEN 'Низкий (0%-10%)'
                    WHEN pd.wear_percent < 30 THEN 'Умеренный (10%-30%)'
                    WHEN pd.wear_percent < 50 THEN 'Средний (30%-50%)'
                    WHEN pd.wear_percent < 70 THEN 'Высокий (50%-70%)'
                    ELSE 'Критический (70%+)'
                END
            ORDER BY MIN(pd.wear_percent) NULLS LAST
        """))
        conn.commit()
        logger.info("  * v_houses_by_wear создано")


        # 5. стастика по региону и городу
        logger.info("Создание v_geo_stats...")
        conn.execute(text("""
            CREATE VIEW v_geo_stats AS
            SELECT 
                CASE 
                    WHEN r.name IS NOT NULL THEN r.name
                    WHEN p.address ~* 'Сахалинская' THEN 'Сахалинская область'
                    ELSE 'Неизвестный регион'
                END AS "Регион",
                CASE 
                    WHEN c.name IS NOT NULL THEN c.name
                    WHEN p.address ~* 'Южно-Сахалинск' THEN 'Южно-Сахалинск'
                    ELSE 'Неизвестный город'
                END AS "Город",
                COUNT(DISTINCT pd.passport_guid) AS "Паспортов с данными",
                COUNT(DISTINCT b.guid) AS "Связано со зданиями",
                SUM(pd.residential_premises_count) AS "Всего квартир",
                ROUND(AVG(pd.floors), 1) AS "Средняя этажность",
                ROUND(AVG(pd.wear_percent), 1) AS "Средний износ, %",
                ROUND(SUM(pd.building_area), 0) AS "Общая площадь, м²",
                ROUND(SUM(pd.residential_area), 0) AS "Жилая площадь, м²"
            FROM passport_data pd
            JOIN passports p ON pd.passport_guid = p.passport_guid
            LEFT JOIN buildings b ON p.fias_house_guid = b.guid
            LEFT JOIN streets s ON b.street_guid = s.ao_guid
            LEFT JOIN cities c ON s.city_guid = c.ao_guid
            LEFT JOIN regions r ON c.region_guid = r.ao_guid
            GROUP BY 
                CASE 
                    WHEN r.name IS NOT NULL THEN r.name
                    WHEN p.address ~* 'Сахалинская' THEN 'Сахалинская область'
                    ELSE 'Неизвестный регион'
                END,
                CASE 
                    WHEN c.name IS NOT NULL THEN c.name
                    WHEN p.address ~* 'Южно-Сахалинск' THEN 'Южно-Сахалинск'
                    ELSE 'Неизвестный город'
                END
            ORDER BY "Регион", "Город"
        """))
        conn.commit()
        logger.info("  * v_geo_stats создано")


        # 6. статистика по улицам
        logger.info("Создание v_streets_stats...")
        conn.execute(text("""
            CREATE VIEW v_streets_stats AS
            SELECT 
                s.name AS "Улица",
                s.short_name AS "Тип улицы",
                COUNT(DISTINCT b.guid) AS "Всего домов в ФИАС",
                COUNT(DISTINCT pd.passport_guid) AS "Домов с паспортом",
                SUM(COALESCE(pd.residential_premises_count, 0)) AS "Всего квартир",
                ROUND(SUM(NULLIF(pd.building_area, 0)), 0) AS "Общая площадь, м²",
                ROUND(SUM(NULLIF(pd.residential_area, 0)), 0) AS "Жилая площадь, м²",
                ROUND(AVG(NULLIF(pd.building_area, 0)), 1) AS "Средняя общая площадь, м²",
                ROUND(AVG(NULLIF(pd.residential_area, 0)), 1) AS "Средняя жилая площадь, м²",
                ROUND(AVG(pd.wear_percent), 1) AS "Средний износ, %",
                ROUND(AVG(pd.floors), 1) AS "Средняя этажность"
            FROM streets s
            LEFT JOIN buildings b ON s.ao_guid = b.street_guid
            LEFT JOIN passports p ON b.guid = p.fias_house_guid
            LEFT JOIN passport_data pd ON p.passport_guid = pd.passport_guid
            GROUP BY s.name, s.short_name
            ORDER BY COUNT(DISTINCT b.guid) DESC
        """))
        conn.commit()
        logger.info("  * v_streets_stats создано")


        # 7. официально признанные аварийные дома
        logger.info("Создание v_emergency_houses...")
        conn.execute(text("""
            CREATE VIEW v_emergency_houses AS
            SELECT 
                p.address AS "Адрес",
                pd.cadastre_number AS "Кадастровый номер",
                'Аварийный' AS "Статус",
                pd.emergency_reason AS "Основание признания",
                pd.emergency_doc_number AS "Номер документа",
                pd.emergency_date AS "Дата решения",
                pd.wear_percent AS "Износ, %",
                pd.year_built AS "Год постройки",
                pd.floors AS "Этажей",
                pd.entrances_count AS "Подъездов",
                pd.residential_premises_count AS "Квартир"
            FROM passports p
            JOIN passport_data pd ON p.passport_guid = pd.passport_guid
            WHERE pd.emergency_reason IS NOT NULL
            ORDER BY pd.emergency_date DESC NULLS LAST
        """))
        conn.commit()
        logger.info("  * v_emergency_houses создано")


        # 8. статистика по сериям проектов
        logger.info("Создание v_houses_by_project...")
        conn.execute(text("""
            CREATE VIEW v_houses_by_project AS
            SELECT 
                COALESCE(NULLIF(pd.project_series, 'нет данных'), 'Не указано') AS "Серия проекта",
                COUNT(*) AS "Количество домов",
                ROUND(AVG(pd.floors), 1) AS "Средняя этажность",
                ROUND(AVG(pd.residential_premises_count), 1) AS "Среднее кол-во квартир",
                ROUND(AVG(pd.wear_percent), 1) AS "Средний износ, %",
                ROUND(AVG(pd.building_area), 1) AS "Средняя площадь, м²"       
            FROM passport_data pd
            GROUP BY COALESCE(NULLIF(pd.project_series, 'нет данных'), 'Не указано')
            ORDER BY COUNT(*) DESC
        """))
        conn.commit()
        logger.info("  * v_houses_by_project создано")


        # 9. статистика по классам энергоэффективности
        logger.info("Создание v_houses_by_energy_class...")
        conn.execute(text("""
            CREATE VIEW v_houses_by_energy_class AS
            SELECT 
                CASE 
                    WHEN pd.energy_efficiency_class IS NULL 
                      OR pd.energy_efficiency_class = '' 
                      OR LOWER(pd.energy_efficiency_class) = 'нет'
                      OR LOWER(pd.energy_efficiency_class) = 'нет данных'
                    THEN 'Не указан'
                    ELSE pd.energy_efficiency_class
                END AS "Класс энергоэффективности",
                COUNT(*) AS "Количество домов",
                ROUND(AVG(pd.wear_percent), 1) AS "Средний износ, %",
                ROUND(AVG(pd.floors), 1) AS "Средняя этажность",
                ROUND(AVG(pd.building_area), 1) AS "Средняя площадь, м²"
            FROM passport_data pd
            GROUP BY 
                CASE 
                    WHEN pd.energy_efficiency_class IS NULL 
                      OR pd.energy_efficiency_class = '' 
                      OR LOWER(pd.energy_efficiency_class) = 'нет'
                      OR LOWER(pd.energy_efficiency_class) = 'нет данных'
                    THEN 'Не указан'
                    ELSE pd.energy_efficiency_class
                END
            ORDER BY COUNT(*) DESC
        """))
        conn.commit()
        logger.info("  * v_houses_by_energy_class создано")

        # итоговая сводка
        result = conn.execute(text("""
            SELECT table_name 
            FROM information_schema.views 
            WHERE table_schema = 'public'
            ORDER BY table_name
        """))
        views = [row[0] for row in result]
        logger.info(f"\nСоздано представлений: {len(views)}")
        for v in views:
            try:
                count = conn.execute(text(f"SELECT COUNT(*) FROM {v}")).scalar()
                logger.info(f"  * {v}: {count} записей")
            except Exception as e:
                logger.error(f"  * {v}: ошибка ({e})")

        logger.info("\nВсе представления успешно созданы")

if __name__ == "__main__":
    create_views()
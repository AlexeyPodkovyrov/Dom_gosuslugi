import requests
import logging
import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db_models import Base, Region, City, Street, Building
from typing import List, Dict, Optional

# Настройки
DB = "postgresql://superset:superset@localhost:5433/dom_gosuslugi"
API = "https://dom.gosuslugi.ru/nsi/api/rest/services/nsi/fias/v4"
SAKH_REGION_CODE = "aea6280f-4648-460f-b8be-c2bc18923191"
TARGET_CITY_GUID = None
REQUEST_DELAY = 1.0
ITEMS_PER_PAGE = 100

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://dom.gosuslugi.ru/",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)
logger = logging.getLogger(__name__)

engine = create_engine(DB)
SessionLocal = sessionmaker(bind=engine)


# API клиент
class ApiClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def fetch_paginated(self, endpoint: str, params: Dict) -> List[Dict]:
        all_items = []
        page = 1
        while True:
            current_params = params.copy()
            current_params["page"] = page
            current_params["itemsPerPage"] = ITEMS_PER_PAGE
            try:
                resp = self.session.get(f"{API}{endpoint}", params=current_params, timeout=30)
                resp.raise_for_status()
                data = resp.json()

                if isinstance(data, dict):
                    items = data.get("content", [])
                    has_more = page < data.get("totalPages", 1)
                elif isinstance(data, list):
                    items = data
                    has_more = len(items) == ITEMS_PER_PAGE
                else:
                    items, has_more = [], False

                if not items: break
                all_items.extend(items)
                if not has_more: break
                page += 1
                time.sleep(REQUEST_DELAY)
            except Exception as e:
                logger.error(f"Ошибка загрузки {endpoint}: {e}")
                break
        return all_items


# Синхронизация
def sync_region(db, client, code):
    for r in client.fetch_paginated("/regions", {}):
        if r.get("aoGuid") == code:
            region = db.query(Region).filter_by(ao_guid=code).first()
            if not region:
                region = Region(ao_guid=code)
                db.add(region)

            region.guid = r.get("guid")
            region.name = r.get("offName") or r.get("formalName")
            region.short_name = r.get("shortName")
            region.postal_code = r.get("postalCode")
            region.region_code = r.get("regionCode")
            region.actual = r.get("actual", True)

            db.commit()
            logger.info(f"Регион: {region.name} {region.short_name}")
            return region
    return None


def sync_cities(db, client, region):
    data = client.fetch_paginated("/cities", {"actual": "true", "regionCode": region.ao_guid})
    count = 0
    for c in data:
        ao = c.get("aoGuid")
        if not ao: continue

        city = db.query(City).filter_by(ao_guid=ao).first()
        if not city:
            city = City(ao_guid=ao, region_guid=region.ao_guid)
            db.add(city)
            count += 1

        city.guid = c.get("guid")
        city.name = c.get("offName") or c.get("formalName")
        city.short_name = c.get("shortName")
        city.postal_code = c.get("postalCode")
        city.actual = c.get("actual", True)

    db.commit()
    logger.info(f"Городов добавлено/обновлено: {count}")


def sync_streets(db, client, city, region_code):
    logger.info(f"Синхронизация улиц...")
    data = client.fetch_paginated("/streets", {"actual": "true", "cityCode": city.ao_guid, "regionCode": region_code})
    count = 0
    for s in data:
        ao = s.get("aoGuid")
        if not ao: continue

        street = db.query(Street).filter_by(ao_guid=ao).first()
        if not street:
            street = Street(ao_guid=ao, city_guid=city.ao_guid)
            db.add(street)
            count += 1

        street.guid = s.get("guid")
        street.name = s.get("offName") or s.get("formalName")
        street.short_name = s.get("shortName")
        street.actual = s.get("actual", True)

    db.commit()
    logger.info(f"Улиц добавлено/обновлено: {count}")


def sync_buildings(db, client, city, region_code):
    logger.info(f"Синхронизация зданий (~ 3:30 минут)...")
    streets = db.query(Street).filter_by(city_guid=city.ao_guid).all()
    total_added = 0

    for street in streets:
        houses = client.fetch_paginated("/numbers", {
            "actual": "true",
            "streetCode": street.ao_guid,
            "regionCode": region_code,
            "searchAggregatedAddresses": "true"
        })
        added = 0
        for h in houses:
            hg = h.get("houseGuid")
            if not hg:
                continue

            house_number = h.get("houseNumber")
            building_number = h.get("buildingNumber")
            struct_number = h.get("structNumber")

            display_number = house_number or struct_number or building_number or "Б/Н"

            b = db.query(Building).filter_by(house_guid=hg).first()
            if not b:
                b = Building(house_guid=hg, street_guid=street.ao_guid)
                db.add(b)
                added += 1

            b.guid = h.get("guid")
            b.ao_guid = h.get("aoGuid")

            b.house_number = display_number

            b.building_number = building_number
            b.struct_number = struct_number
            b.postal_code = h.get("postalCode")
            b.formatted_address = h.get("formattedAddress")
            b.actual = h.get("actual", True)

        if added > 0:
            db.commit()
            total_added += added
            logger.info(f"{street.name}: +{added}")

    db.commit()
    logger.info(f"Всего зданий для {city.name}: {total_added}")
    return total_added


def create_views(engine, city_guid: str = None):

    from sqlalchemy import text

    with engine.connect() as conn:
        # создание представления статистики - кол-во домов на каждой улице для датасета в superset
        sql = """
            CREATE OR REPLACE VIEW v_streets_houses_stats AS
            SELECT 
                s.name AS street_name,
                s.short_name AS street_type,
                COUNT(b.guid) AS houses_count
            FROM buildings b
            JOIN streets s ON b.street_guid = s.ao_guid
            JOIN cities c ON s.city_guid = c.ao_guid
            WHERE c.ao_guid = :city_guid
            GROUP BY s.name, s.short_name
            ORDER BY houses_count DESC
        """

        conn.execute(text(sql), {"city_guid": city_guid or SAKH_REGION_CODE})

        conn.commit()
        logger.info("Представление статистики v_streets_houses_stats для датасета создано/обновлено")


def main():
    Base.metadata.create_all(engine)

    db = SessionLocal()
    client = ApiClient()
    try:
        region = sync_region(db, client, SAKH_REGION_CODE)
        if not region: return

        sync_cities(db, client, region)

        cities_query = db.query(City).filter_by(region_guid=region.ao_guid)
        if TARGET_CITY_GUID:
            cities_query = cities_query.filter_by(ao_guid=TARGET_CITY_GUID)

        for city in cities_query.all():
            sync_streets(db, client, city, region.ao_guid)
            sync_buildings(db, client, city, region.ao_guid)
            time.sleep(1)

        YS_GUID = "44388ad0-06aa-49b0-bbf9-1704629d1d68"
        create_views(engine, city_guid=YS_GUID)

        logger.info("Статистика:")
        logger.info(f"Городов: {db.query(City).count()}")
        logger.info(f"Улиц: {db.query(Street).count()}")
        logger.info(f"Зданий: {db.query(Building).count()}")

    except Exception as e:
        logger.error(f"Ошибка: {e}", exc_info=True)
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    main()
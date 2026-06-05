import requests
import time
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db_models import Base, Passport, PassportData

DB = "postgresql://superset:superset@localhost:5433/dom_gosuslugi"
API_URL = "https://dom.gosuslugi.ru/homemanagement/api/rest/services/passports/search"
REQUEST_DELAY = 2.0

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ru-RU,ru;q=0.9",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://dom.gosuslugi.ru/",
    "Content-Type": "application/json;charset=UTF-8",
    "Request-Guid": "5fb4eeb1-683c-4b04-8ae3-8c8cf1f59d58",
    "Session-Guid": "3cd409df-6de4-415d-9d95-ab5063e116b8",
    "State-Guid": "/passport/show",
}

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

engine = create_engine(DB, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)

# получение данных паспорта через API
def fetch_passport(session, passport_guid: str, house_type_code: str):
    payload = {
        "houseGuid": passport_guid,
        "houseTypeCode": house_type_code,
        "passportParameterCode": None,
        "page": 1,
        "itemsPerPage": 500
    }

    try:
        resp = session.post(API_URL, json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.error(f"Ошибка API для {passport_guid}: {e}")
        return None


def to_int(value):
    if value is None or value == "" or value == "-":
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def to_float(value):
    if value is None or value == "" or value == "-":
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def to_str(value):
    if value is None or value == "" or value == "-":
        return None
    return str(value)


def build_passport_data(passport_guid: str, parameters: list) -> PassportData:
    values = {p.get('paramCode'): p.get('value') for p in parameters}

    return PassportData(
        passport_guid=passport_guid,
        passport_date=to_str(values.get('1')),
        address_oktmo=to_str(values.get('2.1')),
        cadastre_number=to_str(values.get('2.2')),
        old_account_number=to_str(values.get('2.3')),
        year_built=to_str(values.get('2.4')),
        year_construction=to_str(values.get('2.5')),
        lifecycle_stage=to_str(values.get('2.6')),
        year_reconstruction=to_str(values.get('2.7')),
        project_series=to_str(values.get('2.8')),
        floors=to_int(values.get('2.9.1')),
        underground_floors=to_int(values.get('2.9.2')),
        entrances_count=to_int(values.get('2.10')),
        disabled_access=to_str(values.get('2.11')),
        elevators_count=to_int(values.get('2.12')),
        residential_premises_count=to_int(values.get('2.13')),
        non_residential_premises_count=to_int(values.get('2.14')),
        building_area=to_float(values.get('2.15')),
        residential_area=to_float(values.get('2.15.1')),
        non_residential_area=to_float(values.get('2.15.2')),
        common_area=to_float(values.get('2.15.3')),
        balconies_count=to_int(values.get('2.16')),
        loggias_count=to_int(values.get('2.17')),
        cultural_heritage=to_str(values.get('2.18')),
        emergency_reason=to_str(values.get('2.19.1')),
        emergency_date=to_str(values.get('2.19.2')),
        emergency_doc_number=to_str(values.get('2.19.3')),
        energy_efficiency_class=to_str(values.get('2.20')),
        energy_survey_date=to_str(values.get('2.21')),
        first_privatization_date=to_str(values.get('2.22')),
        wear_percent=to_float(values.get('2.23')),
        wear_date=to_str(values.get('2.24')),
    )


def save_passport_data(db, passport_data: PassportData):
    existing = db.query(PassportData).filter_by(
        passport_guid=passport_data.passport_guid
    ).first()

    if existing:
        for column in PassportData.__table__.columns:
            col_name = column.name
            if col_name != 'passport_guid':
                setattr(existing, col_name, getattr(passport_data, col_name))
    else:
        db.add(passport_data)

    db.commit()


def main():
    Base.metadata.create_all(engine)
    db = SessionLocal()

    processed_guids = {
        row[0] for row in db.query(PassportData.passport_guid).all()
    }

    passports = db.query(Passport).all()
    to_process = [p for p in passports if p.passport_guid not in processed_guids]

    logger.info(f"Всего паспортов: {len(passports)}")
    logger.info(f"Обработано: {len(processed_guids)}")
    logger.info(f"Осталось: {len(to_process)}\n")

    if not to_process:
        logger.info("Все паспорта уже обработаны")
        db.close()
        return

    session = requests.Session()
    session.headers.update(HEADERS)

    success = 0
    errors = 0

    for i, passport in enumerate(to_process, 1):
        logger.info(f"[{i}/{len(to_process)}] {passport.address[:120]}")

        data = fetch_passport(session, passport.passport_guid, passport.house_type_code)

        if data and 'parameters' in data:
            params = data['parameters']
            active = [p for p in params if p.get('value')]

            try:
                passport_data = build_passport_data(passport.passport_guid, params)
                save_passport_data(db, passport_data)
                logger.info(f"Сохранено {len(params)} параметров (заполненных: {len(active)})")
                success += 1
            except Exception as e:
                logger.error(f"Ошибка сохранения: {e}")
                errors += 1
                db.rollback()
        else:
            logger.error(f"Ошибка получения данных")
            errors += 1

        time.sleep(REQUEST_DELAY)

    logger.info(f"Успешно: {success}")
    logger.info(f"Ошибок: {errors}")

    db.close()


if __name__ == "__main__":
    main()
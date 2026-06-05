import json
import glob
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError
from typing import Set, Tuple
from db_models import Base, Passport

DB = "postgresql://superset:superset@localhost:5433/dom_gosuslugi"
engine = create_engine(DB, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)


def load_existing_guids(db) -> Tuple[Set[str], Set[str]]:
    existing_fias = set()
    existing_passport = set()

    records = db.query(Passport.fias_house_guid, Passport.passport_guid).all()
    for fias, passport in records:
        if fias:
            existing_fias.add(fias)
        if passport:
            existing_passport.add(passport)

    return existing_fias, existing_passport


def extract_from_har_file(har_path: str, existing_fias: Set[str], existing_passport: Set[str]) -> Tuple[list, dict]:
    try:
        with open(har_path, 'r', encoding='utf-8') as f:
            har_data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"Ошибка парсинга JSON: {e}")
        return [], {}
    except Exception as e:
        print(f"Ошибка чтения файла: {e}")
        return [], {}

    all_items = []
    stats = {
        'total_entries': 0,
        'total_items': 0,
        'duplicates_in_file': 0,
        'duplicates_in_db': 0,
        'missing_guid': 0,
        'missing_house_guid': 0,
        'unique_items': 0
    }

    seen_in_file_fias = set()
    seen_in_file_passport = set()

    entries = har_data.get('log', {}).get('entries', [])

    for entry in entries:
        url = entry.get('request', {}).get('url', '')

        if 'searchByAddress' in url and entry.get('request', {}).get('method') == 'POST':
            stats['total_entries'] += 1

            try:
                response_text = entry.get('response', {}).get('content', {}).get('text', '')
                if response_text:
                    data = json.loads(response_text)

                    if 'items' in data and data['items']:
                        items_count = len(data['items'])
                        stats['total_items'] += items_count

                        for item in data['items']:
                            passport_guid = item.get('guid')
                            fias_guid = item.get('houseGuid')

                            if not passport_guid:
                                stats['missing_guid'] += 1
                                continue

                            if not fias_guid:
                                stats['missing_house_guid'] += 1
                                continue

                            if fias_guid in seen_in_file_fias or passport_guid in seen_in_file_passport:
                                stats['duplicates_in_file'] += 1
                                continue

                            if fias_guid in existing_fias or passport_guid in existing_passport:
                                stats['duplicates_in_db'] += 1
                                continue

                            seen_in_file_fias.add(fias_guid)
                            seen_in_file_passport.add(passport_guid)
                            all_items.append(item)
                            stats['unique_items'] += 1

            except json.JSONDecodeError as e:
                print(f"Ошибка парсинга JSON в ответе: {e}")
            except Exception as e:
                print(f"Ошибка обработки: {e}")

    return all_items, stats


def process_multiple_har_files(har_paths: list):
    Base.metadata.create_all(engine)
    db = SessionLocal()

    existing_fias, existing_passport = load_existing_guids(db)
    print(f"\nВ БД уже есть: {len(existing_fias)} записей")

    total_stats = {
        'files_processed': 0,
        'total_unique': 0,
        'total_duplicates_file': 0,
        'total_duplicates_db': 0,
        'total_missing_guid': 0,
        'total_missing_house_guid': 0,
        'total_items_found': 0
    }

    for har_path in har_paths:
        print(f"\nОбработка: {os.path.basename(har_path)}")
        items, stats = extract_from_har_file(har_path, existing_fias, existing_passport)

        total_stats['files_processed'] += 1
        total_stats['total_items_found'] += stats.get('total_items', 0)
        total_stats['total_duplicates_file'] += stats.get('duplicates_in_file', 0)
        total_stats['total_duplicates_db'] += stats.get('duplicates_in_db', 0)
        total_stats['total_missing_guid'] += stats.get('missing_guid', 0)
        total_stats['total_missing_house_guid'] += stats.get('missing_house_guid', 0)

        if not items:
            print(f"В файле нет новых уникальных записей")
            continue

        added = 0
        skipped = 0

        for item in items:
            passport_guid = item.get('guid')
            fias_guid = item.get('houseGuid')

            address = None
            if 'address' in item and isinstance(item['address'], dict):
                address = item['address'].get('formattedAddress')

            cadastre = item.get('cadastreNumber')

            house_type_code = None
            house_type = item.get('houseType')
            if house_type and isinstance(house_type, dict):
                house_type_code = house_type.get('code')

            passport = Passport(
                passport_guid=passport_guid,
                fias_house_guid=fias_guid,
                address=address,
                cadastre_number=cadastre,
                house_type_code=house_type_code
            )

            try:
                db.add(passport)
                db.flush()

                existing_fias.add(fias_guid)
                existing_passport.add(passport_guid)

                added += 1

                if added % 100 == 0:
                    db.commit()

            except IntegrityError as e:
                db.rollback()
                skipped += 1

        db.commit()

        total_stats['total_unique'] += added
        print(f"Добавлено: {added}, пропущено: {skipped}")

    print(f"\nИмпорт в БД завершен:\n")
    print(f"    Обработано файлов: {total_stats['files_processed']}")
    print(f"    Всего найдено записей: {total_stats['total_items_found']}")
    print(f"    Добавлено в БД: {total_stats['total_unique']}")
    print(f"    Пропущено (уже в БД): {total_stats['total_duplicates_db']}")
    print(f"    Пропущено (дубликаты в файле): {total_stats['total_duplicates_file']}")

    db.close()
    return total_stats['total_unique']


def quick_test_multiple(har_paths: list, max_display: int = 5):
    print(f"\nТест (первые {max_display} записей из HAR файлов):\n")

    all_items = []
    seen_fias = set()
    seen_passport = set()

    for har_path in har_paths:
        try:
            with open(har_path, 'r', encoding='utf-8') as f:
                har_data = json.load(f)

            for entry in har_data.get('log', {}).get('entries', []):
                url = entry.get('request', {}).get('url', '')

                if 'searchByAddress' in url and entry.get('request', {}).get('method') == 'POST':
                    response_text = entry.get('response', {}).get('content', {}).get('text', '')
                    if response_text:
                        data = json.loads(response_text)
                        for item in data.get('items', []):
                            fias_guid = item.get('houseGuid')
                            passport_guid = item.get('guid')

                            if fias_guid and passport_guid:
                                if fias_guid not in seen_fias and passport_guid not in seen_passport:
                                    seen_fias.add(fias_guid)
                                    seen_passport.add(passport_guid)
                                    all_items.append(item)
        except Exception as e:
            print(f"Ошибка чтения {har_path}: {e}")

    if not all_items:
        print("Нет данных для отображения")
        return

    print(f"{'№':<4} {'passport_guid':<38} {'fias_house_guid':<38} {'Адрес'}")

    for i, item in enumerate(all_items[:max_display], 1):
        passport_guid = item.get('guid', 'None')
        fias_guid = item.get('houseGuid', 'None')
        address = item.get('address', {}).get('formattedAddress', '')

        print(f"{i:<4} {passport_guid:<38} {fias_guid:<38} {address}")

    print(f"\nВсего уникальных записей во всех HAR файлах: {len(all_items)}\n")


def show_database_stats():
    db = SessionLocal()
    total = db.query(Passport).count()
    print(f"\nВсего записей в БД: {total}")
    db.close()


def find_har_files():
    har_files = glob.glob("*.har") + glob.glob("*.HAR")

    if os.path.exists("har_files"):
        har_files.extend(glob.glob("har_files/*.har"))
        har_files.extend(glob.glob("har_files/*.HAR"))

    return sorted(set(har_files))


if __name__ == "__main__":
    import sys

    har_paths = []
    skip_confirmation = '--yes' in sys.argv

    for arg in sys.argv[1:]:
        if arg != '--yes' and arg.endswith(('.har', '.HAR')):
            har_paths.append(arg)

    if not har_paths:
        har_paths = find_har_files()

    if not har_paths:
        print("\n\033[31mОшибка: HAR-файлы не найдены\033[0m")
        sys.exit(1)

    print(f"\nОбработка {len(har_paths)} HAR файлов")
    print("\nНайденные файлы:")
    for i, path in enumerate(har_paths, 1):
        size = os.path.getsize(path) / 1024 / 1024
        print(f"  {i}. {os.path.basename(path)} ({size:.2f} MB)")

    quick_test_multiple(har_paths)

    if not skip_confirmation:
        answer = input("Импортировать записи в БД? (y/n): ")
        if answer.lower() != 'y':
            print("Импорт отменен")
            sys.exit(0)

    process_multiple_har_files(har_paths)
    show_database_stats()
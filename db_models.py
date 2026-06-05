from sqlalchemy import Column, String, Integer, Date, DateTime, JSON, ForeignKey, Boolean, Text, UniqueConstraint, Numeric
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime

Base = declarative_base()

class Region(Base):
    __tablename__ = "regions"
    guid = Column(String(36), primary_key=True)
    ao_guid = Column(String(36), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    short_name = Column(String(50))
    postal_code = Column(String(10))
    region_code = Column(String(10))
    actual = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    cities = relationship("City", back_populates="region")


class City(Base):
    __tablename__ = "cities"
    guid = Column(String(36), primary_key=True)
    ao_guid = Column(String(36), unique=True, nullable=False, index=True)
    region_guid = Column(String(36), ForeignKey("regions.ao_guid"), nullable=False)
    name = Column(String(255), nullable=False)
    short_name = Column(String(50))
    postal_code = Column(String(10))
    actual = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    region = relationship("Region", back_populates="cities")
    streets = relationship("Street", back_populates="city")


class Street(Base):
    __tablename__ = "streets"
    guid = Column(String(36), primary_key=True)
    ao_guid = Column(String(36), unique=True, nullable=False, index=True)
    city_guid = Column(String(36), ForeignKey("cities.ao_guid"), nullable=False)
    name = Column(String(255), nullable=False)
    short_name = Column(String(50))
    actual = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    city = relationship("City", back_populates="streets")
    buildings = relationship("Building", back_populates="street")


class Building(Base):
    __tablename__ = "buildings"
    guid = Column(String(36), primary_key=True)
    house_guid = Column(String(36), unique=True, nullable=False, index=True)
    ao_guid = Column(String(36), nullable=False)
    street_guid = Column(String(36), ForeignKey("streets.ao_guid"), nullable=False)
    house_number = Column(String(50), nullable=True)
    house_number = Column(String(50), nullable=True)
    building_number = Column(String(50))
    struct_number = Column(String(50))
    postal_code = Column(String(10))
    formatted_address = Column(Text)
    actual = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    street = relationship("Street", back_populates="buildings")

class Passport(Base):
    __tablename__ = "passports"
    passport_guid = Column(String(36), primary_key=True)
    fias_house_guid = Column(String(36), unique=True, nullable=False, index=True)
    address = Column(Text)
    cadastre_number = Column(String(50))
    house_type_code = Column(String(10))
    created_at = Column(DateTime, default=datetime.utcnow)


class PassportData(Base):
    __tablename__ = "passport_data"

    passport_guid = Column(String(36), primary_key=True)

    # 1. Дата формирования электронного паспорта
    passport_date = Column(String(50))

    # 2.1. Адрес многоквартирного дома, код ОКТМО
    address_oktmo = Column(Text)

    # 2.2. Кадастровый номер
    cadastre_number = Column(String(100))

    # 2.3. Ранее присвоенный государственный учетный номер
    old_account_number = Column(String(100))

    # 2.4. Год ввода в эксплуатацию
    year_built = Column(String(50))

    # 2.5. Год постройки
    year_construction = Column(String(100))

    # 2.6. Стадия жизненного цикла
    lifecycle_stage = Column(String(50))

    # 2.7. Год проведения реконструкции
    year_reconstruction = Column(String(100))

    # 2.8. Серия, тип проекта здания
    project_series = Column(String(200))

    # 2.9.1. Количество этажей
    floors = Column(Integer)

    # 2.9.2. Количество подземных этажей
    underground_floors = Column(Integer)

    # 2.10. Количество подъездов в многоквартирном доме
    entrances_count = Column(Integer)

    # 2.11. Наличие приспособлений для маломобильных групп населения
    disabled_access = Column(String(10))

    # 2.12. Количество лифтов
    elevators_count = Column(Integer)

    # 2.13. Количество жилых помещений (квартир)
    residential_premises_count = Column(Integer)

    # 2.14. Количество нежилых помещений
    non_residential_premises_count = Column(Integer)

    # 2.15. Площадь здания (многоквартирного дома)
    building_area = Column(Numeric(12, 2))

    # 2.15.1. Общая площадь жилых помещений
    residential_area = Column(Numeric(12, 2))

    # 2.15.2. Общая площадь нежилых помещений
    non_residential_area = Column(Numeric(12, 2))

    # 2.15.3. Общая площадь помещений общего пользования
    common_area = Column(Numeric(12, 2))

    # 2.16. Количество балконов
    balconies_count = Column(Integer)

    # 2.17. Количество лоджий
    loggias_count = Column(Integer)

    # 2.18. Наличие статуса объекта культурного наследия
    cultural_heritage = Column(String(10))

    # 2.19.1. Основание признания многоквартирного дома аварийным
    emergency_reason = Column(Text)

    # 2.19.2. Дата документа о признании дома аварийным
    emergency_date = Column(String(50))

    # 2.19.3. Номер документа о признании дома аварийным
    emergency_doc_number = Column(String(100))

    # 2.20. Класс энергетической эффективности
    energy_efficiency_class = Column(String(20))

    # 2.21. Дата проведения энергетического обследования
    energy_survey_date = Column(String(50))

    # 2.22. Дата приватизации первого жилого помещения
    first_privatization_date = Column(String(50))

    # 2.23. Общий износ здания (%)
    wear_percent = Column(Numeric(8, 4))

    # 2.24. Дата, на которую установлен износ здания
    wear_date = Column(String(50))

    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
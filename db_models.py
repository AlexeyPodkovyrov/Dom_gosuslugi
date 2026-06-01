from sqlalchemy import Column, String, Integer, Date, DateTime, JSON, ForeignKey, Boolean, Text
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
    house_number = Column(String(50), nullable=True)  # ← Разрешаем NULL
    building_number = Column(String(50))
    struct_number = Column(String(50))
    postal_code = Column(String(10))
    formatted_address = Column(Text)
    actual = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    street = relationship("Street", back_populates="buildings")
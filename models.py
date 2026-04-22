from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Table
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime

Base = declarative_base()

# Many-to-Many association table for Media and People
media_person_association = Table(
    'media_person', Base.metadata,
    Column('media_id', Integer, ForeignKey('images.id')),
    Column('person_id', Integer, ForeignKey('people.id'))
)

class Person(Base):
    __tablename__ = 'people'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    media = relationship("Image", secondary=media_person_association, back_populates="people")

class Image(Base):
    __tablename__ = 'images'

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, index=True)
    filepath = Column(String, unique=True, index=True)
    size_bytes = Column(Integer)
    media_type = Column(String, default="image") # 'image' or 'video'
    thumbnail_path = Column(String, nullable=True) # Used for videos
    
    # Metadata
    date_taken = Column(DateTime, nullable=True)
    resolution = Column(String, nullable=True)
    
    # Analysis
    phash = Column(String, nullable=True, index=True)  # For duplicate detection
    blur_score = Column(Float, default=0.0)
    is_blurry = Column(Boolean, default=False)
    
    # Classification
    category = Column(String, nullable=True, index=True) # People, Food, Places, Documents, Screenshots
    is_favorite = Column(Boolean, default=False)
    
    # Status
    is_duplicate = Column(Boolean, default=False)
    duplicate_of = Column(Integer, ForeignKey('images.id'), nullable=True)
    
    # Relationships
    people = relationship("Person", secondary=media_person_association, back_populates="media")

# Setup SQLite Database
engine = create_engine(
    "sqlite:///./gallery.db", connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)

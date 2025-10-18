import os
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, ForeignKey, LargeBinary
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional
import uuid

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./competitions.db")

# Create engine
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Database Models
class Company(Base):
    __tablename__ = "companies"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    industry = Column(String(100))
    description = Column(Text)
    website = Column(String(255))
    contact_email = Column(String(255))
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    competitions = relationship("Competition", back_populates="company")


class Product(Base):
    __tablename__ = "products"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    description = Column(Text)
    category = Column(String(100))
    price_range = Column(String(50))
    key_features = Column(Text)  # JSON string
    target_audience = Column(Text)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    competitions = relationship("Competition", back_populates="product")


class ProductImage(Base):
    __tablename__ = "product_images"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    product_id = Column(String, ForeignKey("products.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer)
    mime_type = Column(String(100))
    uploaded_at = Column(DateTime, default=func.now())
    
    # Relationships
    product = relationship("Product")


class Competition(Base):
    __tablename__ = "competitions"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    company_id = Column(String, ForeignKey("companies.id"), nullable=False)
    product_id = Column(String, ForeignKey("products.id"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    company_words = Column(Text)  # Company-specific keywords/phrases
    status = Column(String(50), default="active")  # active, completed, cancelled, paused
    budget_range = Column(String(50))
    target_audience = Column(Text)
    campaign_objective = Column(String(100))
    deadline = Column(DateTime)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    company = relationship("Company", back_populates="competitions")
    product = relationship("Product", back_populates="competitions")
    submissions = relationship("CompetitionSubmission", back_populates="competition")


class CompetitionSubmission(Base):
    __tablename__ = "competition_submissions"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    competition_id = Column(String, ForeignKey("competitions.id"), nullable=False)
    submitter_name = Column(String(255))
    submitter_email = Column(String(255))
    submission_type = Column(String(50))  # ad_idea, creative_concept, etc.
    content = Column(Text)  # Main submission content
    additional_files = Column(Text)  # JSON string of file paths
    status = Column(String(50), default="submitted")  # submitted, reviewed, approved, rejected
    score = Column(Integer)
    feedback = Column(Text)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    competition = relationship("Competition", back_populates="submissions")


# Database functions
def get_db():
    """Dependency to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    """Create all tables"""
    Base.metadata.create_all(bind=engine)


def init_db():
    """Initialize database with tables"""
    create_tables()
    print("Database tables created successfully!")

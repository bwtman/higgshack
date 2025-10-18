import os
import json
import shutil
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, validator
from database import get_db, Company, Product, ProductImage, Competition, CompetitionSubmission, create_tables

# Initialize database tables
create_tables()

router = APIRouter(prefix="/", tags=["competitions"])

# Pydantic Models for API
class CompanyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    industry: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    website: Optional[str] = Field(None, max_length=255)
    contact_email: Optional[str] = Field(None, max_length=255)


class CompanyResponse(BaseModel):
    id: str
    name: str
    industry: Optional[str]
    description: Optional[str]
    website: Optional[str]
    contact_email: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    price_range: Optional[str] = Field(None, max_length=50)
    key_features: Optional[List[str]] = None
    target_audience: Optional[str] = None

    @validator('key_features', pre=True)
    def validate_key_features(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [v]
        return v


class ProductResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    category: Optional[str]
    price_range: Optional[str]
    key_features: Optional[List[str]]
    target_audience: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CompetitionCreate(BaseModel):
    company_id: str
    product_id: str
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    company_words: Optional[str] = None
    budget_range: Optional[str] = Field(None, max_length=50)
    target_audience: Optional[str] = None
    campaign_objective: Optional[str] = Field(None, max_length=100)
    deadline: Optional[datetime] = None


class CompetitionUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    company_words: Optional[str] = None
    status: Optional[str] = Field(None, pattern="^(active|completed|cancelled|paused)$")
    budget_range: Optional[str] = Field(None, max_length=50)
    target_audience: Optional[str] = None
    campaign_objective: Optional[str] = Field(None, max_length=100)
    deadline: Optional[datetime] = None


class CompetitionResponse(BaseModel):
    id: str
    company_id: str
    product_id: str
    title: str
    description: Optional[str]
    company_words: Optional[str]
    status: str
    budget_range: Optional[str]
    target_audience: Optional[str]
    campaign_objective: Optional[str]
    deadline: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    company: Optional[CompanyResponse] = None
    product: Optional[ProductResponse] = None

    class Config:
        from_attributes = True


class CompetitionWithDetails(BaseModel):
    competition: CompetitionResponse
    product_images: List[dict] = []


# File upload configuration
UPLOAD_DIR = "uploads/product_images"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# Company endpoints
@router.post("/companies", response_model=CompanyResponse)
async def create_company(company: CompanyCreate, db: Session = Depends(get_db)):
    """Create a new company"""
    db_company = Company(**company.dict())
    db.add(db_company)
    db.commit()
    db.refresh(db_company)
    return db_company


@router.get("/companies", response_model=List[CompanyResponse])
async def get_companies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get all companies"""
    companies = db.query(Company).offset(skip).limit(limit).all()
    return companies


@router.get("/companies/{company_id}", response_model=CompanyResponse)
async def get_company(company_id: str, db: Session = Depends(get_db)):
    """Get a specific company by ID"""
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


# Product endpoints
@router.post("/products", response_model=ProductResponse)
async def create_product(product: ProductCreate, db: Session = Depends(get_db)):
    """Create a new product"""
    product_data = product.dict()
    if product_data.get('key_features'):
        product_data['key_features'] = json.dumps(product_data['key_features'])
    
    db_product = Product(**product_data)
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    
    # Convert key_features back to list for response
    if db_product.key_features:
        db_product.key_features = json.loads(db_product.key_features)
    
    return db_product


@router.get("/products", response_model=List[ProductResponse])
async def get_products(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get all products"""
    products = db.query(Product).offset(skip).limit(limit).all()
    for product in products:
        if product.key_features:
            product.key_features = json.loads(product.key_features)
    return products


@router.get("/products/{product_id}", response_model=ProductResponse)
async def get_product(product_id: str, db: Session = Depends(get_db)):
    """Get a specific product by ID"""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    if product.key_features:
        product.key_features = json.loads(product.key_features)
    
    return product


# Product image upload endpoint
@router.post("/products/{product_id}/images")
async def upload_product_images(
    product_id: str,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db)
):
    """Upload product images"""
    # Verify product exists
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    uploaded_files = []
    
    for file in files:
        if not file.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail=f"File {file.filename} is not an image")
        
        # Generate unique filename
        file_extension = os.path.splitext(file.filename)[1]
        unique_filename = f"{product_id}_{len(uploaded_files)}{file_extension}"
        file_path = os.path.join(UPLOAD_DIR, unique_filename)
        
        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Save to database
        db_image = ProductImage(
            product_id=product_id,
            filename=unique_filename,
            file_path=file_path,
            file_size=file.size,
            mime_type=file.content_type
        )
        db.add(db_image)
        uploaded_files.append({
            "id": db_image.id,
            "filename": unique_filename,
            "original_filename": file.filename,
            "file_size": file.size,
            "mime_type": file.content_type
        })
    
    db.commit()
    return {"message": f"Successfully uploaded {len(files)} images", "files": uploaded_files}


# Competition endpoints
@router.post("/", response_model=CompetitionResponse)
async def create_competition(competition: CompetitionCreate, db: Session = Depends(get_db)):
    """Create a new competition"""
    # Verify company and product exist
    company = db.query(Company).filter(Company.id == competition.company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    
    product = db.query(Product).filter(Product.id == competition.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    db_competition = Competition(**competition.dict())
    db.add(db_competition)
    db.commit()
    db.refresh(db_competition)
    
    # Load relationships for response
    db.refresh(db_competition.company)
    db.refresh(db_competition.product)
    
    return db_competition


@router.get("/", response_model=List[CompetitionResponse])
async def get_competitions(
    skip: int = 0, 
    limit: int = 100, 
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get all competitions with optional status filter"""
    query = db.query(Competition)
    
    if status:
        query = query.filter(Competition.status == status)
    
    competitions = query.offset(skip).limit(limit).all()
    
    # Load relationships
    for competition in competitions:
        db.refresh(competition.company)
        db.refresh(competition.product)
    
    return competitions


@router.get("/{competition_id}", response_model=CompetitionWithDetails)
async def get_competition(competition_id: str, db: Session = Depends(get_db)):
    """Get a specific competition with details"""
    competition = db.query(Competition).filter(Competition.id == competition_id).first()
    if not competition:
        raise HTTPException(status_code=404, detail="Competition not found")
    
    # Load relationships
    db.refresh(competition.company)
    db.refresh(competition.product)
    
    # Get product images
    product_images = db.query(ProductImage).filter(ProductImage.product_id == competition.product_id).all()
    image_data = []
    for img in product_images:
        image_data.append({
            "id": img.id,
            "filename": img.filename,
            "file_size": img.file_size,
            "mime_type": img.mime_type,
            "uploaded_at": img.uploaded_at
        })
    
    return CompetitionWithDetails(
        competition=competition,
        product_images=image_data
    )


@router.put("/{competition_id}", response_model=CompetitionResponse)
async def update_competition(
    competition_id: str, 
    competition_update: CompetitionUpdate, 
    db: Session = Depends(get_db)
):
    """Update a competition"""
    competition = db.query(Competition).filter(Competition.id == competition_id).first()
    if not competition:
        raise HTTPException(status_code=404, detail="Competition not found")
    
    update_data = competition_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(competition, field, value)
    
    db.commit()
    db.refresh(competition)
    
    # Load relationships
    db.refresh(competition.company)
    db.refresh(competition.product)
    
    return competition


@router.delete("/{competition_id}")
async def delete_competition(competition_id: str, db: Session = Depends(get_db)):
    """Delete a competition"""
    competition = db.query(Competition).filter(Competition.id == competition_id).first()
    if not competition:
        raise HTTPException(status_code=404, detail="Competition not found")
    
    db.delete(competition)
    db.commit()
    return {"message": "Competition deleted successfully"}


# Comprehensive endpoint that creates everything in one call
@router.post("/create-full", response_model=CompetitionWithDetails)
async def create_full_competition(
    company_name: str = Form(...),
    company_industry: Optional[str] = Form(None),
    company_description: Optional[str] = Form(None),
    company_website: Optional[str] = Form(None),
    company_contact_email: Optional[str] = Form(None),
    product_name: str = Form(...),
    product_description: Optional[str] = Form(None),
    product_category: Optional[str] = Form(None),
    product_price_range: Optional[str] = Form(None),
    product_key_features: Optional[str] = Form(None),  # JSON string
    product_target_audience: Optional[str] = Form(None),
    competition_title: str = Form(...),
    competition_description: Optional[str] = Form(None),
    company_words: Optional[str] = Form(None),
    budget_range: Optional[str] = Form(None),
    target_audience: Optional[str] = Form(None),
    campaign_objective: Optional[str] = Form(None),
    deadline: Optional[str] = Form(None),
    files: List[UploadFile] = File(default=[]),
    db: Session = Depends(get_db)
):
    """Create a complete competition with company, product, and images in one call"""
    
    try:
        # 1. Create company
        company_data = CompanyCreate(
            name=company_name,
            industry=company_industry,
            description=company_description,
            website=company_website,
            contact_email=company_contact_email
        )
        db_company = Company(**company_data.dict())
        db.add(db_company)
        db.flush()  # Get the ID without committing
        
        # 2. Create product
        product_data = ProductCreate(
            name=product_name,
            description=product_description,
            category=product_category,
            price_range=product_price_range,
            key_features=json.loads(product_key_features) if product_key_features else None,
            target_audience=product_target_audience
        )
        
        product_dict = product_data.dict()
        if product_dict.get('key_features'):
            product_dict['key_features'] = json.dumps(product_dict['key_features'])
        
        db_product = Product(**product_dict)
        db.add(db_product)
        db.flush()  # Get the ID without committing
        
        # 3. Upload product images
        uploaded_images = []
        for file in files:
            if file.content_type and file.content_type.startswith('image/'):
                file_extension = os.path.splitext(file.filename)[1]
                unique_filename = f"{db_product.id}_{len(uploaded_images)}{file_extension}"
                file_path = os.path.join(UPLOAD_DIR, unique_filename)
                
                with open(file_path, "wb") as buffer:
                    shutil.copyfileobj(file.file, buffer)
                
                db_image = ProductImage(
                    product_id=db_product.id,
                    filename=unique_filename,
                    file_path=file_path,
                    file_size=file.size,
                    mime_type=file.content_type
                )
                db.add(db_image)
                uploaded_images.append({
                    "id": db_image.id,
                    "filename": unique_filename,
                    "original_filename": file.filename,
                    "file_size": file.size,
                    "mime_type": file.content_type
                })
        
        # 4. Create competition
        competition_data = CompetitionCreate(
            company_id=db_company.id,
            product_id=db_product.id,
            title=competition_title,
            description=competition_description,
            company_words=company_words,
            budget_range=budget_range,
            target_audience=target_audience,
            campaign_objective=campaign_objective,
            deadline=datetime.fromisoformat(deadline) if deadline else None
        )
        
        db_competition = Competition(**competition_data.dict())
        db.add(db_competition)
        
        # Commit everything
        db.commit()
        
        # Refresh all objects
        db.refresh(db_company)
        db.refresh(db_product)
        db.refresh(db_competition)
        
        return CompetitionWithDetails(
            competition=db_competition,
            product_images=uploaded_images
        )
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create competition: {str(e)}")


# Health check endpoint
@router.get("/health")
async def health_check():
    """Health check endpoint for competitions service"""
    return {"status": "healthy", "service": "competitions"}

from sqlalchemy.orm import Session
from typing import List, Optional, Any
from dao import models, schemas
from dao.models import Configuration


def create_onboarding_request(db: Session, request: schemas.OnboardingRequestCreate) -> models.OnboardingRequest:
    """Create a new onboarding request"""
    db_request = models.OnboardingRequest(**request.model_dump(exclude_unset=True))
    db.add(db_request)
    db.commit()
    db.refresh(db_request)
    return db_request


def get_onboarding_request(db: Session, request_id: int) -> Optional[models.OnboardingRequest]:
    """Get an onboarding request by ID"""
    return db.query(models.OnboardingRequest).filter(models.OnboardingRequest.id == request_id).first()


def get_onboarding_request_by_job_id(db: Session, job_id: int) -> Optional[models.OnboardingRequest]:
    """Get an onboarding request by job_id"""
    return db.query(models.OnboardingRequest).filter(models.OnboardingRequest.job_id == job_id).first()


def get_onboarding_requests_by_domain(db: Session, domain: str, skip: int = 0, limit: int = 100) -> List[
    models.OnboardingRequest]:
    """Get onboarding requests by domain"""
    return db.query(models.OnboardingRequest).filter(
        models.OnboardingRequest.domain == domain
    ).offset(skip).limit(limit).all()


def get_onboarding_requests(db: Session, skip: int = 0, limit: int = 100) -> List[models.OnboardingRequest]:
    """Get all onboarding requests with pagination"""
    return db.query(models.OnboardingRequest).offset(skip).limit(limit).all()


def update_onboarding_request(db: Session, request_id: int, request: schemas.OnboardingRequestUpdate) -> Optional[
    models.OnboardingRequest]:
    """Update an onboarding request (typically to set job_id)"""
    db_request = db.query(models.OnboardingRequest).filter(models.OnboardingRequest.id == request_id).first()
    if db_request:
        update_data = request.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_request, field, value)
        db.commit()
        db.refresh(db_request)
    return db_request


def delete_onboarding_request(db: Session, request_id: int) -> bool:
    """Delete an onboarding request"""
    db_request = db.query(models.OnboardingRequest).filter(models.OnboardingRequest.id == request_id).first()
    if db_request:
        db.delete(db_request)
        db.commit()
        return True
    return False


# OnboardingResponse CRUD operations
def create_onboarding_response(db: Session, response: schemas.OnboardingResponseCreate) -> models.OnboardingResponse:
    """Create a new onboarding response (from crawler)"""
    db_response = models.OnboardingResponse(**response.model_dump(exclude_unset=True))
    db.add(db_response)
    db.commit()
    db.refresh(db_response)
    return db_response


def get_onboarding_response(db: Session, job_id: int) -> Optional[models.OnboardingResponse]:
    """Get onboarding response by job_id"""
    return db.query(models.OnboardingResponse).filter(models.OnboardingResponse.job_id == job_id).first()


def update_onboarding_response(db: Session, job_id: int, response: schemas.OnboardingResponseUpdate) -> Optional[
    models.OnboardingResponse]:
    """Update onboarding response (crawler updating results)"""
    db_response = db.query(models.OnboardingResponse).filter(models.OnboardingResponse.job_id == job_id).first()
    if db_response:
        update_data = response.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_response, field, value)
        db.commit()
        db.refresh(db_response)
    return db_response


def upsert_onboarding_response(db: Session, job_id: int,
                               response_data: schemas.OnboardingResponseUpdate) -> models.OnboardingResponse:
    """Create or update onboarding response (useful for crawler)"""
    db_response = db.query(models.OnboardingResponse).filter(models.OnboardingResponse.job_id == job_id).first()
    if db_response:
        # Update existing
        update_data = response_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_response, field, value)
    else:
        # Create new
        create_data = schemas.OnboardingResponseCreate(job_id=job_id, **response_data.model_dump(exclude_unset=True))
        db_response = models.OnboardingResponse(**create_data.model_dump())
        db.add(db_response)

    db.commit()
    db.refresh(db_response)
    return db_response


def delete_onboarding_response(db: Session, job_id: int) -> bool:
    """Delete onboarding response"""
    db_response = db.query(models.OnboardingResponse).filter(models.OnboardingResponse.job_id == job_id).first()
    if db_response:
        db.delete(db_response)
        db.commit()
        return True
    return False


# Configuration CRUD operations
def create_configuration(db: Session, config: schemas.ConfigurationCreate) -> models.Configuration:
    """Create a new system configuration"""
    db_config = models.Configuration(**config.model_dump(exclude_unset=True))
    db.add(db_config)
    db.commit()
    db.refresh(db_config)
    return db_config


def get_configuration(db: Session, config_id: int) -> Optional[models.Configuration]:
    """Get configuration by ID"""
    return db.query(models.Configuration).filter(models.Configuration.id == config_id).first()


def get_configuration_by_version(db: Session, version: str) -> Optional[models.Configuration]:
    """Get configuration by version"""
    return db.query(models.Configuration).filter(models.Configuration.version == version).first()


def get_latest_configuration(db: Session) -> Optional[models.Configuration]:
    """Get the latest configuration (by ID)"""
    return db.query(models.Configuration).order_by(models.Configuration.id.desc()).first()


def get_configurations(db: Session, skip: int = 0, limit: int = 100) -> list[Configuration]:
    """Get all configurations with pagination"""
    return db.query(models.Configuration).offset(skip).limit(limit).all()


def update_configuration(db: Session, config_id: int, config: schemas.ConfigurationUpdate) -> Optional[
    models.Configuration]:
    """Update a configuration"""
    db_config = db.query(models.Configuration).filter(models.Configuration.id == config_id).first()
    if db_config:
        update_data = config.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_config, field, value)
        db.commit()
        db.refresh(db_config)
    return db_config


def delete_configuration(db: Session, config_id: int) -> bool:
    """Delete a configuration"""
    db_config = db.query(models.Configuration).filter(models.Configuration.id == config_id).first()
    if db_config:
        db.delete(db_config)
        db.commit()
        return True
    return False
"""Emergency resources configuration endpoints."""

from typing import List

from fastapi import APIRouter, HTTPException, status

from app.db.repository import list_resources, update_resource_quantity
from app.schemas.models import EmergencyResourceItem, ResourceUpdateRequest

router = APIRouter(prefix="/api/resources", tags=["resources"])


@router.get("", response_model=List[EmergencyResourceItem])
def get_resources():
    """List available demonstration emergency resources."""
    return list_resources()


@router.patch("/{resource_id}", response_model=EmergencyResourceItem)
def patch_resource(resource_id: str, payload: ResourceUpdateRequest):
    """Update available quantity of a configured emergency resource."""
    updated = update_resource_quantity(resource_id, payload.total_available)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return updated

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict


class CostRange(BaseModel):
    min: Optional[float]
    max: Optional[float]
    currency: Optional[str] = "USD"


class RecommendedAction(BaseModel):
    action_type: str
    details: Optional[str] = None


class TriageOutput(BaseModel):
    category: str
    priority: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    short_reply_to_tenant: str
    recommended_action: RecommendedAction
    need_vendor_search: bool
    vendor_search_query: Optional[str]
    estimated_time_hours: Optional[float]
    estimated_cost_range: Optional[CostRange]
    safety_flags: List[str] = []


class TriageInput(BaseModel):
    tenant_message: str
    tenant_id: Optional[str] = None
    tenant_name: Optional[str] = None
    property_id: Optional[str] = None
    unit: Optional[str] = None
    geolocation: Optional[Dict[str, float]] = None  # {lat: number, lng: number}
    recent_work_order_history: List[str] = Field(default_factory=list)
    tenant_photos: List[str] = Field(default_factory=list)

    @validator("tenant_message")
    def not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("tenant_message cannot be empty")
        return v

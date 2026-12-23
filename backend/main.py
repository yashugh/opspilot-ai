from backend.incidents.group_routes import router as group_router
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend.incidents.routes import router as incident_router
from backend.monitoring.middleware import track_request
from backend.services.order_service import create_order
from backend.services.payment_service import PaymentError


app = FastAPI(
    title="OpsPilot AI",
    description="Intelligent Software Incident Investigation Platform",
    version="0.1.0"
)

app.middleware("http")(track_request)
app.include_router(incident_router)
app.include_router(group_router)


class OrderRequest(BaseModel):
    customer_id: str = Field(min_length=1)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    simulate_failure: bool = False


@app.get("/")
def home():
    return {
        "project": "OpsPilot AI",
        "message": "Welcome to OpsPilot AI",
        "version": "0.1.0"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "opspilot-backend"
    }


@app.post(
    "/orders",
    status_code=201,
    responses={
        400: {"description": "Invalid order"},
        503: {"description": "Payment gateway unavailable"}
    }
)
def submit_order(request: OrderRequest):
    try:
        return create_order(
            customer_id=request.customer_id,
            amount=request.amount,
            simulate_failure=request.simulate_failure
        )
    except PaymentError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

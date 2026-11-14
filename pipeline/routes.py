from fastapi import APIRouter
from pydantic import BaseModel
from pipeline.api import answer_user

router = APIRouter()

class ClaimRequest(BaseModel):
    claim: str

@router.post("/check")
def check(request: ClaimRequest):
    summary = answer_user(request.claim)
    return summary
from fastapi import APIRouter, Depends

from core.auth import actor, allow
from core.audit import record
from core.db import transaction
from domain import requisitions_service as service
from domain.requisitions_schemas import SubmitRequisition
from domain.requisitions_service import list_requisitions

router = APIRouter()


@router.get('/requisitions')
def scan_requisitions(user=Depends(actor)):
    with transaction() as conn:
        return list_requisitions(conn, user)


@router.get('/requisitions/{code}')
def read_requisition(code: str, user=Depends(actor)):
    with transaction() as conn:
        return service.read_order(conn, user, code)


@router.post('/requisitions/submit')
def submit_requisition(data: SubmitRequisition, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.submit_requisition(conn, user, data)
        record(conn, user, 'requisitions.submit')
        return output

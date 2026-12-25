"""Create and read support tickets."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.db import DbSession
from app.models import Ticket, User
from app.schemas import TicketIn, TicketOut
from app.security import CurrentUser, require_role

router = APIRouter(prefix="/tickets", tags=["tickets"])

Customer = Annotated[User, Depends(require_role("customer"))]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TicketOut)
def create_ticket(body: TicketIn, user: Customer, db: DbSession) -> Ticket:
    # The owner comes from the token, never from the request body.
    ticket = Ticket(
        tenant_id=user.tenant_id,
        created_by=user.id,
        subject=body.subject,
        body=body.body,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/{ticket_id}", response_model=TicketOut)
def read_ticket(ticket_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Ticket:
    query = select(Ticket).where(Ticket.id == ticket_id, Ticket.tenant_id == user.tenant_id)
    if user.role == "customer":
        query = query.where(Ticket.created_by == user.id)
    ticket = db.scalar(query)
    if ticket is None:
        # Same 404 for "does not exist" and "not yours", so nobody can learn
        # which ticket ids are real.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    return ticket

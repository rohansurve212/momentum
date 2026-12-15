from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_session


def check_database(session: Session = Depends(get_session)) -> bool:
    session.execute(text("SELECT 1"))
    return True

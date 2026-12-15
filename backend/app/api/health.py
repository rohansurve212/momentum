from fastapi import APIRouter, Depends

from app.tools.health import check_database

router = APIRouter()


@router.get("/health")
def health(db_ok: bool = Depends(check_database)) -> dict[str, str]:
    return {"status": "ok", "db": "ok" if db_ok else "error"}

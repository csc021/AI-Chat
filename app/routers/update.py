from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import AppVersion
from app.schemas import UpdateCheckResponse

router = APIRouter(prefix="/update", tags=["在线升级"])


def _version_tuple(value: str) -> tuple[int, ...]:
    parts = []
    for part in value.split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)
    return tuple(parts)


@router.get("/check", response_model=UpdateCheckResponse)
def check_update(
    current_version: str = Query("0.0.0"),
    platform: str = Query("android"),
    db: Session = Depends(get_db),
):
    latest = (
        db.query(AppVersion)
        .filter(AppVersion.platform == platform)
        .order_by(AppVersion.created_at.desc())
        .first()
    )
    if not latest:
        return UpdateCheckResponse(has_update=False, latest_version=current_version)

    has_update = _version_tuple(latest.version) > _version_tuple(current_version)
    return UpdateCheckResponse(
        has_update=has_update,
        latest_version=latest.version,
        download_url=latest.download_url if has_update else None,
        release_notes=latest.release_notes or "",
        file_size=latest.file_size or 0,
        sha256=latest.sha256,
        force_update=latest.force_update,
    )


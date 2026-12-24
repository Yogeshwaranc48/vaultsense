from fastapi import APIRouter, Cookie, Depends, Response
from pymongo.database import Database

from app.core.config import get_settings
from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import ChangePasswordRequest, ProfileUpdateRequest
from app.services.user_service import UserService

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("/me")
def get_me(
    vs_csrf_token: str | None = Cookie(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {
        "user": UserService(db).get_current_user_details(user_id),
        "csrf_token": vs_csrf_token,
    }


@router.patch("/me")
def update_me(
    payload: ProfileUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    updated = UserService(db).update_profile_and_preferences(
        user_id, payload.model_dump(exclude_unset=True)
    )
    return {"user": updated}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    UserService(db).change_password(user_id, payload.current_password, payload.new_password)
    return {"message": "Password updated successfully. Other sessions have been revoked."}


@router.get("/export")
def export_account_data(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return UserService(db).export_user_data(user_id)


@router.delete("/me")
def delete_account(
    response: Response,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    UserService(db).delete_user_account(user_id)
    settings = get_settings()
    samesite = settings.effective_cookie_samesite
    secure = settings.effective_cookie_secure
    response.delete_cookie("vs_access_token", path="/", secure=secure, samesite=samesite)
    response.delete_cookie("vs_refresh_token", path="/api/auth", secure=secure, samesite=samesite)
    response.delete_cookie("vs_csrf_token", path="/", secure=secure, samesite=samesite)
    return {"message": "Account and all isolated financial records deleted permanently."}

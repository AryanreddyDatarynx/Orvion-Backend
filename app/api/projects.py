from fastapi import (
    APIRouter,
    Depends,
    File,
    UploadFile,
    status,
)

from app.core.dependencies import get_current_user

from app.schema.project import (
    ProjectResponse,
    ProjectUpdateRequest,
)

from app.schema.project_submission import (
    AnalyzeProjectRequest,
    ReviewProjectRequest,
    SubmitProjectRequest,
)

from app.services.project_service import (
    get_projects_for_user,
    update_project_for_user,
    upload_project_for_user,
    analyze_project_for_user,
    review_project_for_user,
    submit_project_for_user,
)

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
)


@router.get(
    "",
    response_model=list[ProjectResponse],
    status_code=status.HTTP_200_OK,
)
async def get_projects(
    current_user: dict = Depends(get_current_user),
):
    return await get_projects_for_user(
        user_id=current_user["id"],
        user_level=current_user["level"],
    )


@router.post(
    "/{id}/update",
    response_model=ProjectResponse,
    status_code=status.HTTP_200_OK,
)
async def update_project(
    id: int,
    payload: ProjectUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    return await update_project_for_user(
        project_id=id,
        payload=payload,
        current_user=current_user,
    )


@router.post(
    "/upload",
    status_code=status.HTTP_200_OK,
)
async def upload_project(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    return await upload_project_for_user(
        file=file,
        current_user=current_user,
    )


@router.post(
    "/analyze",
    status_code=status.HTTP_200_OK,
)
async def analyze_project(
    payload: AnalyzeProjectRequest,
    current_user: dict = Depends(get_current_user),
):
    return await analyze_project_for_user(
        payload=payload,
        current_user=current_user,
    )


@router.post(
    "/review",
    status_code=status.HTTP_200_OK,
)
async def review_project(
    payload: ReviewProjectRequest,
    current_user: dict = Depends(get_current_user),
):
    return await review_project_for_user(
        payload=payload,
        current_user=current_user,
    )


@router.post(
    "/submit",
    status_code=status.HTTP_200_OK,
)
async def submit_project(
    payload: SubmitProjectRequest,
    current_user: dict = Depends(get_current_user),
):
    return await submit_project_for_user(
        payload=payload,
        current_user=current_user,
    )
from fastapi import APIRouter, Depends, status
from app.core.dependencies import get_current_user
from app.schema.test import (
    TestResponse,
    TestSubmitRequest,
    TestSubmitResponse,
    TestBreakdownResponse,
)
from app.services.test_service import (
    get_tests_for_user,
    submit_test_for_user,
    get_test_breakdown_for_user,
)
from app.services.cache_service import clear_dashboard_cache

router = APIRouter(prefix="/tests", tags=["Tests"])


@router.get(
    "",
    response_model=list[TestResponse],
    status_code=status.HTTP_200_OK,
)
async def get_tests(current_user: dict = Depends(get_current_user)):
    return await get_tests_for_user(current_user["id"])


@router.post(
    "/{id}/submit",
    response_model=TestSubmitResponse,
    status_code=status.HTTP_200_OK,
)
async def submit_test(
    id: int,
    payload: TestSubmitRequest,
    current_user: dict = Depends(get_current_user),
):
    result = await submit_test_for_user(
        test_id=id,
        payload=payload,
        current_user=current_user,
    )

    await clear_dashboard_cache(current_user["id"])

    return result


@router.get(
    "/{id}/breakdown",
    response_model=TestBreakdownResponse,
    status_code=status.HTTP_200_OK,
)
async def get_test_breakdown(
    id: int,
    current_user: dict = Depends(get_current_user),
):
    return await get_test_breakdown_for_user(
        test_id=id,
        current_user=current_user,
    )
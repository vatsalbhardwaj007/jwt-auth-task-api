from fastapi import APIRouter, Depends, HTTPException, Path, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Task, User
from app.schemas import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["Tasks"])


def _get_owned_task_or_404(task_id: int, owner_id: int, db: Session) -> Task:
    """Fetch a task belonging to the current user, returning 404 otherwise."""
    task = db.query(Task).filter(Task.id == task_id, Task.owner_id == owner_id).first()
    if task is None:
        # Returning 404 avoids leaking whether a task ID exists for another user.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )
    return task


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task for the authenticated user",
)
def create_task(
    task_data: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    task = Task(
        title=task_data.title,
        description=task_data.description,
        completed=task_data.completed,
        owner_id=current_user.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get(
    "",
    response_model=list[TaskResponse],
    status_code=status.HTTP_200_OK,
    summary="List all tasks owned by the authenticated user",
)
def list_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Task]:
    return (
        db.query(Task)
        .filter(Task.owner_id == current_user.id)
        .order_by(Task.created_at.desc(), Task.id.desc())
        .all()
    )


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a specific task owned by the authenticated user",
)
def get_task(
    task_id: int = Path(..., ge=1, description="Positive integer task ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    return _get_owned_task_or_404(task_id=task_id, owner_id=current_user.id, db=db)


@router.put(
    "/{task_id}",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a task owned by the authenticated user",
)
def update_task(
    task_data: TaskUpdate,
    task_id: int = Path(..., ge=1, description="Positive integer task ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    task = _get_owned_task_or_404(task_id=task_id, owner_id=current_user.id, db=db)

    updates = task_data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)
    return task


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a task owned by the authenticated user",
)
def delete_task(
    task_id: int = Path(..., ge=1, description="Positive integer task ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    task = _get_owned_task_or_404(task_id=task_id, owner_id=current_user.id, db=db)
    db.delete(task)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

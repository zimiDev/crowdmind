"""
Task status management
Tracks long-running tasks (such as graph building)
"""

import json
import os
import uuid
import threading
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional
from dataclasses import dataclass, field

from ..config import Config
from ..utils.atomic_write import write_json_atomic
from ..utils.ids import is_valid_id
from ..utils.locale import t
from ..utils.logger import get_logger

logger = get_logger('socimorrow.task')


class TaskStatus(str, Enum):
    """Task status enum"""
    PENDING = "pending"          # waiting
    PROCESSING = "processing"    # in progress
    COMPLETED = "completed"      # completed
    FAILED = "failed"            # failed


@dataclass
class Task:
    """Task data class"""
    task_id: str
    task_type: str
    status: TaskStatus
    created_at: datetime
    updated_at: datetime
    progress: int = 0              # overall progress percentage 0-100
    message: str = ""              # status message
    result: Optional[Dict] = None  # task result
    error: Optional[str] = None    # error information
    metadata: Dict = field(default_factory=dict)  # extra metadata
    progress_detail: Dict = field(default_factory=dict)  # detailed progress information
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to a dict"""
        return {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "progress": self.progress,
            "message": self.message,
            "progress_detail": self.progress_detail,
            "result": self.result,
            "error": self.error,
            "metadata": self.metadata,
        }


class TaskManager:
    """
    Task manager
    Thread-safe task status management
    """
    
    _instance = None
    _lock = threading.Lock()
    # One JSON file per task, so a restart can report what became of it
    TASKS_DIR = os.path.join(Config.UPLOAD_FOLDER, 'tasks')
    
    def __new__(cls):
        """Singleton"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._tasks: Dict[str, Task] = {}
                    cls._instance._task_lock = threading.Lock()
        return cls._instance
    
    def create_task(self, task_type: str, metadata: Optional[Dict] = None) -> str:
        """
        Create a new task
        
        Args:
            task_type: task type
            metadata: extra metadata
            
        Returns:
            Task ID
        """
        self.cleanup_old_tasks()  # finished tasks expire after 24 hours
        task_id = str(uuid.uuid4())
        now = datetime.now()
        
        task = Task(
            task_id=task_id,
            task_type=task_type,
            status=TaskStatus.PENDING,
            created_at=now,
            updated_at=now,
            metadata=metadata or {}
        )
        
        with self._task_lock:
            self._tasks[task_id] = task
            self._persist(task)
        
        return task_id
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task"""
        with self._task_lock:
            task = self._tasks.get(task_id)
            if task is None and is_valid_id("task", task_id):
                task = self._load(os.path.join(self.TASKS_DIR, f"{task_id}.json"))
                if task is not None:
                    self._tasks[task_id] = task
            return task
    
    def fail_interrupted_tasks(self) -> None:
        """At startup: nothing left on disk as unfinished is still running."""
        if not os.path.isdir(self.TASKS_DIR):
            return
        with self._task_lock:
            for name in os.listdir(self.TASKS_DIR):
                task_id, ext = os.path.splitext(name)
                if ext == ".json" and task_id not in self._tasks and is_valid_id("task", task_id):
                    self._load(os.path.join(self.TASKS_DIR, name))
    
    def _persist(self, task: Task) -> None:
        try:
            os.makedirs(self.TASKS_DIR, exist_ok=True)
            write_json_atomic(
                os.path.join(self.TASKS_DIR, f"{task.task_id}.json"), task.to_dict()
            )
        except (OSError, TypeError, ValueError):
            logger.exception("Could not persist task %s", task.task_id)
    
    def _load(self, path: str) -> Optional[Task]:
        """Read a task this process did not create; unfinished means lost."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            task = Task(**{
                **data,
                "status": TaskStatus(data["status"]),
                "created_at": datetime.fromisoformat(data["created_at"]),
                "updated_at": datetime.fromisoformat(data["updated_at"]),
            })
        except (OSError, ValueError, KeyError, TypeError):
            return None
        if task.status in (TaskStatus.PENDING, TaskStatus.PROCESSING):
            task.status = TaskStatus.FAILED
            task.message = t('progress.taskFailed')
            task.error = "Backend restarted while this task was running; start it again"
            self._persist(task)
        return task
    
    def update_task(
        self,
        task_id: str,
        status: Optional[TaskStatus] = None,
        progress: Optional[int] = None,
        message: Optional[str] = None,
        result: Optional[Dict] = None,
        error: Optional[str] = None,
        progress_detail: Optional[Dict] = None
    ):
        """
        Update task status
        
        Args:
            task_id: task ID
            status: new status
            progress: progress
            message: message
            result: result
            error: error information
            progress_detail: detailed progress information
        """
        with self._task_lock:
            task = self._tasks.get(task_id)
            if task:
                task.updated_at = datetime.now()
                if status is not None:
                    task.status = status
                if progress is not None:
                    task.progress = progress
                if message is not None:
                    task.message = message
                if result is not None:
                    task.result = result
                if error is not None:
                    task.error = error
                if progress_detail is not None:
                    task.progress_detail = progress_detail
                self._persist(task)
    
    def complete_task(self, task_id: str, result: Dict):
        """Mark a task as completed"""
        self.update_task(
            task_id,
            status=TaskStatus.COMPLETED,
            progress=100,
            message=t('progress.taskComplete'),
            result=result
        )
    
    def fail_task(self, task_id: str, error: str):
        """Mark a task as failed"""
        self.update_task(
            task_id,
            status=TaskStatus.FAILED,
            message=t('progress.taskFailed'),
            error=error
        )
    
    def list_tasks(self, task_type: Optional[str] = None) -> list:
        """List tasks"""
        with self._task_lock:
            tasks = list(self._tasks.values())
            if task_type:
                tasks = [t for t in tasks if t.task_type == task_type]
            return [t.to_dict() for t in sorted(tasks, key=lambda x: x.created_at, reverse=True)]
    
    def cleanup_old_tasks(self, max_age_hours: int = 24):
        """Clean up old tasks"""
        from datetime import timedelta
        cutoff = datetime.now() - timedelta(hours=max_age_hours)
        
        with self._task_lock:
            old_ids = [
                tid for tid, task in self._tasks.items()
                if task.created_at < cutoff and task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED]
            ]
            for tid in old_ids:
                del self._tasks[tid]
            # Includes files of earlier processes that were never loaded
            try:
                for name in os.listdir(self.TASKS_DIR):
                    path = os.path.join(self.TASKS_DIR, name)
                    if (
                        os.path.splitext(name)[0] not in self._tasks
                        and os.path.getmtime(path) < cutoff.timestamp()
                    ) or os.path.splitext(name)[0] in old_ids:
                        os.remove(path)
            except OSError:
                pass


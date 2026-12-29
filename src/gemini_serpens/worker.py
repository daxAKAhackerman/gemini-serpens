import queue
from collections.abc import Callable
from dataclasses import dataclass, field
from time import sleep
from typing import Self
from uuid import UUID, uuid4

from gemini_serpens.logging import get_logger


@dataclass
class Task:
    id: UUID
    name: str
    args: tuple = field(default_factory=tuple)
    kwargs: dict = field(default_factory=dict)


STOP_TASK = Task(id=uuid4(), name="stop_worker")


class TaskRegistry:
    _registry: dict[str, Callable[..., None]]

    def __init__(self) -> None:
        """Holds a group a tasks to be registered on the server. These task can then be invoked asynchronously by the WorkerManager."""
        self._registry = {}

    def register_task(
        self, name: str
    ) -> Callable[[Callable[..., None]], Callable[..., None]]:
        """Adds a task to the task registry.

        Args:
            name: The name of the task to be used to invoke it.
        """

        def inner(func: Callable[..., None]) -> Callable[..., None]:
            self._registry[name] = func
            return func

        return inner


class WorkerManager:
    """The WorkerManager class is used to dispatch tasks to the worker threads."""

    _registry: dict[str, Callable[..., None]]
    _worker_queue: queue.Queue
    _instance: Self | None = None

    def __new__(cls) -> Self:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()

        return cls._instance

    def _init(self) -> None:
        self._registry = {}
        self._worker_queue = queue.Queue()

    def dispatch(
        self, name: str, args: tuple | None = None, kwargs: dict | None = None
    ) -> UUID | None:
        """Adds a task to the queue so that a worker thread can pick it up and run it.

        Args:
            name: The name of the task. This is what will be used to find the task to run.
            args: Optional positional arguments to pass to the task.
            kwargs: Optional keyword arguments to pass to the task.

        Returns:
            The UUID of the task, or None if it could not be dispatched.
        """
        if name not in self._registry:
            get_logger().error(
                f"Could not enqueue task with name '{name}' because no such name is registered. Did you call 'register_task' before dispatching?"
            )
            return

        task = Task(id=uuid4(), name=name, args=args or (), kwargs=kwargs or {})
        self._worker_queue.put(item=task, block=False)
        return task.id

    def _run(self, poll_interval: int = 1) -> None:
        while True:
            try:
                task: Task = self._worker_queue.get(block=False)
            except queue.Empty:
                sleep(poll_interval)
                continue

            if task is STOP_TASK:
                return

            if task.name not in self._registry:
                get_logger().error(
                    f"Could not run task with name '{task.name}' because no such name is registered. Did you call 'register_task' before dispatching?"
                )
                continue

            try:
                self._registry[task.name](*task.args, **task.kwargs)
            except Exception as e:  # noqa: BLE001
                get_logger().error(
                    f"Got an error while running task {task.id} ({task.name}): {e}"
                )

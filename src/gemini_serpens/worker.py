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


@dataclass
class TaskRegistry:
    registry: dict[str, Callable[..., None]] = field(default_factory=dict)

    def register_task(
        self, name: str
    ) -> Callable[[Callable[..., None]], Callable[..., None]]:

        def inner(func: Callable[..., None]) -> Callable[..., None]:
            self.registry[name] = func
            return func

        return inner


@dataclass
class WorkerManager:
    registry: dict[str, Callable[..., None]] = field(default_factory=dict)
    worker_queue: queue.Queue = field(default_factory=queue.Queue)
    _instance: Self | None = None

    def __new__(cls) -> Self:
        if cls._instance is None:
            cls._instance = super().__new__(cls)

        return cls._instance

    def dispatch(
        self, name: str, args: tuple | None = None, kwargs: dict | None = None
    ) -> UUID | None:
        if name not in self.registry:
            get_logger().error(
                f"Could not enqueue task with name '{name}' because no such name is registered. Did you call 'register_task' before dispatching?"
            )
            return

        task = Task(id=uuid4(), name=name, args=args or (), kwargs=kwargs or {})
        self.worker_queue.put(item=task, block=False)
        return task.id

    def _run(self, poll_interval: int = 1) -> None:
        while True:
            try:
                task: Task = self.worker_queue.get(block=False)
            except queue.Empty:
                sleep(poll_interval)
                continue

            if task is STOP_TASK:
                return

            if task.name not in self.registry:
                get_logger().error(
                    f"Could not run task with name '{task.name}' because no such name is registered. Did you call 'register_task' before dispatching?"
                )
                continue

            try:
                self.registry[task.name](*task.args, **task.kwargs)
            except Exception as e:  # noqa: BLE001
                get_logger().error(
                    f"Got an error while running task {task.id} ({task.name}): {e}"
                )

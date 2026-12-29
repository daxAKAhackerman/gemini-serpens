import time

from gemini_serpens import Router, WorkerManager
from gemini_serpens.gemtext import Gemtext
from gemini_serpens.response import SuccessResponse
from gemini_serpens.worker import TaskRegistry

router = Router()
task_registry = TaskRegistry()
worker_manager = WorkerManager()


@task_registry.register_task("compute")
def compute(*args: tuple, **kwargs: dict) -> None:
    print("Running long task...")
    print(f"Got {args} and {kwargs}")
    time.sleep(5)
    print("Done running long task!")


@router.add("task")
def run_task():
    worker_manager.dispatch("compute")
    return SuccessResponse(body=Gemtext().add_text("Submitted task"))

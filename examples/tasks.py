import time

from gemini_serpens import TaskRegistry

task_registry = TaskRegistry()


# Tasks are functions that can be invoked asynchronously by endpoints
# It allows to run code that the user should not wait for (such as crawling jobs for example)
# Have a look at endpoints/example_worker.py to see how to invoke it
@task_registry.register_task("compute")
def compute(*args: tuple, **kwargs: dict) -> None:
    print("Running long task...")
    print(f"Got {args} and {kwargs}")
    time.sleep(5)
    print("Done running long task!")

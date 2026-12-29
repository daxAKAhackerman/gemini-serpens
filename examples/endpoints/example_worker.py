from gemini_serpens import Router, WorkerManager
from gemini_serpens.gemtext import Gemtext
from gemini_serpens.response import SuccessResponse, TemporaryFailureResponse

router = Router()

# The worker manager is a singleton, so you will always get the same instance
worker_manager = WorkerManager()


# If you have long running tasks that are not suited to run synchronously in a request,
# you can offload the job to a worker thread. In this case, the "compute" task is defined in tasks.py
# It can then be dispatched using the worker_manager
# In this example, the "compute" task will run asynchronously, allowing us to return
# a response immediately to the user.
@router.add("dowork")
def run_task():
    task_id = worker_manager.dispatch(
        name="compute",
        args=("my positional argument",),
        kwargs={"my": "keyed_argument"},
    )
    if task_id is None:
        return TemporaryFailureResponse(error_msg="Could not submit task")
    return SuccessResponse(body=Gemtext().add_text(text="Submitted task"))

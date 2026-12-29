import logging

from endpoints.example_endpoints import router as example_router
from endpoints.example_vhost import router as vhost_router
from endpoints.example_worker import router as tasks_router
from tasks import task_registry

from gemini_serpens import SerpensServer

# Create the server instance
# certificate_path and key_path default to serpens.crt and serpens.key
# IP defaults to 127.0.0.1 and port to 1965
# Log level defaults to INFO, so set to DEBUG if you want a log of every request
# worker_count specifies the number of worker threads to start (if any tasks are registered). Defaults to 1.
# worker_polling_rate sets how long worker threads sleep when there is no work in the queue, in seconds. Defaults to 1.
serpens_server = SerpensServer(
    certificate_path="example.crt",
    key_path="example.key",
    ip="0.0.0.0",
    log_level=logging.DEBUG,
    worker_count=2,
    worker_polling_rate=5,
)

# Then create your routers and endpoints
# See files in ./endpoints/ for a bunch of examples

# Once you're done with creating your endpoints, mount the routers onto the app
# You can optionally specify a "path" argument if you want to mount the content of the router
# to a common path prefix (like mounting all administrative endpoints to "admin/...")

serpens_server.mount(router=example_router)
serpens_server.mount(router=tasks_router, path="tasks")

# If you want to serve different content based on the hostname that was requested (virtual hosting),
# add the vhost with "add_vhost". Then, mount a router on it.
# In this example, the endpoints registered on the vhost_router will only be accessible through the hostname
# "127.0.0.1", not through any other such as "localhost".
serpens_server.add_vhost("127.0.0.1")
serpens_server.mount(router=vhost_router, vhost="127.0.0.1")

# To be able to dispatch asynchronous tasks via worker threads, they need to be registered
serpens_server.register_tasks(task_registry=task_registry)

# Run the server!
serpens_server.run()

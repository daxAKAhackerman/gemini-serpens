import logging
from datetime import datetime
from typing import Annotated

from serpens.gemsub import Gemsub, GemsubEntry
from serpens.gemtext import Gemtext, HeadingLevel
from serpens.request import ClientTLSCertificate, HashingAlgorithm, UserInput
from serpens.response import (
    ClientCertificateResponse,
    ClientCertificateStatusCode,
    GeminiException,
    InputResponse,
    InputStatusCode,
    Mimetype,
    PermanentFailureResponse,
    PermanentFailureStatusCode,
    RedirectionResponse,
    RedirectionStatusCode,
    RobotsTxtEntry,
    SuccessResponse,
    SuccessStatusCode,
    TemporaryFailureResponse,
    TemporaryFailureStatusCode,
    VirtualUserAgent,
)
from serpens.route import Router
from serpens.server import SerpensServer

# Create the server instance
# certificate_path and key_path default to serpens.crt and serpens.key, relative to this file
# IP defaults to 127.0.0.1 and port to 1965
# Log level defaults to INFO, so set to DEBUG if you want a log of every request and response
serpens_server = SerpensServer(
    certificate_path="example.crt",
    key_path="example.key",
    ip="0.0.0.0",
    port=1965,
    log_level=logging.DEBUG,
)

# Then create a router
router = Router()

# Add your endpoints


# The parameter passed to "add" defines the URL path
# This is the simplest example, returning a static body
# A success response has a default code of 20 and a mimetype of text/gemini, and body is mandatory
@router.add("success-example")
def success_example_1():
    return SuccessResponse(
        body=Gemtext().add_text("Hello from Gemini!").render(),
        code=SuccessStatusCode.SUCCESS,
        mimetype=Mimetype(
            type="text",
            subtype="gemini",
            parameters={"lang": ["en"], "charset": ["utf-8"]},
        ),
    )


# An input response has a default code of 10, and prompt is mandatory
@router.add("input-example")
def input_example_1():
    return InputResponse(prompt="Give me data", code=InputStatusCode.BASIC_INPUT)


# A redirection response has a default code of 30, and uri_reference is mandatory
# As per spec, URI can be absolute or relative, and parameters are stripped
@router.add("redirection-example")
def redirection_example1():
    return RedirectionResponse(
        uri_reference="/some/path", code=RedirectionStatusCode.TEMPORARY_REDIRECTION
    )


# A temporary failure response has a default code of 40, and error_msg is optional
@router.add("temp-failure-example")
def temp_failure_example1():
    return TemporaryFailureResponse(
        code=TemporaryFailureStatusCode.UNSPECIFIED, error_msg="ohno"
    )


# A permanent failure response has a default code of 50, and error_msg is optional
@router.add("perm-failure-example")
def perm_failure_example1():
    return PermanentFailureResponse(
        code=PermanentFailureStatusCode.GENERAL, error_msg="ohno"
    )


# A client certificate response has a default code of 60, and error_msg is optional
@router.add("client-cert-example")
def client_cert_example1():
    return ClientCertificateResponse(
        code=ClientCertificateStatusCode.REQUIRED, error_msg="ohno"
    )


# Accessing user input can be done by adding a parameter typed with "UserInput"
# Making it required will send an InputResponse if it is missing
# You can use the bare type to use a generic prompt, or an annotated type to customize the prompt
@router.add("input-required")
def input_response_example2(my_input: Annotated[UserInput, "My cool custom prompt"]):
    return SuccessResponse(body=f"my_input is defined for sure: {my_input.data}")


# Making it optional will not prompt the user when missing
@router.add("input-optional")
def input_response_example3(my_input: UserInput | None = None):
    if not my_input:
        return InputResponse(prompt="Input was missing, please provide")
    return SuccessResponse(body=f"Thanks for the input: {my_input.data}")


# Client certificates work the same way. Simply add a parameter typed with "ClientTLSCertificate"
# Making it required will send a ClientCertificateResponse if it is missing, and making it optinal will not
# The raw X509 object can be accessed using the .certificate property, but you can also use the
# few convenience attributes and methods if you want
@router.add("client-cert-required")
def client_cert_example2(my_cert: ClientTLSCertificate):
    cert_info = [
        my_cert.common_name,
        str(my_cert.not_after),
        str(my_cert.not_before),
        my_cert.signature_algorithm,
        my_cert.email_address,
        my_cert.user_id,
        my_cert.domain,
        my_cert.organization,
        my_cert.country,
        my_cert.get_fingerprint(HashingAlgorithm.SHA512),
    ]
    cert_info = [i for i in cert_info if i]

    return SuccessResponse(Gemtext().add_list(cert_info).render())


# Raising a GeminiException is another way to return a permanent failure response
# As with the response class, parameters are optional
# This is handy for returning errors without having to bubble up a return code yourself
@router.add("raising-exception")
def perm_failure_example2():
    raise GeminiException(code=PermanentFailureStatusCode.GENERAL, error_msg="ohno")


# Single static files can be returned using the "add_static_file" method
# If the mimetype is not specified, it will be infered from the extension
# If it still cannot be determined, it will fallback to text/gemini
router.add_static_file(
    "static-file",
    file_path="my_file.gmi",
    mimetype=Mimetype(type="text", subtype="gemini", parameters={"lang": ["en"]}),
)

# Static files can be served from a static directory using the "add_static_directory" medhod
# However, if you plan to make a "static only" capsule using exclusively this method, I would
# recommend instead to look for a framework that is optimized for serving static content
# You can pass "mimetype" to override the mimetype of all files served by this path
# If a directory is requested, Serpens will look for index.gmi or index.gemini in the requested folder
router.add_static_directory("static-directory", dir_path="folder")

# You could use add_static_file to return a robots.txt file, but since it is
# defined in the companion specs, you can also use add_robots_txt
router.add_robots_txt(
    [RobotsTxtEntry(user_agent=VirtualUserAgent.WEB_PROXY, paths=["/"])]
)


# Serpens includes a simple gemtext generator
# Text elements will be joined with two newlines by default
# You can change the number of newlines when calling the render method
@router.add("gemtext-generator")
def gemtext_generator():
    gemtext = (
        Gemtext()
        .add_heading(level=HeadingLevel.HEADING, text="My awesome Gemini page")
        .add_text(text="Yeah so this is text.")
        .add_link(url="gemini://geminiprotocol.net", label="Here's a link to the doc")
        .add_list(items=["lists", "are", "pretty", "nifty"])
        .add_quote(text="Don't quote me on that.")
        .add_pre_formatted_text(
            text="""       ▌▌
       ▓▓▀
   ▄▄▄▀▀▀▀▄▄▄
  █   ─  ─   █
 █    ▄  ▄    █
█     ▀  ▀     █
█      ──      █
█              █
 █▄▄▄▄▄▄▄▄▄▄▄▄█ """,
            alt_text="Is this a Tamagonion?",
        )
    )
    return SuccessResponse(body=gemtext.render(number_of_newlines=2))


# You can also create gemsub pages dynamically
# Entries are sorted so that the latest post is at the top
# Only the gemsub subtitle is optional, as per spec
@router.add("gemsub-example")
def gemsub_example():
    gemsub_entries = [
        GemsubEntry(
            title="My first gemlog post!",
            link="first.gmi",
            updated=datetime.strptime("2026-12-10", "%Y-%m-%d"),
        ),
        GemsubEntry(
            title="My second gemlog post!",
            link="second.gmi",
            updated=datetime.strptime("2026-12-11", "%Y-%m-%d"),
        ),
    ]
    gemsub = Gemsub(
        title="My gemlog", subtitle="Hey, that's pretty good", entries=gemsub_entries
    )
    return SuccessResponse(body=gemsub.render())


# Mount the router to the app
# "path" is optional, but can be specified to prefix all paths on a router
serpens_server.mount(router, path="")

# Run the server!
serpens_server.run()

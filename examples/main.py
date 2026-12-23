import logging
from datetime import datetime
from typing import Annotated

from gemini_serpens.gemsub import Gemsub, GemsubEntry
from gemini_serpens.gemtext import Gemtext, HeadingLevel
from gemini_serpens.mimes import Mimetype
from gemini_serpens.request import ClientTLSCertificate, SensitiveUserInput, UserInput
from gemini_serpens.response import (
    GeminiException,
    InputResponse,
    InputStatusCode,
    PermanentFailureResponse,
    PermanentFailureStatusCode,
    RedirectionResponse,
    RedirectionStatusCode,
    SuccessResponse,
    TemporaryFailureResponse,
    TemporaryFailureStatusCode,
)
from gemini_serpens.robots import RobotsTxt, RobotsTxtStatement, VirtualUserAgent
from gemini_serpens.route import Router
from gemini_serpens.server import SerpensServer

# Create the server instance
# certificate_path and key_path default to serpens.crt and serpens.key, relative to this file
# IP defaults to 127.0.0.1 and port to 1965
# Log level defaults to INFO, so set to DEBUG if you want a log of every request
serpens_server = SerpensServer(
    certificate_path="example.crt",
    key_path="example.key",
    ip="0.0.0.0",
    log_level=logging.DEBUG,
)

# Then create one or more routers.
# Use them to logically group parts of you application.
router = Router()

# Add your endpoints


# The parameter passed to "add" defines the URL path
# This is the simplest example, returning a static body
# A success response has a default code of 20 and a mimetype of text/gemini, and body is mandatory
# A more detailed example of the gemtext generator is given further down
@router.add("success")
def success():
    return SuccessResponse(
        body=Gemtext().add_text(text="Hello from Gemini!"),
        mimetype=Mimetype(
            type="text",
            subtype="gemini",
            parameters={"lang": ["en"]},
        ),
    )


# Accessing user input can be done by adding a parameter typed with "UserInput" or "SensitiveUserInput"
# Making it required will send an InputResponse if it is missing
# You can use the bare type to use a generic prompt, or an annotated type to customize the prompt
@router.add("input-required")
def input_required(my_input: Annotated[UserInput, "My cool custom prompt"]):
    return SuccessResponse(body=f"my_input is defined for sure: {my_input.data}")


# Making it optional will not prompt the user when missing
@router.add("input-optional")
def input_optional(my_input: SensitiveUserInput | None = None):
    if not my_input:
        return InputResponse(
            prompt="Input was missing, please provide it:",
            code=InputStatusCode.SENSITIVE_INPUT,
        )
    return SuccessResponse(body=f"Thanks for the input: {my_input.data}")


# A redirection response has a default code of 30, and uri_reference is mandatory
# As per spec, URI can be absolute or relative, and parameters and fragments are stripped
@router.add("redirection")
def redirection():
    return RedirectionResponse(
        uri_reference="gemini://geminiprotocol.net",
        code=RedirectionStatusCode.PERMANENT_REDIRECTION,
    )


# A temporary failure response has a default code of 40, and error_msg is optional
@router.add("temp-failure")
def temp_failure():
    return TemporaryFailureResponse(
        error_msg="ohno", code=TemporaryFailureStatusCode.SLOW_DOWN
    )


# A permanent failure response has a default code of 50, and error_msg is optional
@router.add("perm-failure")
def perm_failure():
    return PermanentFailureResponse(
        error_msg="ohno", code=PermanentFailureStatusCode.BAD_REQUEST
    )


# Client certificates work the same way as user input. Simply add a parameter typed with "ClientTLSCertificate"
# Making it required will send a ClientCertificateResponse if it is missing, and making it optional will not
# The raw X509 object can be accessed using the .certificate property, but you can also use the
# few convenience attributes and methods if you want
@router.add("client-cert-required")
def client_cert_required(
    my_cert: Annotated[ClientTLSCertificate, "My custom error message"],
):
    cert_info = [
        my_cert.common_name,
        str(my_cert.not_after),
        str(my_cert.not_before),
        my_cert.fingerprint,
    ]

    return SuccessResponse(body=Gemtext().add_list(cert_info))


# Raising a GeminiException is another way to return a permanent failure response
# As with the response class, parameters are optional
# This is handy for returning errors without having to bubble up a return code yourself
@router.add("exception")
def exception():
    raise GeminiException(code=PermanentFailureStatusCode.GONE, error_msg="ohno")


# Single static files can be returned using the "add_static" method by itself
# If the mimetype is not specified, it will be infered from the extension
# If it still cannot be determined, it will fallback to text/gemini
router.add_static(
    "",  # This mounts the route at the root of the application
    path="index.gmi",
    mimetype=Mimetype(type="text", subtype="gemini", parameters={"lang": ["en"]}),
)

# Static files can be served from a static directory using the same medhod
# You can pass "mimetype" to override the mimetype of all files served by this path
# If you don't provide it, the behavior is the same as the example above
# If a directory is requested, Serpens will look for index.gmi or index.gemini in the requested folder
router.add_static("directory", path="static")


# A simple robots.txt builder allows to generate a valid file
# Mimetype will automatically be set to text/plain, as per spec
@router.add("robots.txt")
def robots():
    robots_txt = RobotsTxt(
        statements=[
            RobotsTxtStatement(user_agent=VirtualUserAgent.WEB_PROXY, paths=["/"])
        ]
    )
    return SuccessResponse(body=robots_txt)


# Serpens includes a simple gemtext generator
# Text elements will be joined with two newlines by default
# You can change the number of newlines when calling the render method yourself instead of directly
# passing the Gemtext object to the body of the success response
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
    return SuccessResponse(body=gemtext.render(number_of_newlines=1))


# You can also create gemsub pages dynamically
# Entries are sorted so that the latest post is at the top
# Only the gemsub subtitle is optional, as per spec
@router.add("gemsub")
def gemsub():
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
    return SuccessResponse(body=gemsub)


# Once you're done with creating your endpoints, mount the router onto the app
# You can optionally specify a "path" argument if you want to mount the content of the router
# to a common path prefix (like mounting all administrative endpoints to "admin/...")
serpens_server.mount(router)

# Run the server!
serpens_server.run()

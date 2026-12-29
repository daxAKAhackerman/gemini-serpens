from gemini_serpens import Router
from gemini_serpens.gemtext import Gemtext, HeadingLevel
from gemini_serpens.request import Hostname
from gemini_serpens.response import SuccessResponse

router = Router()


# This is an endpoint like any other, but the way that it will be mounted on the router
# in main.py will differ to make it available only when requested through the hostname "127.0.0.1"
# To access the hostname that was requested, simply add an argument that is typed with "Hostname"
@router.add("vhost")
def other(hostname: Hostname):
    return SuccessResponse(
        body=Gemtext()
        .add_heading(
            level=HeadingLevel.SUB_SUBHEADING,
            text="This will only be available when requested through 127.0.0.1",
        )
        .add_text(text=f"And would you look at that, the hostname is {hostname.name}")
    )

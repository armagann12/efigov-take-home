"""
Effigov voice agent: greets, collects the caller's name and phone number, then asks
whether they want to create a new case or update an existing one.
Cartesia handles STT + TTS. Google Gemini handles the LLM.

Run:
    python agent.py console
"""

import os
import logging
import asyncio

import requests
from dotenv import load_dotenv

from livekit.agents import Agent, AgentSession, JobContext, RunContext, WorkerOptions, cli, function_tool
from livekit.plugins import cartesia, google, silero

load_dotenv()
logger = logging.getLogger("effigov-agent")
logging.basicConfig(level=logging.INFO)
API_BASE_URL = os.getenv("EFFIGOV_API_BASE_URL", "http://localhost:8000")

GREETING = "Welcome to Effigov. May I learn your name?"
ASK_PHONE_NUMBER = "Thank you. May I learn your phone number?"
ASK_CREATE_OR_UPDATE = (
    "I found your existing cases. Would you like to create a new case or update an existing one?"
)
ASK_CASE_NAME = "Let's create your case. Can you provide a name for your case?"
ASK_DESCRIPTION = "Please provide a description."
CASE_CREATED = "Thank you your case has been created. Case ID: {case_id}. Have a good day."
CASE_UPDATED = "Thanks I added additional description for case {case_id}. Have a great day."
CASE_UPDATE_DETAILS = (
    "Case ID {case_id}, case name {case_name}, please tell me additional details you want to add for this case."
)

GENERIC_CASE_NAMES = {
    "case",
    "new case",
    "create case",
    "create a case",
    "create new case",
    "create a new case",
}


def api_request(method: str, path: str, **kwargs) -> dict:
    response = requests.request(method, f"{API_BASE_URL}{path}", timeout=10, **kwargs)
    response.raise_for_status()
    return response.json()


def is_generic_case_name(case_name: str) -> bool:
    return case_name.strip().lower() in GENERIC_CASE_NAMES


async def stop_application_after_goodbye(context: RunContext) -> None:
    await asyncio.sleep(8)
    context.session.shutdown(drain=True)
    os._exit(0)


class EffigovAgent(Agent):
    def __init__(self) -> None:
        self.user: dict | None = None
        self.conversation: list[dict] = []
        super().__init__(
            instructions=(
                "You are the Effigov voice assistant. Start the conversation by "
                f"saying exactly: '{GREETING}' "
                f"As soon as the caller gives their name, say exactly: '{ASK_PHONE_NUMBER}' "
                "As soon as the caller gives their phone number, call lookup_user with "
                "the name and phone number exactly as provided. lookup_user must look up "
                "the caller using only the phone number; the name is only used when a new "
                "user needs to be created or a placeholder name can be replaced. If "
                "lookup_user says the user has cases, "
                f"say exactly: '{ASK_CREATE_OR_UPDATE}' If "
                "lookup_user says the user has no cases, say exactly: "
                f"'Welcome to Effigov. {ASK_CASE_NAME}' If the caller chooses to create a new case, "
                f"do not call create_case yet. First say exactly: '{ASK_CASE_NAME}' After the "
                "caller gives a specific case name, ask exactly: 'Please provide "
                "a description.' Only call create_case after the caller has "
                "provided both a specific case name and a description. Then say: "
                "'Thank you your case has been created. Case ID: <caseID>. Have a "
                "good day.' Do not ask any follow-up questions after that. If the "
                "caller chooses to update an existing case, ask for the case "
                "number. "
                "Call get_case. If it does not exist, say it does not exist and "
                "stop. If it exists, say exactly: 'Case ID <caseID>, case name "
                "<case name>, please tell me additional details you want to add "
                "for this case.' Then wait for the caller to answer with the "
                "additional details. Do not call update_case until the caller has "
                "provided those details in a new message. After the caller gives "
                "the additional details, call update_case and say: 'Thanks I added "
                "additional description for case <caseID>. Have a great day.' Do "
                "not ask any follow-up questions after that."
            )
        )

    def remember(self, speaker: str, text: str) -> None:
        self.conversation.append({"speaker": speaker, "text": text})

    def finish_after_goodbye(self, context: RunContext) -> None:
        asyncio.create_task(stop_application_after_goodbye(context))

    @function_tool()
    async def lookup_user(self, context: RunContext, name: str, phone_number: str) -> str:
        """Look up the caller by phone number, creating them with name and phone number if needed.

        Args:
            name: The name the caller gave.
            phone_number: The phone number the caller gave.
        """
        data = api_request("POST", "/users/lookup", json={"name": name, "phone_number": phone_number})
        user = data["user"]
        self.user = user
        self.conversation = [
            {"speaker": "agent", "text": GREETING},
            {"speaker": "caller", "text": name},
            {"speaker": "agent", "text": ASK_PHONE_NUMBER},
            {"speaker": "caller", "text": phone_number},
        ]
        logger.info("Looked up user: %s", user)
        if data["has_cases"]:
            return (
                f"User with phone number {user['phone_number']} exists and has case IDs: {user['cases']}. "
                "Ask whether they want to create a new case or update an existing one."
            )
        return f"User with phone number {user['phone_number']} is new or has no existing cases."

    @function_tool()
    async def create_case(self, context: RunContext, case_name: str, description: str) -> str:
        """Create a case after collecting caller phone number, case name, and description.

        Args:
            case_name: The name/title of the case.
            description: The first case description.
        """
        if not self.user:
            return GREETING

        cleaned_case_name = case_name.strip()
        cleaned_description = description.strip()
        if not cleaned_case_name or is_generic_case_name(cleaned_case_name):
            return ASK_CASE_NAME
        if not cleaned_description:
            return ASK_DESCRIPTION

        case = api_request(
            "POST",
            "/cases",
            json={
                "user_name": self.user["name"],
                "case_name": cleaned_case_name,
                "description": cleaned_description,
                "phone_number": self.user["phone_number"],
            },
        )
        user_id = self.user["userID"] if self.user else case["userID"]
        conversation = [
            *self.conversation,
            {"speaker": "agent", "text": ASK_CASE_NAME},
            {"speaker": "caller", "text": cleaned_case_name},
            {"speaker": "agent", "text": ASK_DESCRIPTION},
            {"speaker": "caller", "text": cleaned_description},
            {"speaker": "agent", "text": CASE_CREATED.format(case_id=case["caseID"])},
        ]
        api_request(
            "POST",
            "/conversations",
            json={"userID": user_id, "conversation": conversation, "action": "Create New Case"},
        )
        logger.info("Created case: %s", case)
        self.finish_after_goodbye(context)
        return CASE_CREATED.format(case_id=case["caseID"])

    @function_tool()
    async def get_case(self, context: RunContext, case_id: int) -> str:
        """Check whether a case exists before updating it.

        Args:
            case_id: The case number the caller provided.
        """
        try:
            case = api_request("GET", f"/cases/{case_id}")
        except requests.HTTPError as exc:
            if exc.response.status_code == 404:
                self.finish_after_goodbye(context)
                return "Case does not exist."
            raise
        self.remember("caller", f"Case ID {case_id}")
        self.remember(
            "agent",
            CASE_UPDATE_DETAILS.format(case_id=case["caseID"], case_name=case["name"]),
        )
        return f"Case exists. caseID: {case['caseID']}. case name: {case['name']}."

    @function_tool()
    async def update_case(self, context: RunContext, case_id: int, description: str) -> str:
        """Add another description entry to an existing case.

        Args:
            case_id: The case number to update.
            description: Additional details to append to the case.
        """
        case = api_request("PATCH", f"/cases/{case_id}", json={"description": description})
        conversation = [
            *self.conversation,
            {"speaker": "caller", "text": description},
            {"speaker": "agent", "text": CASE_UPDATED.format(case_id=case["caseID"])},
        ]
        api_request(
            "POST",
            "/conversations",
            json={"userID": case["userID"], "conversation": conversation, "action": "Update Existing Case"},
        )
        logger.info("Updated case: %s", case)
        self.finish_after_goodbye(context)
        return CASE_UPDATED.format(case_id=case["caseID"])



async def entrypoint(ctx: JobContext):
    await ctx.connect()

    session = AgentSession(
        vad=silero.VAD.load(),
        stt=cartesia.STT(model="ink-whisper"),
        llm=google.LLM(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            api_key=os.environ["GOOGLE_API_KEY"],
        ),
        tts=cartesia.TTS(model="sonic-2", voice="db6b0ed5-d5d3-463d-ae85-518a07d3c2b4"),
    )

    await session.start(agent=EffigovAgent(), room=ctx.room)
    await session.generate_reply(
        instructions=f"Say the exact greeting: {GREETING}"
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))

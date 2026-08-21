"""
Effigov voice agent: greets, collects the caller's name and phone number, then asks
how it can help with a new or existing case.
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
ASK_HELP = "How can I help you today?"
ASK_CASE_NUMBER = "Please provide your case number."
DEFAULT_CASE_NAME = "New request"
CASE_CREATED = "Thank you your case has been created. Case ID: {case_id}. Have a good day."
CASE_STATUS = "Case ID {case_id} is currently {status}. Have a good day."


def api_request(method: str, path: str, **kwargs) -> dict:
    response = requests.request(method, f"{API_BASE_URL}{path}", timeout=10, **kwargs)
    response.raise_for_status()
    return response.json()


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
                "user needs to be created or a placeholder name can be replaced. "
                f"After lookup_user succeeds, always say exactly: '{ASK_HELP}' "
                "If the caller describes a new problem, call create_case. Use a very short, "
                f"generic case name like '{DEFAULT_CASE_NAME}', and summarize the caller's "
                "problem clearly in the description. Do not ask for a case name or more "
                "details unless the problem is too vague to summarize. After create_case, "
                "say: 'Thank you your case has been created. Case ID: <caseID>. Have a "
                "good day.' Do not ask follow-up questions after that. If the caller asks "
                f"about an existing problem or existing case, say exactly: '{ASK_CASE_NUMBER}' "
                "Then wait for the caller to provide the case number. Call get_case with "
                "that number. If the case does not exist, say it does not exist and stop. "
                "If it exists, tell them the case status and stop. Do not update existing "
                "cases in this flow."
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
                "Ask how you can help today."
            )
        return f"User with phone number {user['phone_number']} is new or has no existing cases. Ask how you can help today."

    @function_tool()
    async def create_case(self, context: RunContext, case_name: str, description: str, original_request: str) -> str:
        """Create a new case from the caller's problem.

        Args:
            case_name: A very short generic case title, such as "New request".
            description: A concise summary of the caller's problem.
            original_request: The caller's original explanation of the problem.
        """
        if not self.user:
            return GREETING

        cleaned_case_name = case_name.strip() or DEFAULT_CASE_NAME
        cleaned_description = description.strip()
        if not cleaned_description:
            return ASK_HELP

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
            {"speaker": "agent", "text": ASK_HELP},
            {"speaker": "caller", "text": original_request.strip() or cleaned_description},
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
        """Check whether a case exists and report its status.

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
        status_message = CASE_STATUS.format(case_id=case["caseID"], status=case["status"])
        self.remember("caller", f"Case ID {case_id}")
        self.remember("agent", status_message)
        conversation = [
            *self.conversation
        ]
        api_request(
            "POST",
            "/conversations",
            json={"userID": case["userID"], "conversation": conversation, "action": "Check Case Status"},
        )
        logger.info("Checked case status: %s", case)
        self.finish_after_goodbye(context)
        return status_message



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

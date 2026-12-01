"""Calls one ADK agent and returns its final text.

This is the only place where the runners touch a real model. Every call uses a
brand-new session, so agents never share conversation history: each one only sees the
prompt and the session state it is given.
"""

from __future__ import annotations

import asyncio

from google.adk.agents.llm_agent import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types

from . import cassette
from .retry import call_with_retries

APP_NAME = "factory_app"
USER_ID = "factory"


def make_agent_fn(agent: LlmAgent):
    """Wrap an ADK agent as ``fn(prompt, session_state) -> text``.

    The real call retries on 429/503. It is wrapped by ``cassette.wrap_agent``, so by default
    it is refused until ``FACTORY_ALLOW_LIVE=1`` (Gemini costs money), and it can also record
    its answers or replay recorded ones for free (``FACTORY_AGENT_MODE``).
    """

    def live(prompt: str, state: dict) -> str:
        return call_with_retries(lambda: asyncio.run(_ask_once(agent, prompt, state)))

    return cassette.wrap_agent(agent.name, live, model=str(agent.model))


async def _ask_once(agent: LlmAgent, prompt: str, state: dict) -> str:
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(
        app_name=APP_NAME, user_id=USER_ID, state=state
    )
    message = types.Content(role="user", parts=[types.Part(text=prompt)])

    final_text = ""
    async for event in runner.run_async(
        user_id=USER_ID, session_id=session.id, new_message=message
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_text = "".join(part.text or "" for part in event.content.parts)
    return final_text

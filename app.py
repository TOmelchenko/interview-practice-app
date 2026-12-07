"""Streamlit UI for the interview practice app. Run: uv run streamlit run app.py"""

import streamlit as st

from interview_app import catalog, config, dictation, guard, llm_client, output_guard, pricing, prompts
from interview_app.llm_client import ChatSettings, LLMError

st.set_page_config(page_title="Interview Practice", page_icon="🎯")
# Streamlit has no setting to hide only "Record screen" from the menu.
# The test ID comes from Streamlit 1.68; check it after an upgrade.
st.html('<style>[data-testid="stMainMenuItem-recordScreencast"] { display: none; }</style>')

# Each chat message is a dict:
#   role:    "user" or "assistant"
#   content: raw text (never the wrapped template)
#   show:    shown in the chat
#   send:    sent to the LLM as history
#   kind:    "text", "warning", or "error"
#   charges: prices of the requests behind an answer (pricing.Charge list; empty for other messages)


def message(
    role: str, content: str, show: bool = True, send: bool = True, kind: str = "text", charges: list | None = None
) -> dict:
    return {"role": role, "content": content, "show": show, "send": send, "kind": kind, "charges": charges or []}


def init_state() -> None:
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("interview_started", False)
    st.session_state.setdefault("selection_key", None)
    st.session_state.setdefault("dictation_draft", None)  # text for the chat box on the next run
    st.session_state.setdefault("dictation_notice", None)  # warning shown once above the chat box
    st.session_state.setdefault("charges", [])  # prices of all requests of the current interview


def reset_interview() -> None:
    st.session_state.messages = []
    st.session_state.interview_started = False
    st.session_state.dictation_draft = None
    st.session_state.dictation_notice = None
    st.session_state.charges = []


def on_role_change() -> None:
    st.session_state.technologies = []


def render(msg: dict) -> None:
    with st.chat_message(msg["role"]):
        if msg["kind"] == "warning":
            st.warning(msg["content"])
        elif msg["kind"] == "error":
            st.error(msg["content"])
        elif msg["role"] == "user":
            st.text(msg["content"])  # no Markdown, no HTML
        else:
            st.markdown(msg["content"])  # Streamlit escapes HTML here by default
        if msg["charges"]:
            st.caption(pricing.answer_caption(msg["charges"]))


def ask_llm(
    role: str, technologies: list[str], level: str, user_text: str | None
) -> tuple[str, list[pricing.Charge]]:
    """Send the conversation to the LLM. Return the text to show and the request prices. Raise LLMError on failure."""
    history = [m for m in st.session_state.messages if m["send"]]
    messages = prompts.build_messages(
        config.PROMPT_TECHNIQUE, role, technologies, level, history, user_text
    )
    result = llm_client.get_completion(messages, ChatSettings(config.MODEL, config.TEMPERATURE))
    charges = [pricing.chat_charge(pricing.ANSWER, config.MODEL, result.usage)]
    answer = prompts.strip_analysis(result.text)
    if not answer:
        raise LLMError("The model returned an empty answer. Please try again.")
    check = output_guard.check_answer(answer, messages[0]["content"], role, technologies)
    if check.guard_usage:
        charges.append(pricing.chat_charge(pricing.CHECK, config.GUARD_MODEL, check.guard_usage))
    return (answer if check.ok else output_guard.SAFE_MESSAGE), charges


def start_interview(role: str, technologies: list[str], level: str) -> None:
    start = message("user", prompts.START_PROMPT, show=False)
    st.session_state.messages = [start]
    with st.spinner("The interviewer prepares the first question..."):
        try:
            answer, charges = ask_llm(role, technologies, level, None)
        except LLMError as error:
            st.session_state.messages = []
            st.error(str(error))
            return
    st.session_state.messages.append(message("assistant", answer, charges=charges))
    st.session_state.charges += charges
    st.session_state.interview_started = True
    st.rerun()


def handle_user_message(text: str, role: str, technologies: list[str], level: str) -> None:
    user_msg = message("user", text)
    render(user_msg)

    result = guard.validate_input(text)
    if not result.ok:
        user_msg["send"] = False
        reply = message("assistant", result.reason, send=False, kind="warning")
    else:
        with st.chat_message("assistant"):
            with st.spinner("The interviewer is thinking..."):
                try:
                    answer, charges = ask_llm(role, technologies, level, text)
                except LLMError as error:
                    user_msg["send"] = False
                    reply = message("assistant", str(error), send=False, kind="error")
                else:
                    reply = message("assistant", answer, charges=charges)

    st.session_state.messages += [user_msg, reply]
    st.session_state.charges += reply["charges"]
    st.rerun()


def handle_dictation(audio: bytes, typed_text: str) -> None:
    """Put the transcript into the chat box as a draft. The user checks it and sends it with Enter."""
    with st.spinner("The app changes your speech to text..."):
        try:
            draft = dictation.make_draft(audio, typed_text)
            notice = dictation.long_draft_notice(draft)
            charged = True
        except LLMError as error:
            draft, notice = typed_text, str(error)  # keep the typed text
            charged = isinstance(error, dictation.NoSpeechError)  # OpenRouter charges a recording with no speech
        if charged:
            st.session_state.charges.append(pricing.dictation_charge(dictation.audio_seconds(audio)))
    # A widget value can change only before the widget is created, so the draft waits for the rerun.
    st.session_state.dictation_draft = draft
    st.session_state.dictation_notice = notice
    st.rerun()


init_state()

# --- Sidebar: interview context only (model, temperature, and technique are in config.py) ---

with st.sidebar:
    st.header("Interview setup")
    role = st.selectbox(
        "Role",
        catalog.get_roles(),
        index=None,
        placeholder="Select a role",
        key="role",
        on_change=on_role_change,
    )
    technologies: list[str] = []
    if role:
        technologies = st.multiselect(
            "Technologies",
            catalog.get_technologies(role),
            placeholder="Select one or more technologies",
            key="technologies",
        )
    level = st.selectbox(
        "Level",
        catalog.LEVELS,
        index=catalog.LEVELS.index(catalog.DEFAULT_LEVEL),
        key="level",
    )
    st.button("New interview", key="reset", on_click=reset_interview)

selection_key = (role, tuple(technologies), level)
if st.session_state.selection_key != selection_key:
    if st.session_state.selection_key is not None:
        reset_interview()
    st.session_state.selection_key = selection_key

# --- Sidebar: interview price (after the reset above, so a new selection shows no old price) ---

if st.session_state.charges:
    with st.sidebar:
        st.divider()
        st.metric(
            "Interview price",
            pricing.format_usd(pricing.total_usd(st.session_state.charges)),
            help="Calculated from the OpenRouter price list, in US dollars.",
        )
        for line in pricing.total_lines(st.session_state.charges):
            st.caption(line)

# --- Main area ---

st.title("Interview Practice for Data Roles")
st.caption("Mock technical interviews with AI feedback. No login, and the chat is not saved.")

api_key_ok = config.get_api_key() is not None
if not api_key_ok:
    st.error(llm_client.MISSING_KEY_MESSAGE)

if not st.session_state.interview_started:
    if not role:
        st.info("Select a role in the sidebar to begin.")
    elif not technologies:
        st.info("Select at least one technology to start the interview.")
    if st.button(
        "Start interview",
        key="start",
        type="primary",
        disabled=not (role and technologies and api_key_ok),
    ):
        start_interview(role, technologies, level)

for msg in st.session_state.messages:
    if msg["show"]:
        render(msg)

if st.session_state.interview_started:
    if st.session_state.dictation_draft:
        st.session_state.chat = st.session_state.dictation_draft
    st.session_state.dictation_draft = None
    if st.session_state.dictation_notice:
        st.warning(st.session_state.dictation_notice)
        st.session_state.dictation_notice = None

    # "disable": no new message or recording until the current request ends.
    # A new message during a request stops the run, and the first answer and its price get lost.
    value = st.chat_input(
        "Type or dictate your answer, or ask about a data topic",
        key="chat",
        accept_audio=True,
        submit_mode="disable",
    )
    if value is not None:
        if value.audio is not None:
            handle_dictation(value.audio.getvalue(), value.text)
        else:
            handle_user_message(value.text, role, technologies, level)

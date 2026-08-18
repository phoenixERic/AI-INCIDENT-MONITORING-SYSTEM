"""
agent.py — A simple root-cause agent that reasons in stages:

    Observe -> Hypothesize -> Investigate -> Conclude -> Report -> Human Feedback

Each stage is one function. State (a plain dict) is passed from one stage
to the next, picking up notes as it goes.

Token/cost monitoring: uses Langfuse's drop-in OpenAI wrapper --
every LLM call below is automatically traced (tokens, cost, latency)
with zero extra code, just this one import swap:

    from openai import OpenAI          -->  normal
    from langfuse.openai import OpenAI -->  same client, auto-traced

Needs these environment variables set (get free keys at cloud.langfuse.com):
    LANGFUSE_PUBLIC_KEY
    LANGFUSE_SECRET_KEY
    LANGFUSE_HOST   (e.g. https://cloud.langfuse.com)
    OPENAI_API_KEY

Run:
    python agent.py
"""

from langfuse.openai import OpenAI  # drop-in replacement -- auto-traces every call
from prometheus_tool import query_prometheus, QUERIES
from langgraph.graph import StateGraph, END
from typing import TypedDict
from store import init_db, save_incident

client = OpenAI()  # reads OPENAI_API_KEY from your environment


class InvestigationState(TypedDict):
    symptom: str
    hypotheses: list[str]
    evidence: list[str]
    conclusion: str
    report: str


def ask_llm(prompt: str) -> str:
    """Small helper so every stage doesn't repeat the same API call code.
    Because we imported OpenAI from langfuse.openai, this call is
    automatically logged to your Langfuse dashboard -- tokens, cost, latency."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content


# ---------- Stage 1: Observe ----------

def observe(state: InvestigationState) -> InvestigationState:
    error_rate = query_prometheus(QUERIES["error_rate"])
    latency = query_prometheus(QUERIES["avg_latency"])
    traffic=query_prometheus(QUERIES["request_count"])

    prompt = f"""
    Here is raw monitoring data:
    Error rate: {error_rate}
    Average latency: {latency}
    Traffic: {traffic}

    In one or two plain-English sentences, describe what looks abnormal.
    If nothing looks abnormal, say so clearly.
    """
    symptom = ask_llm(prompt)
    print(f"\n[OBSERVE] {symptom}")
    return {**state, "symptom": symptom}


# ---------- Stage 2: Hypothesize ----------

def hypothesize(state: InvestigationState) -> InvestigationState:
    prompt = f"""
    Symptom observed: {state['symptom']}

    List 2-3 possible causes, choosing only from this known list:
    - high latency (slow downstream dependency)
    - elevated error rate (application bug or crash)
    - database failure (DB unreachable or timing out)
    - CPU spike (heavy computation blocking requests)
    - High traffic (sudden surge in requests)

    Rank them most likely first. Keep it short, one line per hypothesis.
    """
    hypotheses_text = ask_llm(prompt)
    print(f"\n[HYPOTHESIZE]\n{hypotheses_text}")
    return {**state, "hypotheses": hypotheses_text.split("\n")}


# ---------- Stage 3: Investigate ----------

def investigate(state: InvestigationState) -> InvestigationState:
    request_count = query_prometheus(QUERIES["request_count"])
    error_rate = query_prometheus(QUERIES["error_rate"])
    latency = query_prometheus(QUERIES["avg_latency"])
    evidence = [
        f"Total requests recorded: {request_count}",
        f"Current error rate: {error_rate}",
        f"Average latency: {latency}",
    ]
    print(f"\n[INVESTIGATE] Evidence gathered:")
    for e in evidence:
        print(f"  - {e}")

    return {**state, "evidence": evidence}


# ---------- Stage 4: Conclude ----------

def conclude(state: InvestigationState) -> InvestigationState:
    prompt = f"""
    Symptom: {state['symptom']}
    Hypotheses considered: {state['hypotheses']}
    Evidence found: {state['evidence']}

    Pick the single most likely cause. State your confidence
    (High / Medium / Low) and briefly explain why, referencing the evidence.
    """
    conclusion = ask_llm(prompt)
    print(f"\n[CONCLUDE] {conclusion}")
    return {**state, "conclusion": conclusion}


# ---------- Stage 5: Report ----------

def report(state: InvestigationState) -> InvestigationState:
    final_report = f"""
INCIDENT REPORT
================
Symptom:    {state['symptom']}
Evidence:   {'; '.join(state['evidence'])}
Conclusion: {state['conclusion']}
"""
    print(f"\n[REPORT]{final_report}")
    return {**state, "report": final_report}


# ---------- Stage 6: Human Feedback ----------

def human_feedback(state: InvestigationState) -> InvestigationState:
    """
    Shows the AI's conclusion to a human and asks if it's correct.
    Either way, the outcome gets saved to the long-term Postgres store.
    """
    print("\n[HUMAN REVIEW]")
    print(f"AI's diagnosis: {state['conclusion']}")

    answer = input("Is this correct? (y/n): ").strip().lower()

    if answer == "y":
        final_cause = state["conclusion"]
        confirmed = "yes"
    else:
        final_cause = input("What was the actual root cause? ").strip()
        confirmed = "no"

    incident_type = input(
        "Label this incident (latency / error / db_failure / cpu_spike / other): "
    ).strip()

    save_incident(
        incident_type=incident_type,
        metrics="; ".join(state["evidence"]),
        ai_root_cause=state["conclusion"],
        confirmed_correct=confirmed,
        final_root_cause=final_cause,
    )
    print("Saved to long-term store (Postgres).")

    return state


# ---------- Wire the stages together ----------

def build_agent():
    init_db()  # make sure the incidents table exists before running

    graph = StateGraph(InvestigationState)

    graph.add_node("observe", observe)
    graph.add_node("hypothesize", hypothesize)
    graph.add_node("investigate", investigate)
    graph.add_node("conclude", conclude)
    graph.add_node("report", report)
    graph.add_node("human_feedback", human_feedback)

    graph.set_entry_point("observe")
    graph.add_edge("observe", "hypothesize")
    graph.add_edge("hypothesize", "investigate")
    graph.add_edge("investigate", "conclude")
    graph.add_edge("conclude", "report")
    graph.add_edge("report", "human_feedback")
    graph.add_edge("human_feedback", END)

    return graph.compile()


def run_investigation(interactive: bool = True):
    """
    Runs the full investigation once and returns the final report.

    interactive=True includes the human_feedback stage (asks for
    confirmation in the terminal) -- use this when running manually.
    interactive=False skips it -- use this for Airflow, where nothing
    is there to answer the prompt.
    """
    agent = build_agent()
    initial_state: InvestigationState = {
        "symptom": "", "hypotheses": [], "evidence": [],
        "conclusion": "", "report": "",
    }

    if interactive:
        final_state = agent.invoke(initial_state)
    else:
        final_state = initial_state
        for stage in [observe, hypothesize, investigate, conclude, report]:
            final_state = stage(final_state)

    return final_state["report"]


if __name__ == "__main__":
    run_investigation(interactive=True)

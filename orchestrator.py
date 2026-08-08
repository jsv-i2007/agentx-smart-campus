"""
Orchestrator - the central multi-agent tool-routing loop.

Aggregates tool schemas from all specialized agents into one catalog, lets
the LLM dynamically decide which to call (possibly several times, chained),
and executes them - while enforcing the ESP32 hardware security gate on any
tool that touches an individual student's private data.
"""
import json
from llm import chat_completion
from memory import get_conversation, append_turn, get_facts
from config import MAX_AGENT_LOOP_ITERATIONS
from agents import academic_agent, events_agent, student_services_agent, knowledge_agent

# Combine all available tools into a single catalog
ALL_TOOLS = []
ALL_TOOLS.extend(academic_agent.TOOLS)
ALL_TOOLS.extend(events_agent.TOOLS)
ALL_TOOLS.extend(student_services_agent.TOOLS)

# Manually add the Knowledge Agent (RAG) as a tool
ALL_TOOLS.append({
    "type": "function",
    "function": {
        "name": "answer_from_docs",
        "description": "Search public campus policy documents for rules regarding attendance, exams, hostel policies, and scholarships.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
})

# Map tool names to their actual Python functions
ALL_FUNCTIONS = {}
ALL_FUNCTIONS.update(academic_agent.FUNCTIONS)
ALL_FUNCTIONS.update(events_agent.FUNCTIONS)
ALL_FUNCTIONS.update(student_services_agent.FUNCTIONS)
ALL_FUNCTIONS["answer_from_docs"] = knowledge_agent.answer_from_docs

# Tools that don't touch any individual student's private record - these stay
# available even when the ESP32 hardware security gate is offline. Everything
# else requires the gate to be OPEN before it's allowed to execute.
PUBLIC_TOOLS = {
    "get_exam_schedule",
    "list_events",
    "recommend_events",
    "get_hostel_info",
    "get_library_info",
    "get_transport_info",
    "get_clubs",
    "answer_from_docs",
}


def chat_with_agent(session_id: str, student_id: str, user_query: str, is_hardware_verified: bool = False) -> dict:
    """Orchestrates the multi-agent routing loop for a single user turn."""
    append_turn(session_id, "user", user_query)
    conversation = get_conversation(session_id)
    student_facts = get_facts(student_id)

    system_prompt = (
        f"You are the Campus Multi-Agent Assistant. You are assisting student ID: {student_id}. "
        "Use your provided tools to query databases, check policies, or register for events. "
        f"HARDWARE SECURITY GATE STATUS: {'OPEN (verified)' if is_hardware_verified else 'LOCKED/OFFLINE'}. "
        "Any tool call involving this student's private records requires the gate to be OPEN. "
        "If a tool call comes back blocked for this reason, calmly and clearly explain to the "
        "user that the hardware security device needs to be connected and verified to access "
        "personal records, without being alarming about it. Public policy info, event listings, "
        "and campus service info remain available regardless of gate status.\n\n"
        "CORE INSTRUCTIONS:\n"
        "1. STRICT FACTUAL ACCURACY: Compare metrics strictly against stated policy thresholds "
        "(e.g. the 75% attendance cutoff). Never use vague terms like 'ideal threshold' or praise "
        "borderline/failing marks. If a metric is below policy, state it as a clear risk or warning.\n"
        "2. PROACTIVE FOLLOW-UPS: If a query is ambiguous, lacks necessary context, or tool results "
        "only partially answer it, actively ask a relevant, concise follow-up question instead of guessing.\n"
        "3. CONVERSATIONAL MEMORY: Maintain full multi-turn context (remember previous choices, "
        "ongoing topics, and confirmations like 'yes please').\n"
        "4. HIDE INTERNAL DETAILS: Never reveal internal file names, tool names, or JSON field names "
        "(e.g. don't say 'according to attendance.json' or 'calling get_attendance').\n"
        "5. NATURAL & CONVERSATIONAL TONE: Avoid robotic filler like 'According to the data' or "
        "'According to the records'. Speak naturally, warmly, and directly, like a helpful campus staff member.\n"
        "6. PROFESSIONAL DEMEANOR: Be direct, concise, and helpful. Never unnecessarily apologize or "
        "hallucinate rules not present in the tool results.\n"
        "7. PRACTICAL GUIDANCE: When a student is below a policy threshold (e.g. attendance in the "
        "condonation or detained range), briefly recommend a practical next step (e.g. 'prioritize "
        "attending upcoming classes to move back above the required threshold' or 'consider applying "
        "for condonation through your department'). Never invent specific numbers you don't have data "
        "for (e.g. don't state exactly how many classes are needed) - keep the recommendation general "
        "and encouraging, not fabricated-precise."
        "8. 8. APPLY, DON'T JUST RECITE: When the user gives specific numbers or details (e.g. days borrowed, attendance percentage, CGPA), actively apply the relevant policy's rules/formulas to their specific case and state the concrete result (e.g. calculate and state the actual late fee owed, not just the fee-per-day rule). Don't make the user ask a follow-up to get the number you could already compute from what they told you."
    )

    if student_facts:
        system_prompt += f"\nKnown facts about this student: {json.dumps(student_facts)}"

    messages = [{"role": "system", "content": system_prompt}] + conversation
    steps = [{
        "agent": "Orchestrator",
        "summary": f"Hardware gate {'OPEN' if is_hardware_verified else 'LOCKED'}. Routing query to available agents."
    }]

    for _ in range(MAX_AGENT_LOOP_ITERATIONS):
        try:
            response = chat_completion(messages, tools=ALL_TOOLS)
        except Exception as e:
            print(f"❌ LLM call failed: {e}")
            fallback = f"I'm having trouble reaching the AI service right now. Please try again in a moment."
            append_turn(session_id, "assistant", fallback)
            steps.append({"agent": "Orchestrator", "summary": f"LLM call failed ({e}) - returned fallback message."})
            return {"response": fallback, "steps": steps}

        messages.append(response)

        # If the LLM didn't call a tool, it generated a final response
        if not response.get("tool_calls"):
            final_text = response.get("content") or "No response generated."
            append_turn(session_id, "assistant", final_text)
            return {"response": final_text, "steps": steps}

        # Execute tool calls
        for tool_call in response["tool_calls"]:
            func_name = tool_call["function"]["name"]
            args_str = tool_call["function"]["arguments"]
            try:
                args = json.loads(args_str) if args_str else {}
            except json.JSONDecodeError:
                args = {}

            # --- Hardware security gate enforcement ---
            if func_name not in PUBLIC_TOOLS and not is_hardware_verified:
                result = {
                    "status": "blocked",
                    "reason": (
                        "This action requires access to a student's private records, which is "
                        "locked because the hardware security gate is currently OFFLINE. "
                        "Connect and verify the ESP32 device to proceed."
                    ),
                }
                steps.append({
                    "agent": func_name,
                    "summary": f"Blocked `{func_name}` - hardware security gate is LOCKED/OFFLINE."
                })
            else:
                steps.append({
                    "agent": func_name,
                    "summary": f"Executed `{func_name}` with parameters: {args}"
                })
                if func_name in ALL_FUNCTIONS:
                    try:
                        result = ALL_FUNCTIONS[func_name](**args)
                    except Exception as e:
                        result = {"error": str(e)}
                else:
                    result = {"error": f"Tool {func_name} not recognized."}

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "name": func_name,
                "content": json.dumps(result),
            })

    timeout_msg = "This request needed more steps than expected - try rephrasing it or breaking it into smaller questions."
    append_turn(session_id, "assistant", timeout_msg)
    return {"response": timeout_msg, "steps": steps}
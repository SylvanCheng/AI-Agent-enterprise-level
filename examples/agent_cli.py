"""Talk to the agent in the terminal and watch every step.
Run: uv run -m examples.agent_cli                      runs four prepared questions
     uv run -m examples.agent_cli "your question"      runs your own question"""
import sys

from app.agent import run_agent
from app.refunds import pending
from app.users import USERS

questions = sys.argv[1:] or [
    "What is the status of order 1004?",
    "Customer of order 1001 does not like the sound and wants a refund.",
    "Please refund order 1002, the customer changed his mind.",
    "How many orders did we have from Belgium in December 2026?",
]
for question in questions:
    print(f"\n? {question}")
    for event in run_agent(question, USERS["anna"]):
        if event["type"] == "tool":
            print(f"   -> {event['name']} {event['args']}\n      {event['result'][:200]}")
        else:
            print("   =", event["text"], event["sources"] or "")
print("\nwaiting for a manager:", pending())

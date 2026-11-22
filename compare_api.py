
from pipeline.api import answer_dev, answer_user

question = "Does creatine improve muscle growth?"

print("=== DEVELOPER API ===")
dev = answer_dev(
    question,
    guardrail=True,
    include_retrieval=False,
)

result = dev.get("result") or {}

print("Stage:", dev.get("stage"))
print("Status:", result.get("status"))
print("Released:", result.get("released"))
print("Failure:", result.get("failure_stage"))

print("\n=== USER API ===")
user = answer_user(question)

print("Status:", user.get("status"))
print("OK:", user.get("ok"))
print("Message:", user.get("message"))
print("Answer:", user.get("answer"))

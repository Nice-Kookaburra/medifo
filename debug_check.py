
import json

from pipeline.api import answer_dev

question = "Does creatine improve muscle growth?"

output = answer_dev(
    question,
    guardrail=True,
    include_retrieval=True,
)

result = output.get("result") or {}

print("Stage:", output.get("stage"))
print("Status:", result.get("status"))
print("Failure stage:", result.get("failure_stage"))
print("Reason:", result.get("reason"))

print("\nExtracted claims:")
print(json.dumps(result.get("claims", []), indent=2))

print("\nChecks:")
for check in result.get("checks", []):
    print("\nAttempt:", check.get("attempt"))

    for name in (
        "verification",
        "safety",
        "formatting",
        "citation_audit",
    ):
        report = check.get(name) or {}
        print(name, "passed:", report.get("passes"))
        print("Issues:", report.get("issues", []))

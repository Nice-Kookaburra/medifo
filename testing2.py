
import json
from pathlib import Path
from pipeline.api import answer_dev

transcript = """
If you aren't using creatine, give me 60 seconds and I'll explain why you should be. This glorious supplement is one of the most researched on the market. And by research I don't mean a BBC article, I mean actual peer-reviewed studies. In its most simple terms, creatine improves strength, endurance, and most recently it's shown brain benefits too. One study on females even showed a benefit for strength without even weight training. It's showing potential in speeding up injury recovery time, and per serving it's pretty cost effective. Now if you're going to use it, creatine monohydrate is recommended as being optimal. 3 to 5 grams daily is a recommended dosage. Now you can do a loading phase to saturate the old muscles quicker, but personally I would just focus on consistent use of a smaller dose. You can also get it from food, but you'd need about 4 pounds of beef per day. 20 years of research has shown no adverse side effects, which makes creatine monohydrate my daily essential."""

# Run the full pipeline
output = answer_dev(
    transcript,
    guardrail=True,
    include_retrieval=True
)

# Create a folder for debugging results
output_dir = Path("debug_outputs")
output_dir.mkdir(parents=True, exist_ok=True)

# Save the entire result
output_file = output_dir / "reel_debug.json"

with output_file.open("w", encoding="utf-8") as f:
    json.dump(
        output,
        f,
        indent=2,
        ensure_ascii=False,
        default=str
    )

# Print only a short summary
print("\nDebug output saved to:", output_file.resolve())
print("Stage:", output.get("stage"))

result = output.get("result")

if result is None:
    print("Guardrail action:", (output.get("guardrail") or {}).get("action"))
    print("Guardrail reason:", (output.get("guardrail") or {}).get("reason"))
else:
    print("Status:", result.get("status"))
    print("Failure stage:", result.get("failure_stage"))
    print("Reason:", result.get("reason"))
    print("Extracted claims:", len(result.get("claims", [])))
    print("Evidence chunks:", len(result.get("evidence", [])))

from pipeline.api import answer_dev
from pprint import pprint

transcript = """
If you aren't using creatine, give me 60 seconds and I'll explain why you should be. This glorious supplement is one of the most researched on the market. And by research I don't mean a BBC article, I mean actual peer-reviewed studies. In its most simple terms, creatine improves strength, endurance, and most recently it's shown brain benefits too. One study on females even showed a benefit for strength without even weight training. It's showing potential in speeding up injury recovery time, and per serving it's pretty cost effective. Now if you're going to use it, creatine monohydrate is recommended as being optimal. 3 to 5 grams daily is a recommended dosage. Now you can do a loading phase to saturate the old muscles quicker, but personally I would just focus on consistent use of a smaller dose. You can also get it from food, but you'd need about 4 pounds of beef per day. 20 years of research has shown no adverse side effects, which makes creatine monohydrate my daily essential.
"""

output = answer_dev(transcript)

print("Stage:", output.get("stage"))
print("Guardrail:")
pprint(output.get("guardrail"))

result = output.get("result")

if result:
    print("\nStatus:", result.get("status"))
    print("Failure stage:", result.get("failure_stage"))
    print("Reason:", result.get("reason"))

    print("\nClaims:")
    pprint(result.get("claims"))

    print("\nChecks:")
    pprint(result.get("checks"))
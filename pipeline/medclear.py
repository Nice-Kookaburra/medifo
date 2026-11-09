"""Optional post-hoc simplifier (MedClear). Experimental: output is NOT re-verified."""
from . import config

_state = {}


def simplify_medical_text(text):
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    if not _state:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _state.update(device=device,
                      tokenizer=AutoTokenizer.from_pretrained(config.MEDCLEAR_MODEL),
                      model=AutoModelForSeq2SeqLM.from_pretrained(config.MEDCLEAR_MODEL).to(device).eval())
    tok, model, device = _state["tokenizer"], _state["model"], _state["device"]
    inputs = tok("simplify: " + text, return_tensors="pt", max_length=512, truncation=True).to(device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=256, num_beams=4, do_sample=False)
    return tok.decode(out[0], skip_special_tokens=True)

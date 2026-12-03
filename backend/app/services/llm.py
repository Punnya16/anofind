"""Small provider boundary for structured diagnosis summaries."""
from typing import Protocol
import json
import urllib.request

class DiagnosisProvider(Protocol):
    name: str
    def explain(self, summary: dict) -> dict: ...

class GeminiDiagnosisProvider:
    name="Gemini"
    def __init__(self, api_key:str): self.api_key=api_key
    def explain(self, summary:dict)->dict:
        body={"contents":[{"parts":[{"text":"Explain only observed findings in this JSON. Return JSON with observed_facts, hypotheses, next_steps. Do not invent numerical results.\n"+json.dumps(summary)}]}],"generationConfig":{"responseMimeType":"application/json"}}
        req=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key="+self.api_key,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=20) as response: raw=json.loads(response.read())
        text=raw["candidates"][0]["content"]["parts"][0]["text"]
        parsed=json.loads(text)
        if not isinstance(parsed,dict): raise ValueError("Gemini response was not a JSON object")
        required={"observed_facts","hypotheses","next_steps"}
        if not required.issubset(parsed): raise ValueError("Gemini response is missing required structured fields")
        if not isinstance(parsed["hypotheses"],list) or not isinstance(parsed["next_steps"],list): raise ValueError("Gemini response fields have invalid types")
        return parsed

def get_diagnosis_provider(api_key:str)->DiagnosisProvider|None:
    return GeminiDiagnosisProvider(api_key) if api_key else None

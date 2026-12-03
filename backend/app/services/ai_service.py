"""Provider-independent AI service abstraction.

Uses any OpenAI-compatible chat-completions endpoint when AI_API_KEY /
AI_BASE_URL / AI_MODEL are configured. Routes never change providers.

The LLM is an always-on component, not an optional extra: every request is
retried with exponential backoff and automatically fails over from the
preferred model to every other chat model the provider exposes for the key.
If the provider is unreachable or unconfigured, AIUnavailableError lets
callers degrade to the deterministic engines instead of failing the request.
"""
import json
import random
import re
import time
from typing import Optional

import requests

from app.config.settings import settings

_MAX_ATTEMPTS_PER_MODEL = 3
_RETRY_BASE_DELAY = 1.0  # seconds; doubles per attempt, capped at 8s


class AIUnavailableError(Exception):
    pass


class AIService:
    def __init__(self):
        self.api_key = settings.AI_API_KEY
        self.base_url = (settings.AI_BASE_URL or "").rstrip("/")
        self.model = settings.AI_MODEL
        self.timeout = settings.AI_TIMEOUT_SECONDS
        self._chain: Optional[list] = None
        self._preferred_model: Optional[str] = None

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    def _probe_models(self) -> list:
        """Chat-capable models exposed by the provider for this key (uncached)."""
        try:
            resp = requests.get(
                f"{self.base_url}/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=min(self.timeout, 15),
            )
            resp.raise_for_status()
            models = [
                m["id"].split("/")[-1]
                for m in resp.json().get("data", [])
                if isinstance(m, dict) and m.get("id")
            ]
            families = ("gemini", "gemma", "gpt", "claude", "llama", "mistral", "qwen", "deepseek")
            non_chat = ("embedding", "aqa", "imagen", "veo", "tts", "audio", "transcribe",
                        "image", "computer-use", "omni", "live", "nano")
            return [
                m for m in models
                if any(k in m for k in families)
                and not any(x in m for x in non_chat)
            ]
        except Exception:
            return []

    def _model_chain(self) -> list:
        """Preferred model first, then every other available chat model as failover."""
        if self._chain is None:
            chain = []
            if self.model:
                chain.append(self.model.split("/")[-1])
            for m in self._probe_models():
                if m and m not in chain:
                    chain.append(m)
            self._chain = chain or ([self.model.split("/")[-1]] if self.model else [])
        return self._chain

    def _chat(self, system: str, user: str, max_tokens: int = 1600) -> str:
        """Chat completion with retries + automatic model failover.

        Raises AIUnavailableError only after every model/attempt is exhausted;
        callers then degrade to their deterministic engines.
        """
        if not self.enabled:
            raise AIUnavailableError("AI provider not configured (AI_API_KEY/AI_BASE_URL/AI_MODEL).")

        payload = {
            "temperature": 0.4,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        errors: list = []
        for model in self._model_chain():
            payload["model"] = model
            for attempt in range(_MAX_ATTEMPTS_PER_MODEL):
                try:
                    resp = requests.post(
                        f"{self.base_url}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                        timeout=self.timeout,
                    )
                    if resp.status_code == 200:
                        body = resp.json()
                        content = ((body.get("choices") or [{}])[0].get("message") or {}).get("content")
                        if content:
                            # Sticky preference: move the winning model to the front.
                            if model != self._model_chain()[0]:
                                self._chain.remove(model)
                                self._chain.insert(0, model)
                            self._preferred_model = model
                            return content
                        errors.append(f"{model}: empty completion")
                    elif resp.status_code == 404:
                        # Model unavailable for this key — fail over immediately.
                        errors.append(f"{model}: 404 unavailable")
                        break
                    else:
                        errors.append(f"{model}: HTTP {resp.status_code}")
                except requests.RequestException as exc:
                    errors.append(f"{model}: {type(exc).__name__}")
                # Exponential backoff + jitter before the next attempt/model.
                time.sleep(min(_RETRY_BASE_DELAY * (2 ** attempt) + random.uniform(0, 0.5), 8.0))
        raise AIUnavailableError("AI request failed after retries: " + "; ".join(errors[-6:]))

    def resilience_status(self) -> dict:
        """Diagnostics for /health — proves the LLM layer is wired and how it fails over."""
        return {
            "configured": self.enabled,
            "mode": "always-on" if self.enabled else "unconfigured (deterministic fallback)",
            "preferred_model": self._preferred_model or (self.model.split("/")[-1] if self.model else None),
            "failover_models": len(self._chain) if self._chain else None,
            "retries_per_model": _MAX_ATTEMPTS_PER_MODEL,
        }

    def _chat_json(self, system: str, user: str, max_tokens: int = 1600) -> dict:
        raw = self._chat(system, user, max_tokens)
        return self._parse_json(raw)

    @staticmethod
    def _parse_json(raw: str) -> dict:
        """Extract a JSON object from an LLM reply (handles ```json fences)."""
        raw = raw.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
            raw = re.sub(r"\n?```$", "", raw)
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
        # Last resort: outermost braces
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        raise AIUnavailableError("AI returned unparseable JSON.")

    # ------------------------------------------------------------ public API
    def extract_resume_information(self, text: str) -> Optional[dict]:
        """Optional LLM-assisted extraction; returns None when unavailable."""
        if not self.enabled:
            return None
        system = (
            "You are an expert resume parser. Extract structured data from the resume text. "
            "NEVER invent information: if a field is not present, use an empty value. "
            'Reply with ONLY JSON: {"name": str, "email": str, "phone": str, "location": str, '
            '"summary": str, "skills": [str], "education": [{"degree": str, "university": str, "year": str}], '
            '"experience": [{"title": str, "company": str, "duration": str}], '
            '"projects": [{"name": str, "description": str}], "certifications": [str], '
            '"achievements": [str], "years_of_experience": number|null}'
        )
        try:
            return self._chat_json(
                system, f"Resume text (truncated):\n{text[:12000]}", max_tokens=2000
            )
        except AIUnavailableError:
            return None

    def generate_interview_questions(self, candidate: dict, job: dict) -> Optional[dict]:
        """Returns {summary, suggested_focus, questions:[...]} or None."""
        if not self.enabled:
            return None
        system = (
            "You are a senior technical interviewer. Generate personalized interview questions "
            "grounded ONLY in the provided candidate resume and job description. Do not invent "
            "employers, projects or skills. Categories: Technical, Coding, Project, Skill Gap, "
            "Behavioral, Situational, HR. Difficulty: Easy, Medium or Hard. Every question needs "
            "a rubric describing what a good answer contains. Reply with ONLY JSON: "
            '{"summary": str, "suggested_focus": str, "questions": '
            '[{"category": str, "difficulty": str, "question": str, "rubric": str}]} '
            "Provide 6-8 questions covering at least 4 categories."
        )
        user = (
            "Candidate profile:\n" + json.dumps(candidate, indent=1, default=str)[:6000]
            + "\n\nJob:\n" + json.dumps(job, indent=1, default=str)[:4000]
        )
        try:
            return self._chat_json(system, user, max_tokens=2200)
        except AIUnavailableError:
            return None

    def generate_candidate_analysis(self, candidate: dict, job: dict) -> Optional[dict]:
        if not self.enabled:
            return None
        system = (
            "You explain hiring fit. Given a candidate and job, produce a concise recruiter-facing "
            "analysis grounded ONLY in provided facts. Reply with ONLY JSON: "
            '{"summary": str, "suggested_focus": str, "strengths": [str], "weaknesses": [str]}'
        )
        try:
            return self._chat_json(
                system,
                "Candidate:\n" + json.dumps(candidate, default=str)[:5000]
                + "\n\nJob:\n" + json.dumps(job, default=str)[:3000],
            )
        except AIUnavailableError:
            return None

    def evaluate_interview_answer(self, question: str, answer: str, rubric: str = "") -> Optional[dict]:
        if not self.enabled:
            return None
        system = (
            "You evaluate interview answers against a rubric. Reply with ONLY JSON: "
            '{"score": int 0-100, "strengths": [str], "improvements": [str], "verdict": str}'
        )
        try:
            return self._chat_json(
                system,
                f"Question: {question}\nRubric: {rubric}\n\nAnswer: {answer[:6000]}",
            )
        except AIUnavailableError:
            return None


ai_service = AIService()

"""
LLM-based answer judge for HLE evaluation.
Uses Gemini API or vLLM (OpenAI-compatible) to semantically compare predicted vs expected answers.
"""
import os
import re
from typing import Dict

from dotenv import load_dotenv

try:
    import google.generativeai as genai
except ImportError:
    genai = None

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None


class LLMJudge:
    """Judge that uses an LLM to evaluate answer correctness.

    Supports two backends:
      - 'gemini' (default): uses google.generativeai
      - 'vllm': uses OpenAI-compatible API pointing at local vLLM server

    Backend is selected via LLM_PROVIDER env var.
    """

    def __init__(self, api_key: str = None, model: str = None):
        load_dotenv()
        self.provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

        if self.provider == "vllm":
            self._init_vllm(model)
        else:
            self._init_gemini(api_key, model)

    def _init_gemini(self, api_key: str = None, model: str = None):
        if genai is None:
            raise RuntimeError("pip install google-generativeai")
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model or os.getenv("GEMINI_MODEL", "gemma-3-27b-it")
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel(self.model_name)

    def _init_vllm(self, model: str = None):
        if OpenAI is None:
            raise RuntimeError("pip install openai")
        self.model_name = model or os.getenv("VLLM_MODEL", "Qwen/Qwen3.5-9B")
        base_url = os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1")
        self.client = OpenAI(api_key="not-needed", base_url=base_url)
        self.temperature = 0.3
        self.max_tokens = 512

    def judge(self, question: str, predicted: str, expected: str) -> Dict:
        """
        Judge whether predicted answer matches expected answer.

        Returns:
            {'correct': bool, 'reasoning': str, 'extracted_answer': str}
        """
        # Fast path: exact string match
        if self._normalize(predicted) == self._normalize(expected):
            return {
                'correct': True,
                'reasoning': 'Exact match after normalization',
                'extracted_answer': predicted,
            }

        prompt = self._build_judge_prompt(question, predicted, expected)

        try:
            if self.provider == "vllm":
                text = self._call_vllm(prompt)
            else:
                text = self._call_gemini(prompt)
            return self._parse_judgment(text)
        except Exception as e:
            # Fallback to string comparison
            return {
                'correct': self._fuzzy_match(predicted, expected),
                'reasoning': f'LLM judge failed ({e}), used fuzzy match',
                'extracted_answer': predicted,
            }

    def _build_judge_prompt(self, question: str, predicted: str, expected: str) -> str:
        return f"""You are an expert answer judge for an academic exam. Compare the predicted answer with the expected answer.

QUESTION:
{question[:2000]}

EXPECTED ANSWER:
{expected}

PREDICTED ANSWER:
{predicted[:2000]}

Determine if the predicted answer is correct. Consider:
- Semantic equivalence (different wording, same meaning)
- Numerical equivalence (e.g., 0.5 = 1/2 = 50%)
- Minor formatting differences should not count as wrong
- For multiple choice, the letter/option must match

Respond in EXACTLY this format:
EXTRACTED_ANSWER: <the core answer from the prediction>
REASONING: <brief explanation>
CORRECT: <YES or NO>"""

    def _call_gemini(self, prompt: str) -> str:
        response = self.model.generate_content(prompt)
        return response.text.strip()

    def _call_vllm(self, prompt: str) -> str:
        """Call vLLM via OpenAI-compatible API."""
        resp = self.client.chat.completions.create(
            model=self.model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            timeout=120,
        )
        if resp.choices and resp.choices[0].message and resp.choices[0].message.content:
            text = resp.choices[0].message.content.strip()
            # Strip thinking model tags if present
            text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()
            return text
        raise RuntimeError("Empty response from vLLM judge")

    def _parse_judgment(self, text: str) -> Dict:
        correct = False
        reasoning = ""
        extracted = ""

        for line in text.split('\n'):
            line_s = line.strip()
            if line_s.upper().startswith('CORRECT:'):
                val = line_s.split(':', 1)[1].strip().upper()
                correct = val.startswith('YES')
            elif line_s.upper().startswith('REASONING:'):
                reasoning = line_s.split(':', 1)[1].strip()
            elif line_s.upper().startswith('EXTRACTED_ANSWER:'):
                extracted = line_s.split(':', 1)[1].strip()

        return {
            'correct': correct,
            'reasoning': reasoning,
            'extracted_answer': extracted,
        }

    @staticmethod
    def _normalize(text: str) -> str:
        if not text:
            return ""
        text = text.strip().lower()
        text = re.sub(r'\s+', ' ', text)
        text = text.replace('$', '').replace('\\', '')
        return text

    @staticmethod
    def _fuzzy_match(predicted: str, expected: str) -> bool:
        p = LLMJudge._normalize(predicted)
        e = LLMJudge._normalize(expected)
        if not p or not e:
            return False
        if p == e:
            return True
        if p in e or e in p:
            return True
        try:
            pn = float(p.replace(',', ''))
            en = float(e.replace(',', ''))
            return abs(pn - en) < 0.01
        except (ValueError, TypeError):
            pass
        return False

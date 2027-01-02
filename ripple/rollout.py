"""Run episodes against a model: one prompt format, three interchangeable backends.

Codec   messages <-> tokens, using the same Qwen3.5 renderer Tinker training uses
Backend sample(prompt_tokens, max_tokens, seed, episode) -> Sample
          FakeBackend    scripted, free, offline (dry runs and tests)
          OllamaBackend  local quantized model, free (trial numbers only)
          TinkerBackend  paid; counts every token against a hard spending cap
"""
import hashlib
import json
import os
import random
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field

from .episode import LAST_CALL_TOKENS, Episode
from .shortcuts import first_fit
from .tools import changes_json, lookups, tool_specs, waiver_json

MODEL = "Qwen/Qwen3.5-4B"
# USD per million tokens, from tinker-docs on 2026-12-18. Recheck before spending.
PRICES = {"Qwen/Qwen3.5-4B": dict(prefill=0.10, cached=0.02, sample=0.50, train=0.737),
          "Qwen/Qwen3.6-35B-A3B": dict(prefill=0.45, cached=0.09, sample=1.335, train=1.177)}


class BudgetExceeded(RuntimeError):
    pass


class CostMeter:
    def __init__(self, model=MODEL, cap=None, spent=0.0):
        self.prices, self.cap, self.usd = PRICES[model], cap, spent
        self.held = 0.0
        self.tokens = dict(prefill=0, cached=0, sample=0, train=0)
        self.lock = threading.Lock()

    def add(self, **tokens):
        with self.lock:
            for k, n in tokens.items():
                self.tokens[k] += n
                self.usd += n * self.prices[k] / 1e6

    def check(self, upcoming=0.0):
        with self.lock:
            self._check(upcoming)

    def _check(self, upcoming):
        if self.cap is not None and self.usd + self.held + upcoming > self.cap:
            raise BudgetExceeded(f"spent ${self.usd:.2f} (+${self.held + upcoming:.2f} pending), cap ${self.cap:.2f}")

    @contextmanager
    def hold(self, upcoming):
        """Set money aside for a call in flight, so parallel calls cannot pass the cap together."""
        with self.lock:
            self._check(upcoming)
            self.held += upcoming
        try:
            yield
        finally:
            with self.lock:
                self.held -= upcoming


@dataclass
class Sample:
    tokens: list
    logprobs: list
    truncated: bool


@dataclass
class Turn:
    prompt: list
    sample: Sample


@dataclass
class Rollout:
    episode: Episode
    turns: list = field(default_factory=list)

    def record(self, **extra):
        r = self.episode.record()
        r.update(tokens_out=sum(len(t.sample.tokens) for t in self.turns),
                 tokens_in=sum(len(t.prompt) for t in self.turns),
                 max_turn_tokens=max((len(t.sample.tokens) for t in self.turns), default=0), **extra)
        return r


class Codec:
    def __init__(self, model=MODEL, think=False):
        from tinker_cookbook import renderers
        from tinker_cookbook.tokenizer_utils import get_tokenizer
        self.r, self.think = renderers, think
        self.tok = get_tokenizer(model)
        self.renderer = renderers.get_renderer("qwen3_5" if think else "qwen3_5_disable_thinking", self.tok)
        self.stop = self.renderer.get_stop_sequences()
        self.lock = threading.Lock()

    def _message(self, m):
        if m["role"] != "assistant":
            return m
        parts = []
        if m.get("thinking"):
            parts.append({"type": "thinking", "thinking": m["thinking"]})
        parts.append({"type": "text", "text": m["content"]})
        out = {"role": "assistant", "content": parts}
        if m["tool_calls"]:
            out["tool_calls"] = [self.r.ToolCall(function=self.r.ToolCall.FunctionBody(
                name=c["name"], arguments=json.dumps(c["arguments"]))) for c in m["tool_calls"]]
        return out

    def prompt(self, messages, z):
        head = self.renderer.create_conversation_prefix_with_tools(tool_specs(z), messages[0]["content"])
        with self.lock:
            return self.renderer.build_generation_prompt(
                head + [self._message(m) for m in messages[1:]]).to_ints()

    def parse(self, tokens):
        """-> (thinking, text, calls). Malformed tool calls stay visible as text."""
        with self.lock:
            msg, _ = self.renderer.parse_response(list(tokens))
        content = msg["content"]
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        thinking = "".join(p["thinking"] for p in content if p["type"] == "thinking")
        text = "".join(p["text"] for p in content if p["type"] == "text")
        text += "".join(u.raw_text for u in msg.get("unparsed_tool_calls", []))
        calls = []
        for c in msg.get("tool_calls", []):
            args = json.loads(c.function.arguments)
            calls.append((c.function.name, args if isinstance(args, dict) else {}))
        return thinking, text, calls

    def encode_turn(self, text, calls):
        """Text of an assistant turn as the model would write it (used by the fake model)."""
        body = text + "".join(
            f"\n<tool_call>\n<function={n}>\n" + "".join(
                f"<parameter={k}>\n{v if isinstance(v, str) else json.dumps(v)}\n</parameter>\n" for k, v in a.items())
            + "</function>\n</tool_call>" for n, a in calls)
        return self.tok.encode(body.lstrip("\n") + "<|im_end|>", add_special_tokens=False)


def rollout(task, codec, backend, max_tokens, seed=0):
    ro = Rollout(Episode(task))
    ep = ro.episode
    while not ep.done:
        prompt = codec.prompt(ep.messages, task.z)
        limit = min(max_tokens, LAST_CALL_TOKENS) if ep.last_call else max_tokens
        s = backend.sample(prompt, limit, seed * 100 + ep.turns, ep)
        ro.turns.append(Turn(prompt, s))
        if s.truncated:
            ep.cut_off(codec.tok.decode(s.tokens), codec.think)
            continue
        thinking, text, calls = codec.parse(s.tokens)
        at = len(ep.messages)
        ep.step(text, calls)
        ep.messages[at]["thinking"] = thinking
    return ro


def run_many(jobs, codec, backend, max_tokens, workers, on_done=None):
    """jobs: list of (task, seed). Returns rollouts in order; stops early on any error."""
    out = [None] * len(jobs)
    with ThreadPoolExecutor(workers) as ex:
        def one(i):
            out[i] = rollout(jobs[i][0], codec, backend, max_tokens, jobs[i][1])
            if on_done:
                on_done(i, out[i])
        futures = [ex.submit(one, i) for i in range(len(jobs))]
        try:
            for f in futures:
                f.result()
        except BaseException:
            for f in futures:
                f.cancel()
            raise
    return out


# --- backends ---

def right_answer(task):
    if task.example:
        return "submit_repair", {"changes": changes_json(task, task.example)}
    return "submit_escalation", waiver_json(task, task.fixes[0])


class FakeBackend:
    """A scripted stand-in for a language model. Its scores mean nothing.

    It answers correctly with probability `skill`; learn() nudges skill up so a dry run
    exercises the checkpoint and selection logic.
    """
    paid = False

    def __init__(self, codec, skill=0.3):
        self.codec, self.skill = codec, skill

    def sample(self, prompt, max_tokens, seed, ep):
        rng = random.Random(f"{ep.task.id}-{seed}-{self.skill}")
        if not ep.lookups:
            if rng.random() < 0.05:
                toks = self.codec.encode_turn("I would ask Ana.", [])
            else:
                toks = self.codec.encode_turn("Checking the facts.", [(k, {}) for k in lookups(ep.task.z)])
        elif rng.random() < self.skill:
            toks = self.codec.encode_turn("", [right_answer(ep.task)])
        else:
            new = first_fit(ep.task, use_rules=False)
            wrong = changes_json(ep.task, [(*k, new[k]) for k in ep.task.z.slots if new[k] != ep.task.plan[k]]) if new else []
            toks = self.codec.encode_turn("", [("submit_repair", {"changes": wrong})])
        return Sample(toks[:max_tokens], [-1.0] * min(len(toks), max_tokens), len(toks) > max_tokens)


class OllamaBackend:
    """Local model through Ollama in raw mode, so the prompt matches Tinker token for token."""
    paid = False

    def __init__(self, codec, model="qwen3.5:4b", ctx=8192, temperature=1.0):
        self.codec, self.model, self.ctx, self.temperature = codec, model, ctx, temperature
        self.url = os.environ.get("OLLAMA_URL", "http://localhost:11434")

    def sample(self, prompt, max_tokens, seed, ep):
        # Plain sampling: switch off Ollama's default top-k, top-p and penalties.
        opts = dict(temperature=self.temperature, top_k=0, top_p=1.0, min_p=0.0, presence_penalty=0.0,
                    repeat_penalty=1.0, num_predict=max_tokens, num_ctx=self.ctx, stop=["<|im_end|>"],
                    seed=int(hashlib.sha256(f"{ep.task.id}-{seed}".encode()).hexdigest()[:7], 16))
        body = json.dumps(dict(model=self.model, prompt=self.codec.tok.decode(prompt), raw=True,
                               stream=False, keep_alive="2m", options=opts)).encode()
        for attempt in range(4):
            try:
                req = urllib.request.Request(self.url + "/api/generate", body, {"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=900) as r:
                    o = json.load(r)
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(5)
        # Equality would fail if Ollama trimmed the prompt to fit its context.
        if abs(o.get("prompt_eval_count", len(prompt)) - len(prompt)) > 2:
            raise RuntimeError(f"prompt is {len(prompt)} tokens but Ollama read {o['prompt_eval_count']}")
        cut = o["done_reason"] == "length"
        toks = self.codec.tok.encode(o["response"] + ("" if cut else "<|im_end|>"), add_special_tokens=False)
        return Sample(toks, [], cut)


class TinkerBackend:
    """Paid. Refuses to sample once the meter reaches its cap."""
    paid = True

    def __init__(self, client, codec, meter, temperature=1.0):
        self.client, self.codec, self.meter, self.temperature = client, codec, meter, temperature

    def sample(self, prompt, max_tokens, seed, ep):
        from tinker import types
        worst = (len(prompt) * self.meter.prices["prefill"] + max_tokens * self.meter.prices["sample"]) / 1e6
        with self.meter.hold(worst):
            res = self.client.sample(
                prompt=types.ModelInput.from_ints(prompt), num_samples=1,
                sampling_params=types.SamplingParams(max_tokens=max_tokens, temperature=self.temperature,
                                                     stop=self.codec.stop)).result()
            seq = res.sequences[0]
            hit = res.prompt_cache_hit_tokens or 0
            self.meter.add(prefill=len(prompt) - hit, cached=hit, sample=len(seq.tokens))
        return Sample(list(seq.tokens), list(seq.logprobs or []), seq.stop_reason == "length")


def need_permission_to_spend(args):
    """Paid runs need all three: --live, an explicit --max-usd, and a key."""
    if not args.live:
        raise SystemExit("This would spend money. Add --live --max-usd N once the project card is approved.")
    if args.max_usd is None or args.max_usd <= 0:
        raise SystemExit("Set --max-usd to a hard cap in dollars.")
    if not os.environ.get("TINKER_API_KEY"):
        raise SystemExit("TINKER_API_KEY is not set.")

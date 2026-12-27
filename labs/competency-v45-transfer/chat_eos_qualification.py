"""Conservative qualification of a simple explicit chat terminal, no inference.

A declared EOS mismatch alone is insufficient to justify an experimental
generation-policy change. Observe the actual rendered AND tokenized final
assistant message for fixed public synthetic controls. Unsupported templates
abstain; this is not a general Jinja parser or model-quality measurement.
"""
from dataclasses import dataclass

CONTROLS = ("731", "2048", "decimal 93")
MAX_IDS = 512
MAX_TEXT = 16384


@dataclass(frozen=True)
class Qualification:
    qualified: bool
    reason: str
    observed_controls: int
    candidate_eos: tuple[int, ...] | None = None


def _id(x):
    return type(x) is int and 0 <= x < 2**31


def qualify_chat_eos(legacy_eos, declared_eos, pad_id, special_ids, eos_text,
                     render, encode, decode):
    """Call trusted local tokenizer adapters only; return sanitized evidence.

    render(messages, add_generation_prompt, tokenize) returns str or token IDs.
    encode(text) returns IDs without automatically added specials.
    decode(ids) preserves special tokens and disables cleanup. No contents or
    token sequences are returned. The original EOS set is not mutated.
    """
    passed = 0

    def reject(reason):
        return Qualification(False, reason, passed)

    def ids(values):
        if not isinstance(values, (tuple, list)) or not 1 <= len(values) <= MAX_IDS:
            raise ValueError("invalid_ids")
        if not all(_id(x) for x in values):
            raise ValueError("invalid_ids")
        return tuple(values)

    def string(value):
        if not isinstance(value, str) or not 0 < len(value) <= MAX_TEXT:
            raise ValueError("invalid_render")
        return value

    try:
        legacy = ids(legacy_eos)
        if (len(set(legacy)) != len(legacy) or not _id(declared_eos)
                or not _id(pad_id) or not isinstance(eos_text, str)
                or not 0 < len(eos_text) <= 128 or eos_text.isspace()):
            return reject("invalid_metadata")
        if (not isinstance(special_ids, (list, tuple, set, frozenset))
                or len(special_ids)>8192 or not all(_id(x) for x in special_ids)):
            return reject("invalid_metadata")
        special = set(special_ids)
        if declared_eos not in special or not set(legacy) <= special:
            return reject("not_special")
        if declared_eos == pad_id and declared_eos not in legacy:
            return reject("new_eos_is_pad")
        if ids(encode(eos_text)) != (declared_eos,) or decode([declared_eos]) != eos_text:
            return reject("marker_id_mismatch")
        for value in CONTROLS:
            messages = [{"role": "system", "content": "Copy a public literal."},
                        {"role": "user", "content": value}]
            prefix = string(render(messages, True, False))
            prompt_ids = ids(render(messages, True, True))
            if ids(encode(prefix)) != prompt_ids:
                return reject("prompt_tokenization_mismatch")
            closed = messages + [{"role": "assistant", "content": value}]
            full = string(render(closed, False, False))
            full_ids = ids(render(closed, False, True))
            expected = prefix + value + eos_text
            if not full.startswith(expected) or full[len(expected):].strip():
                return reject("assistant_close_not_proven")
            if ids(encode(full)) != full_ids or full_ids[:len(prompt_ids)] != prompt_ids:
                return reject("assistant_token_boundary_unproven")
            tail = full_ids[len(prompt_ids):]
            if tail.count(declared_eos) != 1:
                return reject("assistant_terminal_count")
            pos = tail.index(declared_eos)
            payload = tail[:pos]
            suffix = tail[pos+1:]
            if not payload or any(t in special or t==pad_id for t in payload):
                return reject("assistant_control_payload")
            if any(t in special or t==pad_id for t in suffix):
                return reject("assistant_control_suffix")
            if decode(list(payload)) != value or (suffix and decode(list(suffix)).strip()):
                return reject("assistant_token_content_mismatch")
            passed += 1
        return Qualification(True, "already_declared" if declared_eos in legacy else "explicit_terminal_observed",
                             passed, tuple(sorted(set(legacy)|{declared_eos})))
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, RuntimeError, OverflowError):
        return reject("tokenizer_contract_failed")

"""Vision-language model from Hugging Face, run on the CPU."""

from typing import Any

import torch
from huggingface_hub import hf_hub_download
from PIL import Image as PillowImage
from transformers import (
    Lfm3VlForConditionalGeneration,
    Lfm3VlProcessor,
    PreTrainedTokenizerFast,
    Qwen2VLImageProcessor,
    Qwen3VLVideoProcessor,
)
from transformers.utils import logging

from langgrasp.config import ModelConfig
from langgrasp.language.reasoning import EXAMPLES, INSTRUCTION, parse_names
from langgrasp.perception.base import Image

MAX_NEW_TOKENS = 16
MAX_HALF_TOKENS = 8  # measured on an i5-7300HQ, see HalfLinear

logging.set_verbosity_error()
logging.disable_progress_bar()


class HalfLinear(torch.nn.Module):
    """Linear layer with 16-bit weights that is fast on CPUs without 16-bit instructions.

    The multiplication is fast in 16 bit for single tokens, where memory is the limit. For long
    inputs it is many times slower than in 32 bit, so there the weights are expanded first.
    """

    def __init__(self, linear: torch.nn.Linear) -> None:
        super().__init__()
        self.weight = linear.weight
        self.bias = linear.bias

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        linear = torch.nn.functional.linear
        if x[..., 0].numel() <= MAX_HALF_TOKENS:
            y = linear(x.to(self.weight.dtype), self.weight).float()
        else:
            y = linear(x.float(), self.weight.float())
        return y if self.bias is None else y + self.bias.float()


def use_half_linear(module: torch.nn.Module) -> None:
    """Replace all linear layers. Everything else is small and runs in 32 bit."""
    for name, child in module.named_children():
        if type(child) is torch.nn.Linear:
            setattr(module, name, HalfLinear(child))
            continue
        use_half_linear(child)
        if isinstance(child, torch.nn.Embedding):
            continue
        for parameter in child.parameters(recurse=False):
            parameter.data = parameter.data.float()
        for key, buffer in list(child.named_buffers(recurse=False)):
            if buffer.is_floating_point():
                setattr(child, key, buffer.float())


class Lfm3Reasoner:
    def __init__(self, model: str, revision: str) -> None:
        # The automatic loader wants to run code from the model repository. The library contains
        # the same classes, so the processor is put together from them.
        options = {"revision": revision}
        template = hf_hub_download(model, "chat_template.jinja", **options)
        with open(template, encoding="utf-8") as file:
            self._processor = Lfm3VlProcessor(
                Qwen2VLImageProcessor.from_pretrained(model, **options),
                PreTrainedTokenizerFast.from_pretrained(model, **options),
                Qwen3VLVideoProcessor.from_pretrained(model, **options),
                chat_template=file.read(),
            )
        self._model = Lfm3VlForConditionalGeneration.from_pretrained(
            model, dtype=torch.bfloat16, **options
        ).eval()
        use_half_linear(self._model)

    @torch.inference_mode()
    def name_objects(self, request: str, rgb: Image | None = None) -> list[str]:
        inputs = self._processor.apply_chat_template(
            _messages(request, rgb),
            add_generation_prompt=True,
            enable_thinking=False,
            tokenize=True,
            return_dict=True,
            return_tensors="pt",
        )
        output = self._model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
        answer = output[0, inputs["input_ids"].shape[1] :]
        return parse_names(self._processor.decode(answer, skip_special_tokens=True))


def _messages(request: str, rgb: Image | None) -> list[dict[str, Any]]:
    def message(role: str, *content: dict[str, Any]) -> dict[str, Any]:
        return {"role": role, "content": list(content)}

    def text(value: str) -> dict[str, Any]:
        return {"type": "text", "text": value}

    messages = [message("system", text(INSTRUCTION))]
    for question, answer in EXAMPLES:
        messages += [message("user", text(question)), message("assistant", text(answer))]
    if rgb is None:
        return [*messages, message("user", text(request))]
    image = {"type": "image", "image": PillowImage.fromarray(rgb)}
    question = f"{request} (choose from the objects in the picture)"
    return [*messages, message("user", image, text(question))]


def load_reasoner(config: ModelConfig) -> Lfm3Reasoner:
    return Lfm3Reasoner(config.model, config.revision)

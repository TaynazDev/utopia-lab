"""Small device helpers the copied network code needs (in place of audio-separator's)."""

from contextlib import nullcontext

import torch


def should_fallback_to_cpu_for_complex_ops(device: torch.device) -> bool:
    """Apple's GPU (MPS) can't do every complex-number op the STFT needs, so do those on the CPU."""
    return device.type == "mps"


def autocast_disabled(device: torch.device):
    if device.type in ("cuda", "cpu"):
        return torch.autocast(device_type=device.type, enabled=False)
    return nullcontext()

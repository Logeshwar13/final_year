"""DTransformer architecture: Part-Attention Network (PANet) + Spatial-Temporal Transformer (STformer).

Implements the two-stream spatio-temporal engagement model described in
FocusLearn (Section 1.5, Fig. 1.1, Su et al. 2024):
1. Early convolutional stem extracts local facial feature maps from frames.
2. Part-Attention Network (PANet) applies three learnable part-attention branches
   isolating anatomically salient facial sub-regions (eyes, eyebrows, mouth)
   while suppressing background clutter.
3. Spatial-Temporal Transformer (STformer) tokenizes part embeddings across
   consecutive frames into 3D spatio-temporal tokens and models long-range
   behavioral transitions via multi-head self-attention.
4. Classification & regression heads output 4-class DAiSEE logits
   (0: Very Low, 1: Low, 2: High, 3: Very High) and a continuous 0-100 score.
"""

from __future__ import annotations

from typing import Tuple

import torch
import torch.nn as nn


class EarlyConvStem(nn.Module):
    """Lightweight convolutional stem preserving spatial inductive bias."""

    def __init__(self, in_channels: int = 3, base_dim: int = 64, feat_dim: int = 128) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(in_channels, base_dim, kernel_size=3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(base_dim),
            nn.GELU(),
            nn.Conv2d(base_dim, base_dim, kernel_size=3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(base_dim),
            nn.GELU(),
            nn.Conv2d(base_dim, feat_dim, kernel_size=3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(feat_dim),
            nn.GELU(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class PartAttentionNetwork(nn.Module):
    """PANet: Isolates salient facial sub-regions (eyes, eyebrows, mouth) via spatial attention."""

    def __init__(self, feat_dim: int = 128, num_parts: int = 3, embed_dim: int = 128) -> None:
        super().__init__()
        self.num_parts = num_parts
        self.part_masks = nn.ModuleList(
            [
                nn.Sequential(
                    nn.Conv2d(feat_dim, feat_dim // 2, kernel_size=3, padding=1, bias=False),
                    nn.BatchNorm2d(feat_dim // 2),
                    nn.GELU(),
                    nn.Conv2d(feat_dim // 2, 1, kernel_size=1),
                )
                for _ in range(num_parts)
            ]
        )
        self.part_proj = nn.Linear(feat_dim, embed_dim)
        self.norm = nn.LayerNorm(embed_dim)

    def forward(self, feat_map: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """Extract part-attended embeddings.

        Args:
            feat_map: Tensor of shape (B*T, C, H, W)
        Returns:
            part_tokens: Tensor of shape (B*T, num_parts, embed_dim)
            attn_maps: Spatial attention weights (B*T, num_parts, H, W)
        """
        bt, c, h, w = feat_map.shape
        tokens = []
        maps = []
        flat_feat = feat_map.view(bt, c, h * w)

        for mask_head in self.part_masks:
            logits = mask_head(feat_map).view(bt, 1, h * w)
            weights = torch.softmax(logits, dim=-1)  # (B*T, 1, H*W)
            pooled = torch.bmm(weights, flat_feat.transpose(1, 2)).squeeze(1)  # (B*T, C)
            tokens.append(self.norm(self.part_proj(pooled)))
            maps.append(weights.view(bt, h, w))

        return torch.stack(tokens, dim=1), torch.stack(maps, dim=1)


class SpatialTemporalTransformer(nn.Module):
    """STformer: Multi-head self-attention across 3D spatio-temporal part tokens."""

    def __init__(
        self,
        embed_dim: int = 128,
        num_parts: int = 3,
        max_frames: int = 16,
        num_heads: int = 4,
        num_layers: int = 2,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        self.num_parts = num_parts
        self.cls_token = nn.Parameter(torch.zeros(1, 1, embed_dim))
        self.temporal_pos = nn.Parameter(torch.randn(1, max_frames, 1, embed_dim) * 0.02)
        self.part_pos = nn.Parameter(torch.randn(1, 1, num_parts, embed_dim) * 0.02)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=embed_dim,
            nhead=num_heads,
            dim_feedforward=embed_dim * 4,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.norm = nn.LayerNorm(embed_dim)

    def forward(self, part_tokens: torch.Tensor) -> torch.Tensor:
        """Encode (B, T, P, D) tokens into a unified sequence embedding (B, D)."""
        b, t, p, d = part_tokens.shape
        x = part_tokens + self.temporal_pos[:, :t, :, :] + self.part_pos[:, :, :p, :]
        x = x.reshape(b, t * p, d)

        cls = self.cls_token.expand(b, -1, -1)
        x = torch.cat([cls, x], dim=1)  # (B, 1 + T*P, D)
        x = self.encoder(x)
        return self.norm(x[:, 0, :])


class DTransformer(nn.Module):
    """Full DTransformer engagement backbone (EarlyConv + PANet + STformer)."""

    def __init__(
        self,
        feat_dim: int = 128,
        embed_dim: int = 128,
        num_parts: int = 3,
        max_frames: int = 16,
        num_classes: int = 4,
        num_heads: int = 4,
        num_layers: int = 2,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        self.stem = EarlyConvStem(in_channels=3, base_dim=64, feat_dim=feat_dim)
        self.panet = PartAttentionNetwork(feat_dim=feat_dim, num_parts=num_parts, embed_dim=embed_dim)
        self.stformer = SpatialTemporalTransformer(
            embed_dim=embed_dim,
            num_parts=num_parts,
            max_frames=max_frames,
            num_heads=num_heads,
            num_layers=num_layers,
            dropout=dropout,
        )
        self.classifier = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(embed_dim, num_classes),
        )

    def forward(self, video_clip: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Forward pass on a batch of video tubes.

        Args:
            video_clip: Tensor of shape (B, T, 3, H, W)
        Returns:
            logits: (B, 4) DAiSEE engagement level logits (0..3)
            continuous_score: (B,) expected engagement score in [0, 100]
            part_attn: (B, T, num_parts, H', W') spatial attention maps
        """
        b, t, c, h, w = video_clip.shape
        x = video_clip.reshape(b * t, c, h, w)
        feat = self.stem(x)
        part_tokens, attn_maps = self.panet(feat)

        _, p, d = part_tokens.shape
        part_tokens = part_tokens.view(b, t, p, d)
        seq_emb = self.stformer(part_tokens)

        logits = self.classifier(seq_emb)
        probs = torch.softmax(logits.float(), dim=-1)
        level_weights = torch.tensor([15.0, 42.0, 74.0, 96.0], device=probs.device, dtype=probs.dtype)
        continuous_score = torch.sum(probs * level_weights, dim=-1)

        _, _, fh, fw = feat.shape
        return logits, continuous_score, attn_maps.view(b, t, p, fh, fw)

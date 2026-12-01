"""Small CRNN: conv layers over the spectrogram, a bidirectional GRU over time, two heads
(frame = is the pitch sounding, onset = does a note start here)."""

import torch
import torch.nn as nn

from .labels import BINS_PER_SEMITONE, N_PITCH


class CRNN(nn.Module):
    def __init__(self, ch: int = 32, hid: int = 128):
        super().__init__()
        self.cfg = {"ch": ch, "hid": hid}
        c1 = max(ch // 2, 4)
        self.conv = nn.Sequential(
            nn.Conv2d(1, c1, 3, padding=1), nn.BatchNorm2d(c1), nn.ReLU(),
            nn.MaxPool2d((BINS_PER_SEMITONE, 1)),            # 147 bins -> 49 (one per semitone)
            nn.Conv2d(c1, ch, 3, padding=1), nn.BatchNorm2d(ch), nn.ReLU(),
            nn.Conv2d(ch, ch, 3, padding=1), nn.BatchNorm2d(ch), nn.ReLU(),
            nn.Dropout2d(0.1),
        )
        self.fc = nn.Linear(ch * N_PITCH, 2 * hid)
        self.gru = nn.GRU(2 * hid, hid, num_layers=2, batch_first=True, bidirectional=True, dropout=0.2)
        self.frame_head = nn.Linear(2 * hid, N_PITCH)
        self.onset_head = nn.Linear(2 * hid, N_PITCH)

    def forward(self, x):
        """x: (B, 1, N_BINS, T) -> two logit tensors, each (B, N_PITCH, T)."""
        h = self.conv(x)                                      # (B, ch, 49, T)
        B, C, F, T = h.shape
        h = h.permute(0, 3, 1, 2).reshape(B, T, C * F)        # (B, T, ch*49)
        h = torch.relu(self.fc(h))
        h, _ = self.gru(h)                                    # (B, T, 2*hid)
        return self.frame_head(h).transpose(1, 2), self.onset_head(h).transpose(1, 2)


def load_model(path: str, device: str = "cpu") -> "CRNN":
    ck = torch.load(path, map_location=device)
    m = CRNN(**ck["cfg"]).to(device)
    m.load_state_dict(ck["model"])
    m.eval()
    return m

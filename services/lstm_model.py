"""Compact NumPy LSTM for next-step sequence forecasting."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40.0, 40.0)))


@dataclass
class LSTMConfig:
    input_size: int = 1
    hidden_size: int = 16
    learning_rate: float = 0.01
    epochs: int = 40
    batch_size: int = 32
    seed: int = 42
    clip_norm: float = 5.0


class MiniLSTM:
    """Single-layer LSTM + linear head trained with Adam on MSE."""

    def __init__(self, config: LSTMConfig | None = None) -> None:
        self.cfg = config or LSTMConfig()
        rng = np.random.default_rng(self.cfg.seed)
        h = self.cfg.hidden_size
        d = self.cfg.input_size
        scale = 1.0 / np.sqrt(h + d)

        # Combined gate weights: [f, i, g, o]
        self.W = rng.normal(0.0, scale, size=(4 * h, h + d))
        self.b = np.zeros(4 * h)
        self.Wy = rng.normal(0.0, 0.1, size=(1, h))
        self.by = np.zeros(1)

        # Adam state
        self._m = {k: np.zeros_like(v) for k, v in self._params().items()}
        self._v = {k: np.zeros_like(v) for k, v in self._params().items()}
        self._t = 0

    def _params(self) -> dict[str, np.ndarray]:
        return {"W": self.W, "b": self.b, "Wy": self.Wy, "by": self.by}

    def forward(self, x: np.ndarray) -> tuple[float, list[dict[str, np.ndarray]]]:
        """Forward one sequence x shape (T, input_size). Returns y_hat and cache."""
        h = self.cfg.hidden_size
        ht = np.zeros(h)
        ct = np.zeros(h)
        cache: list[dict[str, np.ndarray]] = []
        for t in range(x.shape[0]):
            xt = x[t]
            zh = np.concatenate([ht, xt])
            gates = self.W @ zh + self.b
            f = _sigmoid(gates[0:h])
            i = _sigmoid(gates[h : 2 * h])
            g = np.tanh(gates[2 * h : 3 * h])
            o = _sigmoid(gates[3 * h : 4 * h])
            c_prev = ct
            ct = f * c_prev + i * g
            tanh_c = np.tanh(ct)
            ht = o * tanh_c
            cache.append(
                {
                    "zh": zh,
                    "f": f,
                    "i": i,
                    "g": g,
                    "o": o,
                    "c_prev": c_prev,
                    "ct": ct,
                    "tanh_c": tanh_c,
                    "ht": ht,
                    "xt": xt,
                }
            )
        y_hat = float((self.Wy @ ht + self.by)[0])
        return y_hat, cache

    def predict(self, x: np.ndarray) -> float:
        y_hat, _ = self.forward(x)
        return y_hat

    def _backward(
        self, cache: list[dict[str, np.ndarray]], dy: float
    ) -> dict[str, np.ndarray]:
        h = self.cfg.hidden_size
        dW = np.zeros_like(self.W)
        db = np.zeros_like(self.b)
        dWy = dy * cache[-1]["ht"].reshape(1, -1)
        dby = np.array([dy])
        dh_next = (self.Wy.T @ np.array([dy])).ravel()
        dc_next = np.zeros(h)

        for step in reversed(cache):
            o = step["o"]
            tanh_c = step["tanh_c"]
            f = step["f"]
            i = step["i"]
            g = step["g"]
            c_prev = step["c_prev"]
            zh = step["zh"]

            do = dh_next * tanh_c
            dc = dh_next * o * (1.0 - tanh_c**2) + dc_next
            df = dc * c_prev
            di = dc * g
            dg = dc * i
            dc_prev = dc * f

            gates = np.concatenate(
                [
                    df * f * (1.0 - f),
                    di * i * (1.0 - i),
                    dg * (1.0 - g**2),
                    do * o * (1.0 - o),
                ]
            )
            dW += np.outer(gates, zh)
            db += gates
            dzh = self.W.T @ gates
            dh_next = dzh[:h]
            dc_next = dc_prev

        return {"W": dW, "b": db, "Wy": dWy, "by": dby}

    def _adam_update(self, grads: dict[str, np.ndarray]) -> None:
        self._t += 1
        lr = self.cfg.learning_rate
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        # global grad clip
        norm = float(np.sqrt(sum(float(np.sum(g * g)) for g in grads.values())))
        if norm > self.cfg.clip_norm and norm > 0:
            scale = self.cfg.clip_norm / norm
            grads = {k: g * scale for k, g in grads.items()}

        params = self._params()
        for key, g in grads.items():
            self._m[key] = beta1 * self._m[key] + (1 - beta1) * g
            self._v[key] = beta2 * self._v[key] + (1 - beta2) * (g * g)
            m_hat = self._m[key] / (1 - beta1**self._t)
            v_hat = self._v[key] / (1 - beta2**self._t)
            params[key] -= lr * m_hat / (np.sqrt(v_hat) + eps)

        self.W, self.b, self.Wy, self.by = params["W"], params["b"], params["Wy"], params["by"]

    def fit(
        self, x: np.ndarray, y: np.ndarray
    ) -> list[float]:
        """
        Train on sequences.
        x: (N, T, input_size), y: (N,)
        Returns mean loss per epoch.
        """
        n = x.shape[0]
        losses: list[float] = []
        idx = np.arange(n)
        rng = np.random.default_rng(self.cfg.seed)

        for _epoch in range(self.cfg.epochs):
            rng.shuffle(idx)
            epoch_loss = 0.0
            count = 0
            for start in range(0, n, self.cfg.batch_size):
                batch = idx[start : start + self.cfg.batch_size]
                grads = {k: np.zeros_like(v) for k, v in self._params().items()}
                for j in batch:
                    y_hat, cache = self.forward(x[j])
                    err = y_hat - float(y[j])
                    epoch_loss += 0.5 * err * err
                    count += 1
                    g = self._backward(cache, err)
                    for k in grads:
                        grads[k] += g[k]
                for k in grads:
                    grads[k] /= max(len(batch), 1)
                self._adam_update(grads)
            losses.append(epoch_loss / max(count, 1))
        return losses

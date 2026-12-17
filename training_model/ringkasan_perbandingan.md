## Metrik retrieval

| Metrik | Pretrained | Fine-tuned | Delta |
|---|---|---|---|
| Top-1 section | 0.1613 | 0.3871 | +0.2258 |
| Top-3 section | 0.4355 | 0.6935 | +0.2581 |
| Top-5 section | 0.6452 | 0.9355 | +0.2903 |
| MRR section | 0.3591 | 0.5811 | +0.2219 |
| Top-1 chapter | 0.7097 | 1.0000 | +0.2903 |
| Top-3 chapter | 0.8871 | 1.0000 | +0.1129 |

## Top-1 per bab

| Bab | Pretrained | Fine-tuned | Delta | n |
|---|---|---|---|---|
| fungsi | 0.167 | 0.333 | +0.167 | 6 |
| list-dan-dictionary | 0.000 | 0.438 | +0.438 | 16 |
| percabangan | 0.167 | 0.333 | +0.167 | 12 |
| perulangan | 0.071 | 0.214 | +0.143 | 14 |
| variabel-dan-tipe-data | 0.429 | 0.571 | +0.143 | 14 |

## Top-1 per kategori

| Kategori | Pretrained | Fine-tuned | Delta | n | Win | Loss |
|---|---|---|---|---|---|---|
| confusion | 0.250 | 0.500 | +0.250 | 12 | 3 | 0 |
| error-based | 0.182 | 0.273 | +0.091 | 11 | 2 | 1 |
| formal | 0.077 | 0.385 | +0.308 | 13 | 4 | 0 |
| perbandingan | 0.214 | 0.429 | +0.214 | 14 | 4 | 1 |
| santai | 0.083 | 0.333 | +0.250 | 12 | 3 | 0 |

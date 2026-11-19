# Bank-conflict study (measured in RTL, self-checked against the model)

| Workload | Linear (cycles) | XOR swizzle (cycles) |
|---|---|---|
| contiguous | 1 | 1 |
| stride_2 | 2 | 1 |
| stride_4 | 4 | 1 |
| stride_8 | 8 | 1 |
| stride_16 | 16 | 1 |
| stride_32 | 32 | 1 |
| stride_64 | 32 | 2 |
| stride_128 | 32 | 4 |
| stride_3 | 1 | 3 |
| stride_17 | 1 | 2 |
| stride_31 | 1 | 31 |
| stride_33 | 1 | 32 |
| column_read | 32 | 1 |
| padded_column | 1 | 8 |
| random | 4 | 4 |
| hot_bank | 32 | 32 |

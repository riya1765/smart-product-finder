# Four search modes compared

5000 products, 100 test queries, 2026-12-25. Machine: Intel(R) Xeon(R) Processor @ 2.10GHz, Linux.

Quality: 64 final queries whose results were marked by the AI model openai/gpt-oss-120b (2 = correct, 1 = partly, 0 = wrong). One query changes Hit Rate@5 by 1.6 points, so small differences mean little.

Compared with 167 marks by a person: same mark 121 of 167 (72.5%), same decision on 'correct or not' 147 of 167 (88.0%), kappa 0.47.

| Mode | Hit Rate@5 | MRR@5 | NDCG@5 | p50 | p95 |
|---|---|---|---|---|---|
| keyword | 0.781 | 0.743 | 0.716 | 8.0 ms | 18.0 ms |
| vector | 0.781 | 0.701 | 0.693 | 8.8 ms | 23.3 ms |
| hybrid | 0.797 | 0.726 | 0.724 | 13.2 ms | 37.4 ms |
| hybrid_rerank | 0.828 | 0.788 | 0.783 | 246.2 ms | 370.4 ms |

Hit Rate@5 by query type (queries with a correct result / queries):

| Mode | brand | description | hinglish | limits | spelling |
|---|---|---|---|---|---|
| keyword | 13/13 | 9/13 | 7/12 | 10/13 | 11/13 |
| vector | 13/13 | 8/13 | 6/12 | 12/13 | 11/13 |
| hybrid | 13/13 | 9/13 | 7/12 | 11/13 | 11/13 |
| hybrid_rerank | 13/13 | 8/13 | 7/12 | 13/13 | 12/13 |

Saying "no good match", with a cut-off chosen on the tuning queries:

| Mode | No-match queries refused (good) | Real queries refused (bad) | Results outside the price limit |
|---|---|---|---|
| keyword | 8 of 11 | 19 of 64 | 0 of 99 |
| vector | 9 of 11 | 15 of 64 | 0 of 110 |
| hybrid | 8 of 11 | 13 of 64 | 0 of 110 |
| hybrid_rerank | 9 of 11 | 15 of 64 | 0 of 110 |

Check: Hit Rate@5 on the 13 final queries that a person also marked:

| Mode | With the AI marks | With the person's marks |
|---|---|---|
| keyword | 10/13 | 11/13 |
| vector | 11/13 | 13/13 |
| hybrid | 11/13 | 12/13 |
| hybrid_rerank | 11/13 | 12/13 |

Speed: from typed text to ranked product IDs, 400 timed searches per mode after warm-up, one user, database on the same machine, no LLM.

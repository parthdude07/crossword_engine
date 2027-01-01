# What the creator learned

The creator builds eight crossing entries from the day's headlines and article details. A bounded backtracking search explores different mixes of both. It rejects illegal crossings and side-by-side contact, then scores complete grids using estimated solve probabilities. Its objective weights both the total squared distance outside 5–6 and the worst persona's expected penalty.

I chose cloze clues and lexical retrieval so every guess can be audited against the text available to that reader. The engine uses supplied candidate annotations when available and ranks words from the text otherwise. A missing word and its surrounding news detail form a clue. Generating grids with a language model would still require a structural solver or repair step. A larger learned player would introduce another source of variation into a five-round experiment.

All four feature groups started with a 70% solve estimate. Each attempted entry updated its group's success or failure count. Across the five rounds, the estimated probability for an outside-specialty headline ended at 98%, and for an outside-specialty article detail at 3%. Early exits leave unseen entries unlabeled.

## Held-out results

Scores are sports / entertainment / current affairs, out of eight. Both policies chose from identical candidate layouts for each date. The player and trained policy stayed fixed throughout evaluation.

| Day | Initial creator | Trained creator |
|---|---|---|
| 2026-12-29 | 7 / 6 / 7 | 5 / 5 / 6 |
| 2026-12-30 | 3 / 4 / 3 | 4 / 4 / 6 |
| 2026-12-31 | 4 / 4 / 6 | 4 / 4 / 6 |

The initial policy reached the target in **2/9** plays and the trained policy in **5/9**. Total squared distance outside the band changed from **13 to 4** (lower is better). Three editions and one fixed player give limited evidence about performance on new readers.

## Limits

The player retrieves matching phrases, uses confirmed letters, and attempts its most confident guess first. Human players bring outside knowledge, recognize paraphrases, revisit guesses, and can carry incorrect crossing letters. The selector approximates solves as independent and omits give-up streaks in its prediction. The referee enforces those streaks during actual play. Specialists read the supplied article bodies. The bundled real-news experiment uses short factual summaries.

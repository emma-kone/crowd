# Crowd: design, limits and AI log

**Solution:** Crowd turns raw patient files into a clean, private dataset. A researcher asks a question and gets a number, never a person.

**Question:** adults starting metformin, with type 2 diabetes and an HbA1c above 5.7% on a later day. **Answer: 66 patients.** SQL, SQL on shifted dates and a separate Python recount agree. Each step leaves 382 patients (diabetes), 215 (metformin), 66 (HbA1c). The adult step removes fewer than 10, so it stays hidden. Same-day tests do not count.

## Design
One command checks each line, cleans dates, drugs and units, replaces identities, shifts dates, answers, then searches its own outputs for real identities. Files appear only if every check passes. DuckDB handles 1.9 million rows on a laptop with no server. Rules sit in one file, each with its reason. A row is rejected only when keeping it would mean guessing; otherwise it is corrected or kept, and counted. The most useful finding: 12,773 blood panels had the total protein and globulin units swapped. Converting the values would have been wrong; the labels were at fault.

**Privacy.** The API returns totals only. Answers from 0 to 9 get the same refusal. Gaps under 10 between steps are hidden, and choices held by fewer than 10 patients are refused everywhere, because "common or rare" minus "common" reveals the rare group.

## Several queries that together reveal one person
"Women over 50" minus "women over 51" can isolate one person, although each answer is allowed. Today Crowd blocks this inside one question and across data updates, **not across different questions**. I would add, in this order: (1) named accounts and a permanent log of answered questions; (2) refusal when a new group differs from an already answered one by 1 to 9 patients, checked on the private rows; (3) fixed age bands instead of any age; (4) a small random error, the same each time a question is repeated, with a limited budget per researcher (differential privacy). Step 2 alone is not enough: three or more questions can be combined, and a refusal is itself a hint. That is why step 4 matters.

## My own features
**A gate against leaks.** Removing the name column is not enough when a name is typed in a drug field. The gate looks for every real name, address and ID in every output, and blocks publication. **Followed groups.** A researcher picks groups to watch, and a change shows only once it covers 10 patients. The idea came from asking what a researcher does after the first answer: new data arrives, and comparing yesterday's total with today's would expose the newcomer.

## Limits
- The private file still has one row per made-up patient. Someone who holds the raw files could match rows by their sequence of results. It must stay on the server.
- The gate finds full names, addresses and IDs. It misses a surname alone or a misspelt name.
- The memory of published totals is lost when the server restarts. There are no accounts.
- Some extreme results are kept as received (creatinine up to 89 mg/dL): I had no medical basis to reject them.

## Left out, and why
Access to rows, exports and charts by patient: each opens a way to recognise someone. "Without disease X" in searches: the tool says it was not used. AI for counting: a small model can invent numbers. The optional local AI only translates everyday words into search terms. The researcher clicks to accept.

## AI log
I used Claude for the design mockups, the code, the tests and these texts. I chose the direction and corrected it.

| What the AI got wrong | What changed |
|---|---|
| Built the tool around metformin only, with a separate answer screen that repeated the first | I asked for free search on any criterion and one screen. I also chose the followed groups, the menus and the icons |
| Showed rises of 6 and 7 patients in a mockup, against our own rule of 10, and bars that exaggerated a rise | Rejected. Small changes are now hidden, and bars start at zero |
| Its sentence reader silently ignored "obese" and "COPD", so the total looked right and was wrong | Every word not understood is shown |
| Trusted the database to skip bad CSV lines. A stray quote swallowed good rows, and line numbers were wrong | A test caught it. Replaced by our own line check |
| Added an AI summary of the followed groups, which wrote "11 new cases" for 11 more patients in the data | I found it useless, as the numbers were already on screen. Removed |
| Let the local model pick drugs one by one: it listed vitamin K as a blood thinner | It now picks a family, from a fixed list of drugs |
| Wrote an interface that was blank on Windows | Found by running it. Fixed, with a test |

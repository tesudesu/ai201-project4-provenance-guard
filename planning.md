# Planning Spec

## Structure

**Detection signals**

My 2 signals are:

1. LLM-based classification: Uses Groq to assess whether the text is likely human-written or AI generated, considers the overall semantics and writing patterns. The output is a probability between 0 (human-written) and 1 (AI generated).

2. Stylometric heuristics: Assesses the sentence-length burstiness and lexical diversity of the text. Each is a score between 0 and 1. The output is the average of them. 

I will combine the two scores using a weighted average, e.g. 0.7 * llm + 0.3 * heuristic. The LLM score may be weighted higher if one believes it's more accurate.

**Uncertainty representation**

The confidence score indicates the system's confidence of whether the writing is AI generated. A confidence score of 0.6 means the system leans toward AI generated. The raw signal outputs are mapped to a confidence score by taking their weighted average. The thresholds are arbitrary, but I'll set a score of under 0.4 as likely human written, between 0.4 and 0.6 as uncertain, and over 0.6 as likely AI. 

**Transparency label design**

High-confidence AI result (score >= 0.6): Likely AI-generated

High-confidence human result (score <= 0.4): Likely human-written

Uncertain (0.4 < score < 0.6): Uncertain

**Appeals workflow**

Anyone who submitted text can submit an appeal. They can appeal by clicking an appeal button after getting the results. They can include an optional reason for the appeal. When an appeal is submitted, the system would change the status of the text to "under_review" and log the appeal information. When a human reviewer opens the appeal queue, they would see the original text, the judge's score, the user's appeal reason (if provided) and can either approve or deny the appeal. 

**Anticipated edge cases**

1. A formal, human-written academic text might score as AI-generated.

2. An AI-generated text that uses informal language, chat-speak, etc. to imitate human language might score as human-written.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Browser / Client                     │
│                                                             │
│   [Text Input Form]                                         │
│         │                                                   │
│         │ POST /analyze                                     │
│         ▼                                                   │
│   [Results Page]                                            │
│     • Label ("Likely AI", "Likely Human", "Uncertain")      │
│     • Confidence score                                      │
│     • [Appeal Button] ──────────────────────┐               │
│                                             │               │
└─────────────────────────────────────────────┼───────────────┘
                                              │ POST /appeal
                                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       Flask App                             │
│                                                             │
│  /analyze endpoint                                          │
│    │                                                        │
│    ├──► Signal 1: Groq LLM call → p_llm ∈ [0,1]             │
│    ├──► Signal 2: Stylometric heuristic → p_heur ∈ [0,1]    │
│    └──► Combiner                                            │
│           ├─ score = 0.7*p_llm + 0.3*p_heur                 │
│           └─► Label                                         │
│                  ≤ 0.4  → "Likely Human"                    │
│                  0.4–0.6 → "Uncertain"                      │
│                  ≥ 0.6  → "Likely AI"                       │
│                                                             │
│  /appeal endpoint                                           │
│    └──► Logs to appeals queue                               │
│    └──► Status → "under_review"                             │
│                                                             │
│  /appeals/queue  (human reviewer UI)                        │
│    └──► Original text, score, appeal reason                 │
│    └──► [Approve] / [Deny]                                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────┐
│   Groq API      │
└─────────────────┘
```

On the UI, the user can submit a text and get a confidence score indicating whether the text is likely to be AI-generated. After getting the results, the user has the option to appeal. If the text is appealed, it would be added to a queue for a human reviewer to either approve or deny the appeal. 

## AI Tool Plan

**M3 (submission endpoint + first signal):** I will give Claude my Detection signals section and the architecture diagram and ask it to generate a Flask app skeleton implementing the first signal. I will test the first signal with a few inputs. 

**M4 (second signal + confidence scoring):** I will give Claude my Detection signals section and the architecture diagram and ask it to implement the second signal. I will test the scoring with a few inputs and see if I get expected results. 

**M5 (production layer):** I will give Claude my labels and the architecture diagram and ask it to add the labels and implement the appeal workflow. I will test with inputs to check that all three label variants are reachable and that an appeal updates status correctly.
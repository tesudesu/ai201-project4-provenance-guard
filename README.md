## Architecture overview

A submission goes through the `/analyze` endpoint, where it is scored by two signals. A weighted average of the two scores is taken to produce a confidence score. That confidence score is mapped to a transparency label. The result is logged. A user can appeal via `/appeal`, which changes the record's status to `under_review` and logs the appeal.

```
                          ┌─────────────────────────┐
                          │   Client (curl / HTTP)  │
                          │   sends JSON requests   │
                          └────────────┬────────────┘
                                       │
                                       ▼
┌──────────────────────────────────────────────────────────────────┐
│                        Flask App  (app.py, :5001)                  │
│                                                                    │
│   Flask-Limiter (in-memory, per client IP)                        │
│   ┌──────────────────────────────────────────────────────────┐  │
│   │  POST /analyze   10/min, 100/hr                            │  │
│   │  POST /appeal     5/min,  30/hr                            │  │
│   │  GET  /log       30/min                                    │  │
│   └──────────────────────────────────────────────────────────┘  │
│                                                                    │
│  POST /analyze                                                     │
│    │                                                               │
│    ├─► signals/llm.py:get_llm_score ──────────► Groq API (extern) │
│    │        returns p_llm ∈ [0,1]                                  │
│    │                                                               │
│    ├─► signals/heuristic.py:get_heuristic_score   (pure Python)   │
│    │        avg(burstiness, lexical_diversity) = p_heur ∈ [0,1]   │
│    │                                                               │
│    └─► Combiner  (in app.py)                                       │
│           score = 0.7·p_llm + 0.3·p_heur                          │
│           disagreement = |p_llm − p_heur| > 0.4                    │
│           label: ≤0.4 human · 0.4–0.6 uncertain · ≥0.6 AI          │
│                  (disagreement → forced "Uncertain")               │
│           │                                                        │
│           └─► log_entry(...)  ──┐                                  │
│                                 │                                  │
│  POST /appeal                   │                                  │
│    │  {content_id, creator_reasoning}                             │
│    ├─► update_status(content_id, "under_review") ─┤               │
│    └─► log_entry(appeal + original_decision)  ────┤               │
│                                 │                                  │
│  GET /log ──► get_log() ────────┤                                  │
│                                 │                                  │
└─────────────────────────────────┼──────────────────────────────────┘
                                  │
                                  ▼
                    ┌──────────────────────────────┐
                    │  audit.py  →  audit_log.jsonl │
                    │  (append-only JSONL = storage)│
                    │                               │
                    │  log_entry / get_log          │
                    │  update_status (rewrites file)│
                    └──────────────────────────────┘
```

## Detection signals

My 2 signals are:

1. LLM-based classification: Uses Groq to assess whether the text is likely human-written or AI generated, considers the overall semantics and writing patterns. The output is a probability between 0 (human-written) and 1 (AI generated). I chose it because AI models may already have built-in knowledge on whether an input is likely human or AI generated. The limitation of using AI to test whether something is AI is that it is not completely accurate - if AI can reliably test whether something is AI produced, then AI would also find a way to get around it, which is circular. 

2. Stylometric heuristics: Assesses the sentence-length burstiness and lexical diversity of the text. Each is a score between 0 and 1. The output is the average of them. I chose it because it's distinct and more formulaic than AI-grading, which may give me a different view. The limitation of this is that it's simplistic.

## Confidence scoring

I combined the two scores using a weighted average: 0.7 * llm + 0.3 * heuristic. Claude suggested weighing the LLM higher since it may be more accurate. I validated that this is useful by testing various inputs. 

**High-confidence AI example:**

> "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment."

| Signal | Score |
|---|---|
| LLM (p_llm) | 0.8 |
| Stylometric (p_heur) | 0.2629 |
| Combined score | 0.6389 |
| **Label** | **Likely AI-generated** |

**High-confidence human example:**

> "ok so i finally tried that new ramen place downtown and honestly? underwhelming. the broth was fine but they put WAY too much sodium in it and i was thirsty for like three hours after. my friend got the spicy version and said it was better. probably won't go back unless someone drags me there"

| Signal | Score |
|---|---|
| LLM (p_llm) | 0.1 |
| Stylometric (p_heur) | 0.118 |
| Combined score | 0.1054 |
| **Label** | **Likely human-written** |

**Low-confidence (uncertain) example:**

> "Sleep is important for health, but most people do not get enough of it. Research suggests that adults need seven to nine hours per night. Poor sleep has been linked to a range of negative outcomes, including reduced focus and higher stress levels. Despite this, many people sacrifice sleep for work or entertainment."

| Signal | Score |
|---|---|
| LLM (p_llm) | 0.7 |
| Stylometric (p_heur) | 0.3532 |
| Combined score | 0.596 |
| **Label** | **Uncertain** |

## Transparency label

High-confidence AI result (score >= 0.6): Likely AI-generated

High-confidence human result (score <= 0.4): Likely human-written

Uncertain (0.4 < score < 0.6): Uncertain

## Rate limiting

| Endpoint | Limits | Reasoning |
|---|---|---|
| `POST /analyze` | 10/min, 100/hr | This endpoint is relatively expensive because it calls the Groq API. Thus, a more stringent limit is set. |
| `POST /appeal` | 5/min, 30/hr | Appeals should be uncommon, so a very stringent limit is set to prevent abuse. |
| `GET /log` | 30/min | Read-only and cheap, so more lenient. |

These limits are implemented via Flask Limiter. They are per user based on the user's IP address.

## Known limitations

My system is likely to misclassify lightly edited AI output, e.g. "I've been thinking a lot about remote work lately. There are genuine tradeoffs — flexibility and no commute on one side, isolation and blurred work-life boundaries on the other. Studies show productivity varies widely by individual and role type." Ideally this should score somewhere in the middle, but my system classifies it as "Likely human-written" ("p_heur": 0.2612, "p_llm": 0.4, "score": 0.3584). This is a difficult content type to categorize because editing AI-generated text takes human discretion - there is no fixed way to edit it but different people will edit it based on their writing style and what they feel needs to be changed. So the result might look quite human even though the base template is AI. 

## Spec reflection

The spec helped me plan how to combine the two heuristic metrics and how to combine the scores from the two signals. After asking Claude, I went with equal weighting to combine the heuristic scores and unequal weighing to combine the signal scores. 

One way that my implementation diverged from the spec is that in the spec, I mentioned UI functionality (e.g. appeal by clicking a button). However, this current project only has the back-end. 

## AI usage 

I used Claude to help me design the architecture diagram, suggest to me how the scores should be weighed and what rate limits to use, and implement the functions and logic.

**Two instances when I revised or overrode AI output:**

1. I asked Claude to draw the initial architecture diagram for the spec. Initially, Claude showed the appeal workflow as a parallel step to the text submission step. I then told Claude that the appeal step should begin after the user gets the results, and Claude updated the image. 

2. When I asked Claude to draw the final architecture diagram based on the implementation, Claude included in the diagram an unused function in the code. I asked Claude about that function and then Claude suggested to remove it, which I agreed. Claude then updated the diagram.

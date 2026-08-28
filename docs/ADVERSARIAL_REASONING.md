# Adversarial legal reasoning

M4 is a bounded, conditional stage that runs only after M3 retains authority. It constructs a primary and opposing interpretation from the same issue packet, validates every authority ID against `retrieved_authorities`, checks direct referenced conflicts, identifies authority-linked material uncertainties, and creates a small set of conditional case-turn scenarios.

Evidence descriptions are never treated as inspected evidence. A scenario always traces `scenario → material fact → issue → retained authority`, uses no probabilities, and is not a prediction. Defaults: five material facts, three scenarios per issue, eight scenarios total. Direct loan/gift characterizations can be a fact-vs-fact contradiction; an unanswered gift-or-loan question is only uncertainty.

Unsupported M4 items are removed and recorded as warnings. Corpus gaps from M3 remain visible and are not filled from model memory.
# M5 regression

M4 grounding and evidence-description safety remain covered by the offline regression suite. Expanded corpus retrieval does not change authority-ID validation or scenario material-fact provenance.

## M8 relationships

Primary and opposing arguments remain separate nodes connected to their issue by `ARGUES_FOR` or `ARGUES_AGAINST`. Factual support uses case facts/evidence; legal support uses statute or precedent edges. Contradictions retain their typed references. Material facts connect to issues, while case-turn scenarios are marked hypothetical and connect through `CHANGES_IF`/`RELEVANT_TO`; they are never presented as current facts.

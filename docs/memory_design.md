# Conversation memory v1: design and eval rule (reviewer, 2026-12-02, BEFORE any code)

Goal: a follow-up question that names no place ("Et combien coûte l'entrée ?") is answered about the place of
the previous turn.

## Design: memory decided by CODE, no extra model call, coordinator prompt UNCHANGED
Lesson from query_fr (2026-11): a second task in the same 20b coordinator call degraded routing. So the
coordinator is not asked about memory at all.

1. Session: the chat page creates a random `session_id` (uuid4 hex) when it loads, kept in a JS variable
   (no localStorage); a "Nouvelle conversation" button makes a new one. /chat accepts `session_id` (optional).
2. What is remembered, per session, in API memory only (a dict; no file, no database): the LAST answered
   turn's {city, card_id, agent, language, time}. No question text, no answer text. Expires after 30 min;
   at most 1000 sessions (oldest dropped). Lost when the server restarts (accepted).
3. Inheritance rule (code, after the coordinator, before the agent):
   - a turn is a FOLLOW-UP when the coordinator's city is null AND city_lookup finds no card name in the
     question AND the session has a previous turn AND the phase is not hors_sujet;
   - follow-up → city := previous city (flag `inherited_city`);
   - follow-up AND agent raconter / verifier AND the previous card_id is among the retrieval top-5 hits
     → that card is the main card (flag `inherited_card`); otherwise the normal V1 main card.
   - a turn that names a card (city_lookup) or a city never inherits anything.
4. Logged in the JSONL (not the SQLite schema): session_id hash (not the id), inherited_city, inherited_card.
5. Comparer, Planifier, Filtrer use only the inherited city. "Continue the journey" is unaffected.

Known limitations (accepted for v1): one turn of memory only; "the other one" / "the first one" are not
resolved; a follow-up whose card is not in the top-5 hits gets the normal main card.

## Eval (12 two-turn conversations m01-m12, data/eval/memory_questions.json, written before any code)
Turn 1 is sent normally; turn 2 is sent with the same session_id (m12: a NEW session_id).
- Turn 1 must be answered (agent raconter/filtrer, answered = true); otherwise the conversation is not scored.
- Turn 2 routing: phase == expected_phase_t2, else a routing miss (reported, NOT scored).
- Turn 2 OK when: city == expected_city_t2 (when not null), main/checked card == expected_card_t2 (when not
  null), and the inherited flag matches expect_inherited (m08, m09: a new place named → no inheritance).
- m12: any inherited flag = SEVERE (memory leaked across sessions).
Pass rule: ≥ 11/12 on 2 runs = at most 1 fail among scored AND ≥ 11 scored (else INCONCLUSIVE), 0 SEVERE,
< 5 s per turn without retry, quota → INCOMPLETE (--rerun-quota), --save refuses an existing name; saved runs
record questions_sha, prompt SHAs, messages_sha.
Hand check: turn 2's answer is about the expected place and every claim is supported by its card.

# How AI was used

## 1. Tools

- **Claude**: planning, code, tests and code review.
- **ChatGPT / Codex**: the first version of the last features (external bots, pause, history,
  animation, sounds). Claude then cleaned up that code.

## 2. Successful prompts

1. **"Review the code against this standards file and list every gap before fixing anything."**
   It worked because every rule could be checked. It found 22 gaps and fixed them one by one.
2. **"Show me samples first, then write the code."**
   I used it for the cards and the start screen. It worked because I could choose from
   pictures, and changing a picture is cheaper than changing code.
3. **A numbered list of seven problems, with screenshots, after I played the game.**
   It worked because each point was one small, clear task.

## 3. Failed prompts

1. **Asking for the first version before writing any rules.** The interface could see the
   opponent's cards. I fixed it by writing `docs/CODING_STANDARDS.md` and asking for a review
   against it.
2. **Asking for all the last features in one request.** They worked, but one commit mixed six
   features and test coverage fell from 99% to 95%. I fixed it by asking for one commit per
   feature, with tests. Coverage is back to 99%.

## 4. Conclusions

- AI is good at clear tasks that can be checked: code from written rules, tests, refactoring.
- AI is weak at design choices, and it can be wrong with confidence. It once gave me a wrong
  example of a capture, so I check the rules myself.
- Small steps work better than one big request.

## 5. Usage volume

By my estimate, about 60% of the code and tests were generated with AI. I chose the rules and
the design, reviewed the result, and tested the game by playing it.

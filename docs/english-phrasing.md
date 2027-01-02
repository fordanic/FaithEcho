# FE-09 · Compare and rate English captions

The first review asks whether removing a few common hesitations and
restarts makes English easier to read without changing the message.
Swedish recognition and timing stay as they are. Both English versions
use the same translation. The candidate is a local edit, so the review
adds no provider calls and has no effect on phones or speech synthesis.

## Try it without credentials

Run `make run` and open [Compare English captions](http://127.0.0.1:8000/compare).
Use the arrows to revisit four fixed examples. The first and third show
edits. The second and fourth check that meaningful repetitions survive.
These examples are independent of the cycling sample on the attendee page.

## Review a service

1. Start `make sermon-server` with the usual host and region for your
   [recording](../README.md#rehearse-with-the-sample-sermon) or
   [Chrome tab](browser-capture.md). Normal live processing charges apply.
2. Open the printed `/compare` address before starting playback. Like the
   attendee page, it shows only new text. The Swedish and English updates
   can arrive separately. Give a phrase time to finish before judging it.
3. Switch off **Highlight edits** for a first reading. Choose **Hold text**
   to inspect a passage. The stream and any charges continue. **Resume live**
   returns to the latest text. Stop the publisher when finished.
4. Turn highlighting back on to see the words removed from the current
   English. Counts describe only the passage in view. The page keeps up
   to 2,400 characters per language in its rolling window. It clears even
   a held passage when the session expires or the connection is lost.

## Rate a passage

On an offline example or after **Hold text**, choose **Prefer current**,
**Prefer candidate** or **Tie**. Skip the passage if you cannot judge.
Flag any problems you noticed in the candidate, even if you preferred it.

- **Missed restart** means a false start or accidental repeat is still there.
- **Lost emphasis** means the edit removed a deliberate repetition.
- **Changed meaning** includes a lost negation, name, number or reference.

The totals update immediately. Changing your choice replaces the earlier
rating. You can revisit each offline example. During a rehearsal, finish
rating before you resume. Holding again counts as a new passage once more
English arrives. A Swedish update alone keeps the same rating. The windows
can overlap, so focus on a new thought each time.

Choose **Download totals** before leaving the page or ending the session.
The text file contains the mode and counts only. Keep the latest download
per reviewer and session in `local/`. Each download covers all ratings so
far. Keep practice examples separate from rehearsal results. An interrupted
feed leaves time to download during the two-minute grace period. A page
reload, lost browser connection or session timeout clears the ratings.

## What to check

The candidate removes standalone hesitations such as *um*, *uhh* and
*erm*, a limited set of repeated words such as *the the*, and short
restarts such as *we read, um, we read*. It can also adjust a comma
or capitalise the next word. It leaves *had had*, *that that*, repeated
content words and many ambiguous constructions alone. A partial word can
look like a repeat until more letters arrive. The rules cannot infer intent.

Use [questions 3–6](listener-questionnaire.md#english-translation) for each
version. Check whether a change affects a name, number, negation, scriptural
reference or deliberate emphasis. Note how many minutes you tested and
whether you could follow the Swedish. Investigate meaning or emphasis
flags before choosing a version, even if most ratings favour the edits.
Keep only anonymous notes in `local/`. Do not copy the passage into them.

This comparison isolates wording. It cannot establish the end-to-end delay
or speech cost of adopting a candidate. Check those separately before
changing the default. French and wider translation choices remain open.

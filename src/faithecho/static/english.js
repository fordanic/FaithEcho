// Review only. Recompute from the original window because a provider delta
// may end inside a word ("we we" can still become "we wept").
const hesitation = /^(?:[Uu]h+m*|[Uu]m+|[Ee]rm+),?$/;
const subject = /^(?:i|we|you|he|she|they)$/i;
const repeatable = /^(?:I|we|you|he|she|they|the|a|an|our|my|your|and|but|to|of)$/;

function editEnglish(original) {
  const words = [...original.matchAll(/\S+/gu)];
  const edits = [];
  let text = "";
  let previous = "";
  let offset = 0;
  let capitalize = false;
  for (let i = 0; i < words.length; i++) {
    const {index, 0: word} = words[i];
    const space = original.slice(offset, index);
    offset = index + word.length;
    if (hesitation.test(word)) {
      edits.push({start: index, end: offset, kind: "filler"});
      if (!text || /[.!?]$/.test(text)) capitalize = true;
      const next = words[i + 1]?.[0] || "";
      const following = words[i + 2]?.[0] || "";
      const before = text.replace(/,$/, "");
      // Only collapse two words across an explicit hesitation and an
      // exact restart, e.g. "we read, um, we read from John".
      const restart = subject.test(next) && /^[a-z]+$/i.test(following)
        && (" " + before.toLowerCase()).endsWith(" " + next.toLowerCase() + " " + following.toLowerCase());
      const newClause = subject.test(next) && next.toLowerCase() !== previous.replace(/,$/, "").toLowerCase();
      if (restart || (word.endsWith(",") && !newClause)) {
        previous = previous.replace(/,$/, "");
        text = before;
      }
      if (restart) {
        offset = words[i + 2].index + following.length;
        edits.push({start: words[i + 1].index, end: offset, kind: "repeat"});
        i += 2;
      }
      continue;
    }
    // Preserve repeated content words, punctuation marking emphasis, and
    // constructions such as "that that" and "had had".
    if (repeatable.test(word) && word.toLowerCase() === previous.toLowerCase()
        && !space.includes("\n")) {
      edits.push({start: index, end: offset, kind: "repeat"});
      continue;
    }
    previous = capitalize ? word.replace(/^[a-z]/, c => c.toUpperCase()) : word;
    text += (text ? space : "") + previous;
    capitalize = false;
  }
  return {text, edits};
}

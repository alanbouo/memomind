"""Turn Whisper's words and pyannote's speaker turns into AssemblyAI-shaped utterances.

No dependency, so it can be tested without a GPU.
"""
from string import ascii_uppercase


def _speaker_of(start, end, turns):
    """The turn overlapping the word most; if none overlaps, the nearest one."""
    return max(turns, key=lambda t: min(end, t[1]) - max(start, t[0]))[2]


def _label(index):
    return ascii_uppercase[index] if index < 26 else f"S{index + 1}"


def build_utterances(words, turns):
    """words: [(start_s, end_s, text)], turns: [(start_s, end_s, speaker_id)].

    Speakers are renamed A, B, C… in order of first appearance. Times come out
    in milliseconds.
    """
    labels, utterances = {}, []
    for start, end, text in words:
        speaker_id = _speaker_of(start, end, turns) if turns else None
        speaker = labels.setdefault(speaker_id, _label(len(labels)))
        word = {"text": text.strip(), "start": int(start * 1000), "end": int(end * 1000), "speaker": speaker}
        # Whisper splits "m'entends" in two pieces; the second has no leading space.
        glued = not text.startswith(" ")
        if utterances and (glued or utterances[-1]["speaker"] == speaker):
            current = utterances[-1]
            if glued and current["words"]:
                current["words"][-1]["text"] += word["text"]
                current["words"][-1]["end"] = word["end"]
            else:
                current["words"].append(word)
            current["end"] = word["end"]
        else:
            utterances.append({"speaker": speaker, "start": word["start"], "end": word["end"], "words": [word]})
    for u in utterances:
        u["text"] = " ".join(w["text"] for w in u["words"])
    return utterances
